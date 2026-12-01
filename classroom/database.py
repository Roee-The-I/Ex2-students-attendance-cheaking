"""Database connections and schema initialization.

Two backends share the same SQL:
- PostgreSQL when DATABASE_URL is set (hosted deployments). The data lives
  outside the web server, so restarts, sleeps and redeploys never erase it.
- SQLite at DB_PATH otherwise (local development).

Queries use SQLite-style "?" placeholders; the PostgreSQL wrapper converts them.
"""

import os
import sqlite3

from flask import g

from classroom.config import DATABASE_URL, DB_PATH, STUDENT_DIRECTORY

USING_POSTGRES = bool(DATABASE_URL)

if USING_POSTGRES:
    import psycopg
    from psycopg.rows import dict_row

    IntegrityError = (sqlite3.IntegrityError, psycopg.IntegrityError)
else:
    IntegrityError = sqlite3.IntegrityError


class _PostgresConnection:
    """Gives a psycopg connection the small sqlite3 API this app uses."""

    def __init__(self, url):
        # prepare_threshold=None keeps it working behind poolers such as Neon's.
        self._conn = psycopg.connect(
            url, row_factory=dict_row, connect_timeout=20, prepare_threshold=None
        )

    def execute(self, sql, params=()):
        sql = sql.replace("%", "%%").replace("?", "%s")
        try:
            return self._conn.execute(sql, params)
        except Exception:
            # A failed statement aborts the transaction; reset so the connection stays usable.
            self._conn.rollback()
            raise

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def connect():
    """Open a new connection to the configured database."""
    if USING_POSTGRES:
        return _PostgresConnection(DATABASE_URL)
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def get_db():
    """Return the request-local database connection."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(exception=None):
    """Close the request-local database connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _create_table(db, sql):
    if USING_POSTGRES:
        # REAL is only 4 bytes in PostgreSQL, too imprecise for timestamps.
        sql = (
            sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
            .replace("REAL", "DOUBLE PRECISION")
            .replace("BLOB", "BYTEA")
        )
    db.execute(sql)


def init_db():
    """Create required tables and upgrade older attendance tables safely.

    Only creates what is missing; it never drops or clears existing data.
    """
    if os.environ.get("RENDER") and not USING_POSTGRES:
        print(
            "WARNING: DATABASE_URL is not set. On Render's free plan the local SQLite file is "
            "erased on every sleep, restart and redeploy, so attendance and homework will be lost."
        )

    db = connect()
    if USING_POSTGRES:
        # Several server workers may start at once; let one create the tables at a time.
        db.execute("SELECT pg_advisory_xact_lock(724519)")

    _create_table(db, """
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

    # Keep existing SQLite databases compatible with newly added attendance columns.
    if not USING_POSTGRES:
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

    _create_table(db, """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    _create_table(db, """
        CREATE TABLE IF NOT EXISTS polls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            options TEXT NOT NULL,
            created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    """)
    _create_table(db, """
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
    _create_table(db, """
        CREATE TABLE IF NOT EXISTS homework_assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            max_grade REAL NOT NULL DEFAULT 100,
            created_at TEXT NOT NULL
        )
    """)
    _create_table(db, """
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
    _create_table(db, """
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
