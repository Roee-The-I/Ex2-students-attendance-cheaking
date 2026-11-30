"""Browser pages and poll routes."""

import sqlite3
from datetime import datetime

from flask import Blueprint, render_template, render_template_string, request

from database import get_db
from security import generate_session_token, is_token_valid


pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def home():
    return render_template("home.html")


@pages_bp.route("/qr")
def qr_page():
    return render_template("lecturer.html")


@pages_bp.route("/comments")
def comments():
    return render_template("comments.html")


@pages_bp.route("/create-poll", methods=["GET", "POST"])
def create_poll():
    if request.method == "POST":
        question = request.form.get("question", "").strip()
        options = request.form.get("options", "").strip()
        if question and options:
            db = get_db()
            db.execute("UPDATE polls SET is_active = 0")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            db.execute(
                "INSERT INTO polls (question, options, created_at, is_active) "
                "VALUES (?, ?, ?, 1)",
                (question, options, now),
            )
            db.commit()
            return render_template_string(
                "<h2>הסקר נוצר בהצלחה!</h2>"
                "<a href='/poll'>צפה בסקר</a> | "
                "<a href='/create-poll'>צור עוד</a>"
            )
    return render_template("create_poll.html")


@pages_bp.route("/poll", methods=["GET", "POST"])
def poll():
    db = get_db()
    active_poll = db.execute(
        "SELECT * FROM polls WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
    ).fetchone()

    if not active_poll:
        return "<h2>אין סקר פעיל כרגע</h2><a href='/'>חזרה</a>"

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        choice = request.form.get("choice")
        if email and choice:
            try:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                db.execute(
                    "INSERT INTO poll_votes (poll_id, email, choice, voted_at) "
                    "VALUES (?, ?, ?, ?)",
                    (active_poll["id"], email, choice, now),
                )
                db.commit()
                return "<h2>תודה! ההצבעה נרשמה</h2><a href='/poll'>חזרה</a>"
            except sqlite3.IntegrityError:
                return "<h2>כבר הצבעת בסקר הזה</h2><a href='/poll'>חזרה</a>"

    options = [
        option.strip()
        for option in active_poll["options"].split(",")
        if option.strip()
    ]
    return render_template("poll.html", question=active_poll["question"], options=options)


@pages_bp.route("/lecturer")
def lecturer():
    return render_template("lecturer_home.html")


@pages_bp.route("/checkin")
def checkin():
    qr_token = request.args.get("token", "")
    if not is_token_valid(qr_token):
        return (
            "<h2 style='text-align:center;margin-top:60px;'>"
            "⏰ Session expired. Please scan the QR code again."
            "</h2>",
            403,
        )
    session_token = generate_session_token()
    return render_template("student.html", token=session_token)
