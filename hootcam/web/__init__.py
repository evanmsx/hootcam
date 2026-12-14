"""Register every blueprint on the app."""

from . import api, media, pages, status, stream


def register_blueprints(app):
    for blueprint in (
        pages.bp,
        stream.bp,
        status.bp,
        api.bp,
        media.bp,
    ):
        app.register_blueprint(blueprint)
