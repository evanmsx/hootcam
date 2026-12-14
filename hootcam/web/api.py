"""JSON controls for the studio page."""

import platform
import sys
import time
from importlib.metadata import PackageNotFoundError, version

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from ..camera.settings import MAX_CAMERA_INDEX, validate_camera_update
from .access import camera_manager, studio

bp = Blueprint("api", __name__, url_prefix="/api")

MAX_BODY_BYTES = 4096


def _blocked():
    """Refuse cross-site and oversized writes. Returns a response or None."""
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        return jsonify({"errors": ["Cross-site requests are not allowed."]}), 403
    if request.content_length is not None and request.content_length > MAX_BODY_BYTES:
        return jsonify({"errors": ["Request is too large."]}), 413
    return None


def _opencv_version():
    """The wheel name differs between the desktop and headless builds."""
    for name in ("opencv-contrib-python", "opencv-contrib-python-headless"):
        found = _package(name)
        if found != "unknown":
            return found
    return "unknown"


def _package(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


# -- camera ---------------------------------------------------------------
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
    return jsonify(studio().settings_payload())


@bp.post("/camera")
def update_camera():
    blocked = _blocked()
    if blocked:
        return blocked

    payload = request.get_json(silent=True)
    changes, errors = validate_camera_update(payload)
    if errors:
        return jsonify({"errors": errors}), 400

    live = studio()
    camera = live.update_camera(changes)
    return jsonify({"settings": live.settings_payload(), "status": camera.status()})


# -- effects and tracking -------------------------------------------------
@bp.post("/effects")
def update_effects():
    blocked = _blocked()
    if blocked:
        return blocked

    state, errors = studio().update_effects(request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    return jsonify({"effects": state})


@bp.post("/tracking")
def update_tracking():
    blocked = _blocked()
    if blocked:
        return blocked

    state, errors = studio().update_tracking(request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    return jsonify({"tracking": state})


# -- plumage, perch and roost --------------------------------------------
@bp.get("/looks")
def looks():
    live = studio()
    return jsonify(
        {
            "looks": live.settings_payload()["looks"],
            "current": live.effects.get("look", "bare"),
        }
    )


@bp.get("/perch")
def perch():
    return jsonify(camera_manager().perch())


@bp.get("/roost")
def roost():
    live = studio()
    return jsonify(
        {
            "interval": live.roost.interval,
            "size": list(live.roost.size()),
            "items": live.roost_items(),
        }
    )


@bp.get("/roost/<int:item_id>")
def roost_frame(item_id):
    full = request.args.get("full", "").lower() in ("1", "true", "yes")
    data = studio().roost.get(item_id, thumb=not full)
    if not data:
        return jsonify({"errors": ["That moment is no longer in the roost."]}), 404
    return Response(data, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


@bp.post("/roost/<int:item_id>/keep")
def roost_keep(item_id):
    blocked = _blocked()
    if blocked:
        return blocked

    live = studio()
    item = live.roost.keep(item_id, live.media)
    if item is None:
        return jsonify({"errors": ["That moment is no longer in the roost."]}), 404
    return jsonify({"item": item})


# -- preferences ----------------------------------------------------------
@bp.post("/preferences")
def update_preferences():
    blocked = _blocked()
    if blocked:
        return blocked

    preferences, errors = studio().update_preferences(request.get_json(silent=True))
    if errors:
        return jsonify({"errors": errors}), 400
    return jsonify({"preferences": preferences})


@bp.post("/settings/reset")
def reset_settings():
    blocked = _blocked()
    if blocked:
        return blocked

    live = studio()
    live.restore_defaults()
    return jsonify({"settings": live.settings_payload()})


# -- snapshots and recording ----------------------------------------------
@bp.post("/snapshot")
def snapshot():
    blocked = _blocked()
    if blocked:
        return blocked

    try:
        item = studio().snapshot()
    except RuntimeError as exc:
        return jsonify({"errors": [str(exc)]}), 409
    return jsonify({"item": item})


@bp.post("/recording")
def recording():
    blocked = _blocked()
    if blocked:
        return blocked

    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action", "")).strip().lower()
    live = studio()
    try:
        if action == "start":
            recording_state = live.start_recording()
        elif action == "stop":
            recording_state = live.stop_recording()
        else:
            return (
                jsonify({"errors": ["Action must be 'start' or 'stop'."]}),
                400,
            )
    except RuntimeError as exc:
        return jsonify({"errors": [str(exc)]}), 409

    return jsonify({"recording": recording_state, "items": live.media_items()})


# -- media ----------------------------------------------------------------
@bp.get("/media")
def media_list():
    live = studio()
    return jsonify({"folder": str(live.media_dir), "items": live.media_items()})


@bp.get("/media/<path:name>/thumb")
def media_thumb(name):
    path = studio().media.thumb(name)
    if path is None:
        return jsonify({"errors": ["No preview for this file."]}), 404
    return send_file(path, mimetype="image/jpeg", max_age=120)


@bp.delete("/media/<path:name>")
def media_delete(name):
    blocked = _blocked()
    if blocked:
        return blocked
    if not studio().media.delete(name):
        return jsonify({"errors": ["That file was not found."]}), 404
    return jsonify({"deleted": name})


@bp.post("/media/reveal")
def media_reveal():
    blocked = _blocked()
    if blocked:
        return blocked

    payload = request.get_json(silent=True) or {}
    name = payload.get("name")
    live = studio()
    ok = live.media.reveal(name) if name else live.media.reveal()
    if not ok:
        return jsonify({"errors": ["HootCam cannot open that location."]}), 400
    return jsonify({"ok": True})


# -- health ---------------------------------------------------------------
@bp.get("/health")
def health():
    live = studio()
    status = live.manager.get().status()
    started = current_app.extensions["hootcam"].started_at
    return jsonify(
        {
            "version": live.settings_payload()["version"],
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {
                "flask": _package("flask"),
                "opencv": _opencv_version(),
                "mediapipe": _package("mediapipe"),
                "numpy": _package("numpy"),
            },
            "uptime_seconds": round(time.time() - started, 1),
            "camera": {
                "running": status["running"],
                "source": status["source"],
                "source_kind": status["source_kind"],
                "resolution": status["resolution"],
                "error": status["error"],
            },
            "media_dir": str(live.media_dir),
            "settings_file": str(live.store.path),
            "persist_settings": live.persist_settings,
        }
    )
