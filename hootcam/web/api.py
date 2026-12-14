"""JSON controls for the studio page."""

from flask import Blueprint, jsonify, request

from ..camera.settings import (
    MAX_CAMERA_INDEX,
    validate_camera_update,
)
from .access import camera_manager

bp = Blueprint("api", __name__, url_prefix="/api")

MAX_BODY_BYTES = 4096


@bp.get("/devices")
def devices():
    manager = camera_manager()
    force = request.args.get("force", "").lower() in ("1", "true", "yes")
    return jsonify(
        {
            "current": manager.settings()["source"],
            "max_index": MAX_CAMERA_INDEX,
            "devices": manager.devices(force=force),
        }
    )


@bp.get("/settings")
def settings():
    return jsonify(camera_manager().settings())


@bp.post("/camera")
def update_camera():
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        return jsonify({"errors": ["Cross-site requests are not allowed."]}), 403
    if request.content_length is not None and request.content_length > MAX_BODY_BYTES:
        return jsonify({"errors": ["Request is too large."]}), 413

    payload = request.get_json(silent=True)
    changes, errors = validate_camera_update(payload)
    if errors:
        return jsonify({"errors": errors}), 400

    manager = camera_manager()
    camera = manager.apply(changes)
    return jsonify({"settings": manager.settings(), "status": camera.status()})
