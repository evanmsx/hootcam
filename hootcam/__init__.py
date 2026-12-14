"""HootCam 2.0 application package."""

import atexit
from types import SimpleNamespace

from flask import Flask

from .camera.manager import CameraManager
from .config import load_config
from .web import register_blueprints


def create_app(overrides=None):
    """Build the Flask app. Tests pass overrides instead of environment values."""
    app = Flask(
        __name__,
        template_folder="web/templates",
        static_folder="web/static",
        static_url_path="/static",
    )
    app.config.from_mapping(load_config())
    if overrides:
        app.config.update(overrides)

    manager = CameraManager(app.config)
    app.extensions["hootcam"] = SimpleNamespace(camera=manager)
    register_blueprints(app)

    # Release the camera when the process stops. Tests close it themselves.
    if not app.config.get("TESTING"):
        atexit.register(manager.close)

    return app
