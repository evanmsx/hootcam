"""Serve saved photos and videos to the page."""

from flask import Blueprint, Response, send_file

from .access import studio

bp = Blueprint("media", __name__)


@bp.get("/media/file/<path:name>")
def media_file(name):
    path = studio().media.path(name)
    if path is None:
        return Response("File not found.", status=404, mimetype="text/plain")
    return send_file(path, conditional=True, max_age=0)
