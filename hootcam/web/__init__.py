"""Browser routes, split by job: pages, stream, status, JSON controls."""

from .api import bp as api_bp
from .pages import bp as pages_bp
from .status import bp as status_bp
from .stream import bp as video_bp


def register_blueprints(app):
    for blueprint in (pages_bp, video_bp, status_bp, api_bp):
        app.register_blueprint(blueprint)
