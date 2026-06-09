"""
database.py – Centralized database module for Student Management System.
Uses absolute paths so the DB is always found regardless of CWD.
"""

import sqlite3
import os
import hashlib

# ─────────────────────────────────────────────
#  Absolute base directory (project folder)
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "student.db")
ASSETS_DIR = os.path.join(BASE_DIR, "assets", "photos")

# Ensure assets directory exists
os.makedirs(ASSETS_DIR, exist_ok=True)


# ─────────────────────────────────────────────
#  Connection helper
# ─────────────────────────────────────────────
def get_connection():
    """Return a new SQLite connection to the project database."""
    return sqlite3.connect(DB_PATH)


# ─────────────────────────────────────────────
#  Password hashing
# ─────────────────────────────────────────────
def hash_password(password: str) -> str:
    """Return SHA-256 hex digest of the given password."""
    return hashlib.sha256(password.encode()).hexdigest()


# ─────────────────────────────────────────────
#  Schema initialisation
# ─────────────────────────────────────────────
def _get_existing_columns(cur, table: str) -> list:
    """Return list of column names for an existing table."""
    cur.execute(f"PRAGMA table_info({table})")
    return [row[1] for row in cur.fetchall()]


def migrate_db(conn, cur):
    """
    Safely add any missing columns to existing tables.
    Handles upgrades from the original schema.
    """
    # Students table: ensure all columns exist
    students_needed = {
        "gender":  "ALTER TABLE students ADD COLUMN gender  TEXT NOT NULL DEFAULT ''",
        "photo":   "ALTER TABLE students ADD COLUMN photo   TEXT DEFAULT ''",
        "address": "ALTER TABLE students ADD COLUMN address TEXT NOT NULL DEFAULT ''",
        "course":  "ALTER TABLE students ADD COLUMN course  TEXT NOT NULL DEFAULT ''",
        "email":   "ALTER TABLE students ADD COLUMN email   TEXT NOT NULL DEFAULT ''",
        "phone":   "ALTER TABLE students ADD COLUMN phone   TEXT NOT NULL DEFAULT ''",
        "age":     "ALTER TABLE students ADD COLUMN age     TEXT NOT NULL DEFAULT ''",
        "name":    "ALTER TABLE students ADD COLUMN name    TEXT NOT NULL DEFAULT ''",
    }
    existing = _get_existing_columns(cur, "students")
    for col, sql in students_needed.items():
        if col not in existing:
            try:
                cur.execute(sql)
            except Exception:
                pass

    # Attendance: recreate with UNIQUE if it doesn't have it
    # (SQLite doesn't support ADD CONSTRAINT, so we rebuild if needed)
    cur.execute("PRAGMA index_list(attendance)")
    indices = [row[1] for row in cur.fetchall()]
    has_unique = any("unique" in idx.lower() or "student_name" in idx.lower() for idx in indices)
    if not has_unique:
        try:
            cur.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_att_unique
                ON attendance(student_name, date)
            """)
        except Exception:
            pass

    conn.commit()


def init_db():
    """Create all tables, run migrations, and seed default admin user."""
    conn = get_connection()
    cur  = conn.cursor()

    # Students table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT NOT NULL DEFAULT '',
            age     TEXT NOT NULL DEFAULT '',
            gender  TEXT NOT NULL DEFAULT '',
            phone   TEXT NOT NULL DEFAULT '',
            email   TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT '',
            course  TEXT NOT NULL DEFAULT '',
            photo   TEXT DEFAULT ''
        )
    """)

    # Attendance table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            attendance_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name   TEXT NOT NULL,
            date           TEXT NOT NULL,
            status         TEXT NOT NULL
        )
    """)

    # Users table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            username  TEXT NOT NULL UNIQUE,
            password  TEXT NOT NULL,
            role      TEXT DEFAULT 'admin'
        )
    """)

    conn.commit()

    # Run migrations to handle old schemas
    migrate_db(conn, cur)

    # Seed default admin if table is empty
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            ("admin", hash_password("Admin@1234"), "admin")
        )

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────
#  Authentication helper
# ─────────────────────────────────────────────
def authenticate(username: str, password: str) -> bool:
    """Return True if credentials match a record in the users table."""
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute(
        "SELECT 1 FROM users WHERE username=? AND password=?",
        (username, hash_password(password))
    )
    result = cur.fetchone() is not None
    conn.close()
    return result


# Run init when imported
init_db()
