"""HootCam 2.1 — Night Studio application package."""

import atexit
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from flask import Flask

from .config import load_config
from .studio import Studio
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
    overrides = dict(overrides or {})
    app.config.update(overrides)

    if app.config.get("TESTING"):
        # Never read or write the real settings file from a test run.
        if "SETTINGS_PATH" not in overrides:
            folder = Path(tempfile.mkdtemp(prefix="hootcam-test-"))
            app.config["SETTINGS_PATH"] = str(folder / "settings.json")
        app.config["PERSIST_SETTINGS"] = bool(
            overrides.get("PERSIST_SETTINGS", False)
        )

    studio = Studio(app.config, persist=app.config.get("PERSIST_SETTINGS", True))
    app.extensions["hootcam"] = SimpleNamespace(
        camera=studio.manager, studio=studio, started_at=time.time()
    )
    register_blueprints(app)

    # Release the camera when the process stops. Tests close it themselves.
    if not app.config.get("TESTING"):
        atexit.register(studio.close)

    return app
