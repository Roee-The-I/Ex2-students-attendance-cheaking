"""Homework upload (lecturer) and AI review (student) routes.

Lecturer: logs in with LECTURER_PASSWORD, creates assignments, and uploads all
graded homework files at once (each named by the student's email) together with
a grades CSV (email, grade, optional comment).

Student: logs in with a one-time code sent to their email, then requests an AI
review of their own homework. Students can only ever see their own data.
"""

import csv
import hashlib
import hmac
import io
import os
import re
import secrets
import time
import traceback
from datetime import datetime
from functools import wraps

from flask import Blueprint, current_app, jsonify, render_template, request, session

from config import (
    ALLOWED_EMAILS,
    HOMEWORK_MAX_FILE_BYTES,
    LECTURER_PASSWORD,
    LOGIN_CODE_MAX_ATTEMPTS,
    LOGIN_CODE_RESEND_SECONDS,
    LOGIN_CODE_TTL_SECONDS,
)
from database import get_db
from homework_files import email_from_filename, extract_homework
from homework_review import PENDING_TIMEOUT_SECONDS, start_review
from mailer import send_login_code


homework_bp = Blueprint("homework", __name__)

SIMPLE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EMAIL_HEADERS = {"email", "e-mail", "mail", "email address", 'דוא"ל', "דואל", "דואר אלקטרוני", 'כתובת דוא"ל'}
GRADE_HEADERS = {"grade", "score", "final grade", "ציון", "ציון סופי"}
COMMENT_HEADERS = {"comment", "comments", "feedback", "feedback comments", "הערה", "הערות", "משוב"}


def _now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _error(message, status):
    return jsonify({"success": False, "message": message}), status


def lecturer_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("is_lecturer"):
            return _error("Lecturer login required.", 401)
        return view(*args, **kwargs)
    return wrapper


def student_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("student_email"):
            return _error("נדרשת התחברות.", 401)
        return view(*args, **kwargs)
    return wrapper


def _review_status(row):
    """Normalize a review row's status, treating stale 'pending' rows as failed."""
    status = row["review_status"] if row else None
    if status == "pending" and time.time() - (row["review_updated_at"] or 0) > PENDING_TIMEOUT_SECONDS:
        return "error"
    return status or "none"


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

@homework_bp.route("/homework")
def student_page():
    return render_template("homework_student.html")


@homework_bp.route("/lecturer/homework")
def lecturer_page():
    return render_template("homework_lecturer.html")


# --------------------------------------------------------------------------
# Lecturer login
# --------------------------------------------------------------------------

@homework_bp.route("/api/homework/lecturer/session")
def lecturer_session():
    return jsonify({
        "logged_in": bool(session.get("is_lecturer")),
        "configured": bool(LECTURER_PASSWORD),
    })


@homework_bp.route("/api/homework/lecturer/login", methods=["POST"])
def lecturer_login():
    if not LECTURER_PASSWORD:
        return _error("LECTURER_PASSWORD is not configured on the server.", 503)
    password = (request.json or {}).get("password") or ""
    if not hmac.compare_digest(password.encode(), LECTURER_PASSWORD.encode()):
        time.sleep(1)  # slow down password guessing
        return _error("סיסמה שגויה.", 401)
    session["is_lecturer"] = True
    session.permanent = True
    return jsonify({"success": True})


@homework_bp.route("/api/homework/lecturer/logout", methods=["POST"])
def lecturer_logout():
    session.pop("is_lecturer", None)
    return jsonify({"success": True})


# --------------------------------------------------------------------------
# Lecturer: assignments, uploads, reviews
# --------------------------------------------------------------------------

@homework_bp.route("/api/homework/lecturer/assignments", methods=["GET", "POST"])
@lecturer_required
def lecturer_assignments():
    db = get_db()
    if request.method == "POST":
        data = request.json or {}
        title = (data.get("title") or "").strip()
        description = (data.get("description") or "").strip()
        try:
            max_grade = float(data.get("max_grade") or 100)
        except (TypeError, ValueError):
            return _error("ציון מקסימלי לא תקין.", 400)
        if not title or len(title) > 200:
            return _error("יש להזין שם מטלה (עד 200 תווים).", 400)
        if max_grade <= 0 or len(description) > 20000:
            return _error("ציון מקסימלי או תיאור לא תקינים.", 400)
        cursor = db.execute(
            "INSERT INTO homework_assignments (title, description, max_grade, created_at) VALUES (?, ?, ?, ?)",
            (title, description, max_grade, _now_text()),
        )
        db.commit()
        return jsonify({"success": True, "id": cursor.lastrowid})

    rows = db.execute("""
        SELECT a.id, a.title, a.description, a.max_grade, a.created_at,
               (SELECT COUNT(*) FROM homework_submissions s WHERE s.assignment_id = a.id) AS submissions,
               (SELECT COUNT(*) FROM homework_reviews r WHERE r.assignment_id = a.id AND r.status = 'done') AS reviews
        FROM homework_assignments a ORDER BY a.id DESC
    """).fetchall()
    return jsonify([dict(row) for row in rows])


