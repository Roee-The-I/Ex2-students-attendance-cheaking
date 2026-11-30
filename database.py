"""SQLite connection setup and schema initialization."""

import os
import sqlite3

from flask import g

from config import DB_PATH, STUDENT_DIRECTORY


def get_db():
    """Return the request-local SQLite connection."""
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(exception=None):
    """Close the request-local SQLite connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create required tables and upgrade the attendance table safely."""
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL,
            name TEXT,
            timestamp TEXT NOT NULL,
            date TEXT NOT NULL,
            distance REAL,
            building TEXT
        )
    """)

    # Keep existing databases compatible with newly added attendance columns.
    columns = [row[1] for row in db.execute("PRAGMA table_info(attendance)").fetchall()]
    if "building" not in columns:
        db.execute("ALTER TABLE attendance ADD COLUMN building TEXT")
    if "name" not in columns:
        db.execute("ALTER TABLE attendance ADD COLUMN name TEXT")

    for email, name in STUDENT_DIRECTORY.items():
        db.execute(
            "UPDATE attendance SET name = ? "
            "WHERE LOWER(email) = ? AND (name IS NULL OR name = '')",
            (name, email.lower()),
        )

    db.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS polls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            options TEXT NOT NULL,
            created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS poll_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            poll_id INTEGER NOT NULL,
            email TEXT NOT NULL,
            choice TEXT NOT NULL,
            voted_at TEXT NOT NULL,
            UNIQUE(poll_id, email)
        )
    """)

    # --- Homework reviews ---
    db.execute("""
        CREATE TABLE IF NOT EXISTS homework_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            max_grade REAL NOT NULL DEFAULT 100,
            created_at TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS homework_submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assignment_id INTEGER NOT NULL,
            email TEXT NOT NULL,
            filename TEXT NOT NULL,
            content BLOB NOT NULL,
            grade REAL NOT NULL,
            teacher_comment TEXT NOT NULL DEFAULT '',
            uploaded_at TEXT NOT NULL,
            UNIQUE(assignment_id, email)
        )
    """)
    # status: 'pending' while Gemini runs, then 'done' or 'error'.
    db.execute("""
        CREATE TABLE IF NOT EXISTS homework_reviews (
            assignment_id INTEGER NOT NULL,
            email TEXT NOT NULL,
            status TEXT NOT NULL,
            review TEXT,
            error TEXT,
            updated_at REAL NOT NULL,
            PRIMARY KEY (assignment_id, email)
        )
    """)
    db.commit()
    db.close()
