"""The MJPEG video stream."""

from flask import Blueprint, Response, stream_with_context

from .access import camera_manager

bp = Blueprint("video", __name__)


def _stream_response():
    camera = camera_manager().get()
    if camera.error:
        return Response(camera.error, status=503, mimetype="text/plain")
    return Response(
        stream_with_context(camera.frames()),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@bp.get("/video")
def video():
    return _stream_response()


@bp.get("/video_feed")
def video_feed():
    """Old path, kept so existing links keep working."""
    return _stream_response()