@homework_bp.route("/api/homework/lecturer/assignments/<int:assignment_id>", methods=["DELETE"])
@lecturer_required
def lecturer_delete_assignment(assignment_id):
    db = get_db()
    db.execute("DELETE FROM homework_reviews WHERE assignment_id = ?", (assignment_id,))
    db.execute("DELETE FROM homework_submissions WHERE assignment_id = ?", (assignment_id,))
    db.execute("DELETE FROM homework_assignments WHERE id = ?", (assignment_id,))
    db.commit()
    return jsonify({"success": True})


@homework_bp.route("/api/homework/lecturer/assignments/<int:assignment_id>/submissions")
@lecturer_required
def lecturer_submissions(assignment_id):
    rows = get_db().execute("""
        SELECT s.email, s.filename, s.grade, s.teacher_comment, s.uploaded_at,
               length(s.content) AS size, r.status AS review_status,
               r.updated_at AS review_updated_at, r.error AS review_error
        FROM homework_submissions s
        LEFT JOIN homework_reviews r ON r.assignment_id = s.assignment_id AND r.email = s.email
        WHERE s.assignment_id = ? ORDER BY s.grade DESC, s.email
    """, (assignment_id,)).fetchall()
    return jsonify([
        {
            "email": row["email"],
            "filename": row["filename"],
            "grade": row["grade"],
            "comment": row["teacher_comment"],
            "uploaded_at": row["uploaded_at"],
            "size": row["size"],
            "review_status": _review_status(row),
            "review_error": row["review_error"],
        }
        for row in rows
    ])


@homework_bp.route("/api/homework/lecturer/assignments/<int:assignment_id>/upload", methods=["POST"])
@lecturer_required
def lecturer_upload(assignment_id):
    db = get_db()
    if not db.execute("SELECT 1 FROM homework_assignments WHERE id = ?", (assignment_id,)).fetchone():
        return _error("המטלה לא נמצאה.", 404)

    grades_file = request.files.get("grades")
    if not grades_file or not grades_file.filename:
        return _error("יש לצרף קובץ ציונים (CSV).", 400)
    try:
        grades, csv_problems = parse_grades_csv(grades_file.read())
    except ValueError as error:
        return _error(str(error), 400)

    report = {
        "imported": [], "grades_updated": [], "missing_file": [], "missing_grade": [],
        "unmatched_files": [], "unreadable": [], "duplicates": [],
        "not_in_class_list": [], "csv_problems": csv_problems,
    }
    imported = set()
    now = _now_text()

    for upload in request.files.getlist("files"):
        if not upload or not upload.filename:
            continue
        filename = os.path.basename(upload.filename.replace("\\", "/"))
        email = email_from_filename(filename, grades.keys())
        if not email:
            report["unmatched_files"].append(filename)
            continue
        if email in imported:
            report["duplicates"].append(f"{filename} ({email})")
            continue
        if email not in grades:
            report["missing_grade"].append(filename)
            continue
        data = upload.read()
        if len(data) > HOMEWORK_MAX_FILE_BYTES:
            report["unreadable"].append(f"{filename}: file is larger than {HOMEWORK_MAX_FILE_BYTES // (1024 * 1024)}MB")
            continue
        extracted = extract_homework(filename, data)
        if extracted.is_empty:
            report["unreadable"].append("; ".join(extracted.skipped) or f"{filename} (no readable content)")
            continue

        grade, comment = grades[email]
        db.execute("""
            INSERT INTO homework_submissions
                (assignment_id, email, filename, content, grade, teacher_comment, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(assignment_id, email) DO UPDATE SET
                filename = excluded.filename, content = excluded.content, grade = excluded.grade,
                teacher_comment = excluded.teacher_comment, uploaded_at = excluded.uploaded_at
        """, (assignment_id, email, filename, data, grade, comment, now))
        # The homework changed, so any earlier review is out of date.
        db.execute("DELETE FROM homework_reviews WHERE assignment_id = ? AND email = ?", (assignment_id, email))
        imported.add(email)
        report["imported"].append(email)
        if email not in ALLOWED_EMAILS:
            report["not_in_class_list"].append(email)

    # CSV rows without a new file: update the grade of an existing submission.
    for email, (grade, comment) in grades.items():
        if email in imported:
            continue
        existing = db.execute(
            "SELECT grade, teacher_comment FROM homework_submissions WHERE assignment_id = ? AND email = ?",
            (assignment_id, email),
        ).fetchone()
        if not existing:
            report["missing_file"].append(email)
        elif existing["grade"] != grade or existing["teacher_comment"] != comment:
            db.execute(
                "UPDATE homework_submissions SET grade = ?, teacher_comment = ? WHERE assignment_id = ? AND email = ?",
                (grade, comment, assignment_id, email),
            )
            db.execute("DELETE FROM homework_reviews WHERE assignment_id = ? AND email = ?", (assignment_id, email))
            report["grades_updated"].append(email)

    db.commit()
    return jsonify({"success": True, "report": report})


