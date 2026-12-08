import streamlit as st
import pandas as pd
import re
import hashlib
import sqlite3
from datetime import date

from pathlib import Path
from io import BytesIO
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

import database


# ---------------- PAGE SETTINGS ----------------

st.set_page_config(
    page_title="AI Resume Screening",
    page_icon="📄",
    layout="wide"
)

database.init_db()

SKILLS = [
    "python", "java", "sql", "mysql", "postgresql", "oracle",
    "html", "css", "javascript", "react", "machine learning",
    "deep learning", "artificial intelligence", "data analysis",
    "data science", "data engineering", "pandas", "numpy",
    "scikit-learn", "tensorflow", "pytorch", "power bi",
    "tableau", "excel", "aws", "azure", "docker", "kubernetes",
    "git", "flask", "django", "streamlit", "mongodb",
    "etl", "data pipelines", "c++", "communication"
]
import base64

image_path = r"assets\assets\Futuristic Blue Digital Network Background.png"
with open(image_path, "rb") as img_file:encoded_image=base64.b64encode(img_file.read()).decode()

st.markdown(
    f"""
    <style>
    .stApp {{
        background-image: url("data:image/png;base64,{encoded_image}");
        background-size: cover;
        background-position: center;
        background-attachment: fixed;
    }}
    /* Change ONLY headlines to white */
    h1, h2, h3, h4, h5, h6 {{
        color: #FFFFFF !important;
    }}
    </style>
    """,
    unsafe_allow_html=True
)


# ---------------- HELPER FUNCTIONS ----------------

def extract_text(pdf_bytes):
    reader = PdfReader(BytesIO(pdf_bytes))
    pages = []

    for page in reader.pages:
        pages.append(page.extract_text() or "")

    return "\n".join(pages)


def extract_email(text):
    match = re.search(
        r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
        text
    )
    return match.group(0) if match else ""


def extract_phone(text):
    match = re.search(
        r"(?:\+91[-\s]?)?[6-9]\d{9}",
        text
    )
    return match.group(0) if match else ""


def extract_name(filename):
    name = filename.rsplit(".", 1)[0]
    name = re.sub(r"[_\-]+", " ", name)
    return name.strip().title()


def find_skills(text):
    text = text.lower()
    found = []

    for skill in SKILLS:
        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"
        if re.search(pattern, text):
            found.append(skill)

    return found


def calculate_score(resume_text, job_description):
    resume_text = resume_text.lower()
    job_description = job_description.lower()

    if not resume_text.strip() or not job_description.strip():
        return 0.0, [], []

    documents = [resume_text, job_description]

    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=10000
        )

        matrix = vectorizer.fit_transform(documents)
        similarity = cosine_similarity(
            matrix[0:1], matrix[1:2]
        )[0][0] * 100

    except ValueError:
        similarity = 0.0

    job_skills = find_skills(job_description)
    resume_skills = find_skills(resume_text)

    matched = [s for s in job_skills if s in resume_skills]
    missing = [s for s in job_skills if s not in resume_skills]

    if job_skills:
        skill_score = (len(matched) / len(job_skills)) * 100
        final_score = (similarity * 0.60) + (skill_score * 0.40)
    else:
        final_score = similarity

    return round(min(final_score, 100), 2), matched, missing


def make_candidate(pdf_file, resume_text):
    pdf_bytes = pdf_file.getvalue()

    return {
        "name": extract_name(pdf_file.name),
        "email": extract_email(resume_text),
        "phone": extract_phone(resume_text),
        "filename": pdf_file.name,
        "hash": hashlib.sha256(pdf_bytes).hexdigest()
    }


# ---------------- SIDEBAR ----------------

st.sidebar.title("📄 Resume Screening")
page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "Manage Jobs", "Bulk Resume Screening", "Candidate Rankings"]
)


# ---------------- DASHBOARD ----------------

if page == "Dashboard":
    st.title("🚀 AI-Powered Recruitment Dashboard")
    st.write("Manage job openings and screen candidates in bulk.")

    jobs = database.get_jobs()
    rankings = database.get_rankings()

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Job Roles", len(jobs))
    col2.metric("Total Applications", len(rankings))
    col3.metric(
        "Unique Candidates",
        len(set(row[1] for row in rankings))
    )

    st.subheader("Recent Candidate Applications")

    if rankings:
        df = pd.DataFrame(
            rankings,
            columns=[
                "Candidate", "Email", "Phone", "Resume",
                "Job Role", "Match Score", "Matched Skills",
                "Missing Skills", "Applied At"
            ]
        )
        st.dataframe(df.head(10), use_container_width=True)

        if st.button("🗑️ Clear All Candidates"):
            conn = sqlite3.connect("recruitment.db")
            cursor = conn.cursor()
            cursor.execute("DELETE FROM candidates")
            conn.commit()
            conn.close()
            st.success("All candidate applications cleared!")
            st.rerun()
    else:
        st.info("No applications yet. Add a job and upload resumes.")


# ---------------- MANAGE JOBS ----------------

