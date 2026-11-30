"""Flask application factory and shared app configuration."""

from flask import Flask

from database import close_db, init_db
from routes import register_blueprints


def create_app():
    """Create and configure the attendance application."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

    init_db()
    app.teardown_appcontext(close_db)
    register_blueprints(app)
    return app
