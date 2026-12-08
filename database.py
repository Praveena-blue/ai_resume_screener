import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "recruitment.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_title TEXT NOT NULL,
                job_description TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        columns = [
            row[1] for row in
            conn.execute("PRAGMA table_info(jobs)").fetchall()
        ]

        if "closing_date" not in columns:
            conn.execute(
                "ALTER TABLE jobs ADD COLUMN closing_date TEXT"
            )

        conn.execute("""
            CREATE TABLE IF NOT EXISTS candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_name TEXT,
                email TEXT,
                phone TEXT,
                resume_filename TEXT,
                resume_hash TEXT UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL,
                job_id INTEGER NOT NULL,
                match_score REAL,
                matched_skills TEXT,
                missing_skills TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(candidate_id, job_id),
                FOREIGN KEY(candidate_id) REFERENCES candidates(id),
                FOREIGN KEY(job_id) REFERENCES jobs(id)
            )
        """)

def add_job(title, description, created_date, closing_date):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO jobs
            (job_title, job_description, created_at, closing_date)
            VALUES (?, ?, ?, ?)
        """, (
            title,
            description,
            str(created_date),
            str(closing_date)
        ))

def get_jobs():
    with get_connection() as conn:
        return conn.execute("""
            SELECT id, job_title, job_description,
                   created_at, closing_date
            FROM jobs
            ORDER BY id DESC
        """).fetchall()

def delete_job(job_id):
    with get_connection() as conn:

        # Protect existing candidate applications
        result = conn.execute(
            "SELECT COUNT(*) FROM applications WHERE job_id = ?",
            (job_id,)
        ).fetchone()

        if result[0] > 0:
            return False

        conn.execute(
            "DELETE FROM jobs WHERE id = ?",
            (job_id,)
        )

        return True
    


def save_application(candidate, job_id, score, matched, missing):
    with get_connection() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO candidates
            (candidate_name, email, phone, resume_filename, resume_hash)
            VALUES (?, ?, ?, ?, ?)
        """, (
            candidate["name"],
            candidate["email"],
            candidate["phone"],
            candidate["filename"],
            candidate["hash"]
        ))

        candidate_row = conn.execute(
            "SELECT id FROM candidates WHERE resume_hash = ?",
            (candidate["hash"],)
        ).fetchone()

        if candidate_row is None:
            return False

        cursor = conn.execute("""
            INSERT OR IGNORE INTO applications
            (candidate_id, job_id, match_score, matched_skills, missing_skills)
            VALUES (?, ?, ?, ?, ?)
        """, (
            candidate_row[0],
            job_id,
            score,
            ", ".join(matched),
            ", ".join(missing)
        ))

        return cursor.rowcount > 0


def get_rankings(job_id=None):
    query = """
        SELECT
            c.candidate_name AS Candidate,
            c.email AS Email,
            c.phone AS Phone,
            c.resume_filename AS Resume,
            j.job_title AS 'Job Role',
            a.match_score AS 'Match Score',
            a.matched_skills AS 'Matched Skills',
            a.missing_skills AS 'Missing Skills',
            a.created_at AS 'Applied At'
        FROM applications a
        JOIN candidates c ON c.id = a.candidate_id
        JOIN jobs j ON j.id = a.job_id
    """

    params = ()

    if job_id is not None:
        query += " WHERE a.job_id = ?"
        params = (job_id,)

    query += " ORDER BY a.match_score DESC"

    with get_connection() as conn:
        return conn.execute(query, params).fetchall()