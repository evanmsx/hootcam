"""Shared access to the studio for the web layer."""

from flask import current_app


def camera_manager():
    """Return the manager stored on the app, so tests can replace it."""
    return current_app.extensions["hootcam"].camera


def studio():
    """Return the live studio object."""
    return current_app.extensions["hootcam"].studio


def camera_status():
    return camera_manager().get().status()
