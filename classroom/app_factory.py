"""Flask application factory and shared app configuration."""

import secrets
from datetime import timedelta

from flask import Flask

from classroom.config import FLASK_SECRET_KEY
from classroom.database import close_db, get_db, init_db
from classroom.services.homework_review import resume_pending_reviews
from classroom.routes import register_blueprints


def create_app():
    """Create and configure the attendance application."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

    # Signed cookies for lecturer and student logins (homework reviews).
    if FLASK_SECRET_KEY:
        app.secret_key = FLASK_SECRET_KEY
    else:
        print("WARNING: FLASK_SECRET_KEY is not set; logins reset whenever the server restarts.")
        app.secret_key = secrets.token_hex(32)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)

    init_db()
    with app.app_context():
        resume_pending_reviews(get_db())
    app.teardown_appcontext(close_db)
    register_blueprints(app)
    return app
