"""Register all application route blueprints."""

from .pages import pages_bp
from .api import api_bp
from .video import video_bp
from .homework import homework_bp


def register_blueprints(app):
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(video_bp)
    app.register_blueprint(homework_bp)
