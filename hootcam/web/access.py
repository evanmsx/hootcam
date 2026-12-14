"""Shared access to the camera manager for the web layer."""

from flask import current_app


def camera_manager():
    """Return the manager stored on the app, so tests can replace it."""
    return current_app.extensions["hootcam"].camera


def camera_status():
    return camera_manager().get().status()