@homework_bp.route("/api/homework/lecturer/assignments/<int:assignment_id>/reviews/<email>")
@lecturer_required
def lecturer_view_review(assignment_id, email):
    row = get_db().execute(
        "SELECT status AS review_status, updated_at AS review_updated_at, review, error "
        "FROM homework_reviews WHERE assignment_id = ? AND email = ?",
        (assignment_id, email.lower()),
    ).fetchone()
    if not row:
        return jsonify({"status": "none"})
    return jsonify({"status": _review_status(row), "review": row["review"], "error": row["error"]})


@homework_bp.route("/api/homework/lecturer/assignments/<int:assignment_id>/reviews/<email>/regenerate", methods=["POST"])
@lecturer_required
def lecturer_regenerate_review(assignment_id, email):
    db = get_db()
    email = email.lower()
    if not db.execute(
        "SELECT 1 FROM homework_submissions WHERE assignment_id = ? AND email = ?", (assignment_id, email)
    ).fetchone():
        return _error("ההגשה לא נמצאה.", 404)
    return jsonify({"success": True, "status": start_review(db, assignment_id, email, force=True)})


def parse_grades_csv(data):
    """Parse the grades CSV into {email: (grade, comment)} plus a list of problems."""
    text = None
    for encoding in ("utf-8-sig", "cp1255"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("לא ניתן לקרוא את קובץ הציונים. שמרו אותו כ-CSV בקידוד UTF-8.")

    reader = csv.DictReader(io.StringIO(text))
    headers = reader.fieldnames or []

    def find(options):
        return next((h for h in headers if (h or "").strip().lower() in options), None)

    email_column, grade_column, comment_column = find(EMAIL_HEADERS), find(GRADE_HEADERS), find(COMMENT_HEADERS)
    if not email_column or not grade_column:
        raise ValueError(
            "קובץ הציונים חייב לכלול עמודות email ו-grade (ועמודת comment אופציונלית). "
            f"עמודות שנמצאו: {', '.join(h for h in headers if h) or 'אין'}"
        )

    grades, problems = {}, []
    for line_number, row in enumerate(reader, start=2):
        email = (row.get(email_column) or "").strip().lower()
        raw_grade = (row.get(grade_column) or "").strip()
        if not email and not raw_grade:
            continue
        if not SIMPLE_EMAIL.match(email):
            problems.append(f"שורה {line_number}: כתובת מייל לא תקינה '{email}'")
            continue
        try:
            grade = float(raw_grade.split("/")[0].strip())
            if grade < 0:
                raise ValueError
        except ValueError:
            problems.append(f"שורה {line_number}: ציון לא תקין '{raw_grade}' ({email})")
            continue
        if email in grades:
            problems.append(f"שורה {line_number}: {email} מופיע יותר מפעם אחת (נלקחה השורה האחרונה)")
        comment = (row.get(comment_column) or "").strip() if comment_column else ""
        grades[email] = (grade, comment)
    return grades, problems


# --------------------------------------------------------------------------
# Student login with a one-time email code
# --------------------------------------------------------------------------

def _code_hash(email, code):
    key = current_app.secret_key
    key = key if isinstance(key, bytes) else str(key).encode()
    return hmac.new(key, f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def _is_known_student(db, email):
    if email in ALLOWED_EMAILS:
        return True
    return db.execute("SELECT 1 FROM homework_submissions WHERE email = ? LIMIT 1", (email,)).fetchone() is not None


@homework_bp.route("/api/homework/login/request-code", methods=["POST"])
def request_code():
    email = ((request.json or {}).get("email") or "").strip().lower()
    if not SIMPLE_EMAIL.match(email):
        return _error("נא להזין כתובת מייל תקינה.", 400)

    generic = {"success": True, "message": "אם הכתובת רשומה בקורס, נשלח אליה קוד כניסה."}
    db = get_db()
    if not _is_known_student(db, email):
        return jsonify(generic)

    now = time.time()
    previous = db.execute("SELECT created_at FROM login_codes WHERE email = ?", (email,)).fetchone()
    if previous and now - previous["created_at"] < LOGIN_CODE_RESEND_SECONDS:
        wait = int(LOGIN_CODE_RESEND_SECONDS - (now - previous["created_at"])) + 1
        return _error(f"נא להמתין {wait} שניות לפני בקשת קוד חדש.", 429)

    code = f"{secrets.randbelow(1_000_000):06d}"
    db.execute(
        "INSERT OR REPLACE INTO login_codes (email, code_hash, created_at, attempts) VALUES (?, ?, ?, 0)",
        (email, _code_hash(email, code), now),
    )
    db.commit()

    try:
        channel = send_login_code(email, code)
    except Exception:
        traceback.print_exc()
        db.execute("DELETE FROM login_codes WHERE email = ?", (email,))
        db.commit()
        return _error("שליחת המייל נכשלה. נסו שוב מאוחר יותר.", 502)

    if channel == "log":
        generic["message"] += " (שרת בדיקה: לא הוגדר שירות מייל, הקוד הודפס ביומן השרת.)"
    return jsonify(generic)


@homework_bp.route("/api/homework/login/verify", methods=["POST"])
def verify_code():
    data = request.json or {}
    email = (data.get("email") or "").strip().lower()
    code = re.sub(r"\D", "", str(data.get("code") or ""))
    db = get_db()

    row = db.execute("SELECT code_hash, created_at FROM login_codes WHERE email = ?", (email,)).fetchone()
    if not row or time.time() - row["created_at"] > LOGIN_CODE_TTL_SECONDS:
        return _error("הקוד פג תוקף או לא נמצא. בקשו קוד חדש.", 400)

    # Count the attempt before checking, so parallel guesses can't exceed the limit.
    cursor = db.execute(
        "UPDATE login_codes SET attempts = attempts + 1 WHERE email = ? AND attempts < ?",
        (email, LOGIN_CODE_MAX_ATTEMPTS),
    )
    db.commit()
    if cursor.rowcount != 1:
        db.execute("DELETE FROM login_codes WHERE email = ?", (email,))
        db.commit()
        return _error("יותר מדי ניסיונות. בקשו קוד חדש.", 400)

    if not hmac.compare_digest(row["code_hash"], _code_hash(email, code)):
        return _error("קוד שגוי.", 400)

    db.execute("DELETE FROM login_codes WHERE email = ?", (email,))
    db.commit()
    session["student_email"] = email
    session.permanent = True
    return jsonify({"success": True, "email": email})


@homework_bp.route("/api/homework/logout", methods=["POST"])
def student_logout():
    session.pop("student_email", None)
    return jsonify({"success": True})


# --------------------------------------------------------------------------
# Student: own homework and reviews
# --------------------------------------------------------------------------

@homework_bp.route("/api/homework/me")
@student_required
def student_overview():
    email = session["student_email"]
    rows = get_db().execute("""
        SELECT a.id, a.title, a.max_grade, s.grade, s.teacher_comment, s.filename, s.uploaded_at,
               r.status AS review_status, r.updated_at AS review_updated_at
        FROM homework_submissions s
        JOIN homework_assignments a ON a.id = s.assignment_id
        LEFT JOIN homework_reviews r ON r.assignment_id = s.assignment_id AND r.email = s.email
        WHERE s.email = ? ORDER BY a.id DESC
    """, (email,)).fetchall()
    return jsonify({
        "email": email,
        "assignments": [
            {
                "id": row["id"],
                "title": row["title"],
                "max_grade": row["max_grade"],
                "grade": row["grade"],
                "comment": row["teacher_comment"],
                "filename": row["filename"],
                "review_status": _review_status(row),
            }
            for row in rows
        ],
    })


@homework_bp.route("/api/homework/assignments/<int:assignment_id>/review", methods=["GET", "POST"])
@student_required
def student_review(assignment_id):
    email = session["student_email"]
    db = get_db()
    if not db.execute(
        "SELECT 1 FROM homework_submissions WHERE assignment_id = ? AND email = ?", (assignment_id, email)
    ).fetchone():
        return _error("לא נמצאה הגשה שלך למטלה זו.", 404)

    if request.method == "POST":
        start_review(db, assignment_id, email)

    row = db.execute(
        "SELECT status AS review_status, updated_at AS review_updated_at, review "
        "FROM homework_reviews WHERE assignment_id = ? AND email = ?",
        (assignment_id, email),
    ).fetchone()
    status = _review_status(row)
    return jsonify({
        "status": status,
        "review": row["review"] if row and status == "done" else None,
        "message": "יצירת המשוב נכשלה. נסו שוב." if status == "error" else None,
    })
