"""Browser pages and poll routes."""

from datetime import datetime

from flask import Blueprint, redirect, render_template, request

from classroom.config import ALLOWED_EMAILS
from classroom.database import IntegrityError, get_db
from classroom.services.security import generate_session_token, is_token_valid


pages_bp = Blueprint("pages", __name__)


def split_poll_options(options_text):
    """Return poll choices in the order the lecturer wrote them."""
    seen = []
    for option in (options_text or "").split(","):
        label = option.strip()
        if label and label not in seen:
            seen.append(label)
    return seen


def poll_summary(db):
    """Count total votes and the votes for every option on the latest poll.

    An ended poll is still included so the lecturer can read the final numbers.
    Options that nobody picked stay in the list with a count of zero.
    """
    poll = db.execute(
        "SELECT * FROM polls ORDER BY is_active DESC, id DESC LIMIT 1"
    ).fetchone()
    if poll is None:
        return {
            "success": True,
            "poll_id": None,
            "active": False,
            "question": None,
            "created_at": None,
            "total_votes": 0,
            "options": [],
        }

    options = split_poll_options(poll["options"])
    rows = db.execute(
        "SELECT choice, COUNT(*) AS votes FROM poll_votes "
        "WHERE poll_id = ? GROUP BY choice",
        (poll["id"],),
    ).fetchall()
    counts = {row["choice"]: row["votes"] for row in rows}
    total = sum(counts.values())

    listed = []
    for label in options:
        votes = counts.pop(label, 0)
        listed.append({
            "label": label,
            "votes": votes,
            "percent": round((votes / total) * 100, 1) if total else 0,
        })
    for label, votes in counts.items():
        listed.append({
            "label": label,
            "votes": votes,
            "percent": round((votes / total) * 100, 1) if total else 0,
        })

    return {
        "success": True,
        "poll_id": poll["id"],
        "active": bool(poll["is_active"]),
        "question": poll["question"],
        "created_at": poll["created_at"],
        "total_votes": total,
        "options": listed,
    }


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
    db = get_db()
    if request.method == "POST":
        question = request.form.get("question", "").strip()
        options = request.form.get("options", "").strip()
        if question and options:
            db.execute("UPDATE polls SET is_active = 0")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            db.execute(
                "INSERT INTO polls (question, options, created_at, is_active) "
                "VALUES (?, ?, ?, 1)",
                (question, options, now),
            )
            db.commit()
            return redirect("/create-poll?created=1")
    return render_template(
        "create_poll.html",
        summary=poll_summary(db),
        created=request.args.get("created") == "1",
    )


@pages_bp.route("/poll", methods=["GET", "POST"])
def poll():
    db = get_db()
    active_poll = db.execute(
        "SELECT * FROM polls WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
    ).fetchone()

    if not active_poll:
        # poll.html shows a friendly "no active poll" state when question is empty.
        return render_template("poll.html", question=None, options=[])

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        choice = request.form.get("choice")
        if email and choice:
            if email not in ALLOWED_EMAILS:
                return render_template(
                    "poll_message.html",
                    icon="🚫",
                    title="האימייל לא נמצא ברשימת הכיתה",
                    text="רק סטודנטים הרשומים לקורס יכולים להצביע בסקר.",
                    note=f"האימייל {email} לא מופיע ברשימת הסטודנטים. "
                    "בדקו שהקלדתם את האימייל האוניברסיטאי שלכם.",
                    kind="error",
                    retry_url="/poll",
                    retry_label="נסו שוב",
                ), 403
            try:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                db.execute(
                    "INSERT INTO poll_votes (poll_id, email, choice, voted_at) "
                    "VALUES (?, ?, ?, ?)",
                    (active_poll["id"], email, choice, now),
                )
                db.commit()
                return render_template(
                    "poll_message.html",
                    icon="🎉",
                    title="תודה! ההצבעה נרשמה",
                    text="התשובה שלך נשמרה בהצלחה.",
                    note=f"בחרת: {choice}",
                    kind="success",
                )
            except IntegrityError:
                db.rollback()
                return render_template(
                    "poll_message.html",
                    icon="✋",
                    title="כבר הצבעת בסקר הזה",
                    text="אפשר להצביע פעם אחת בלבד בכל סקר.",
                    note="ההצבעה הקודמת שלך נשמרה ולא שונתה.",
                    kind="warning",
                ), 409

    options = split_poll_options(active_poll["options"])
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