elif page == "Manage Jobs":
    st.title("💼 Manage Job Openings")

    with st.form("job_form"):
        title = st.text_input("Job Role", placeholder="Python Developer")

        description = st.text_area(
            "Job Description",
            height=220,
            placeholder="Enter skills, responsibilities and qualifications..."
        )
        created_date = st.date_input(
        "Created Date",
         value=date.today()
       )

        closing_date = st.date_input(
        "Closing Date",
         value=date.today()
        )
        submitted=st.form_submit_button("Save Job")

        if submitted:
            if title.strip() and description.strip():
                database.add_job(title.strip(), description.strip(), created_date,closing_date)
                st.success("Job opening saved successfully!")
                st.rerun()
            else:
                st.error("Please enter both job title and job description.")

    st.subheader("Available Job Openings")

    jobs = database.get_jobs()

    if jobs:
        jobs_df = pd.DataFrame(
            jobs,
            columns=["ID", "Job Role", "Description", "Created At", "Closing Date"]
        )
        st.dataframe(
            jobs_df[["ID", "Job Role", "Created At", "Closing Date"]],
            use_container_width=True
        )
    else:
        st.info("No job openings available. Add your first job above.")



# ---------------- BULK RESUME SCREENING ----------------

elif page == "Bulk Resume Screening":
    st.title("📂 Bulk Resume Screening")

    jobs = database.get_jobs()

    if not jobs:
        st.warning("Please create a job opening first.")
        st.stop()

    job_options = {
        f"{job[1]} (Job ID: {job[0]})": job
        for job in jobs
    }

    selected_label = st.selectbox(
        "Select Job Role",
        list(job_options.keys())
    )

    selected_job = job_options[selected_label]
    job_id = selected_job[0]
    job_description = selected_job[2]

    with st.expander("View Job Description"):
        st.write(job_description)

    uploaded_files = st.file_uploader(
        "Upload up to 100 PDF resumes",
        type=["pdf"],
        accept_multiple_files=True
    )

    if uploaded_files:
        st.write(f"Selected resumes: {len(uploaded_files)}")

        if len(uploaded_files) > 100:
            st.error("Please upload a maximum of 100 resumes.")
        elif st.button("Start Resume Screening"):
            progress = st.progress(0)
            successful = 0
            skipped = 0
            failed = 0

            for index, pdf_file in enumerate(uploaded_files):
                try:
                    resume_text = extract_text(pdf_file.getvalue())

                    if not resume_text.strip():
                        failed += 1
                        st.warning(
                            f"{pdf_file.name}: No readable text found. "
                            "This may be a scanned PDF."
                        )
                        progress.progress((index + 1) / len(uploaded_files))
                        continue

                    candidate = make_candidate(pdf_file, resume_text)

                    score, matched, missing = calculate_score(
                        resume_text,
                        job_description
                    )

                    saved = database.save_application(
                        candidate,
                        job_id,
                        score,
                        matched,
                        missing
                    )

                    if saved:
                        successful += 1
                    else:
                        skipped += 1

                except Exception as error:
                    failed += 1
                    st.warning(
                        f"Could not process {pdf_file.name}: {error}"
                    )

                progress.progress((index + 1) / len(uploaded_files))

            st.success(f"Screening finished for {selected_job[1]}!")
            st.write(f"New applications saved: {successful}")
            st.write(f"Already screened for this job: {skipped}")
            st.write(f"Failed to process: {failed}")

            st.info(
                "The match score is a basic text-based screening indicator, "
                "not a hiring decision. HR should review every candidate."
            )

            st.rerun()


# ---------------- CANDIDATE RANKINGS ----------------

elif page == "Candidate Rankings":
    st.title("🏆 Candidate Rankings")

    jobs = database.get_jobs()

    if not jobs:
        st.info("Add a job opening and screen resumes first.")
        st.stop()

    job_filter = st.selectbox(
        "Filter by Job Role",
        ["All Jobs"] + [f"{j[1]} (ID: {j[0]})" for j in jobs]
    )

    if job_filter == "All Jobs":
        rankings = database.get_rankings()
    else:
        selected_id = int(job_filter.rsplit("ID: ", 1)[1].rstrip(")"))
        rankings = database.get_rankings(selected_id)

    columns = [
        "Candidate", "Email", "Phone", "Resume",
        "Job Role", "Match Score", "Matched Skills",
        "Missing Skills", "Applied At"
    ]

    if rankings:
        df = pd.DataFrame(rankings, columns=columns)

        search = st.text_input("Search candidate name or email")

        if search.strip():
            df = df[
                df["Candidate"].str.contains(
                    search, case=False, na=False
                )
                | df["Email"].str.contains(
                    search, case=False, na=False
                )
            ]

        df = df.sort_values("Match Score", ascending=False)

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        csv = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "📥 Download Rankings CSV",
            data=csv,
            file_name="candidate_rankings.csv",
            mime="text/csv"
        )

    else:
        st.info("No candidate applications found for this selection.")