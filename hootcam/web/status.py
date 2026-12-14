"""Camera state as JSON, polled by the page once a second."""

from flask import Blueprint, jsonify

from .access import camera_status

bp = Blueprint("status", __name__)


@bp.get("/status")
def status():
    return jsonify(camera_status())
