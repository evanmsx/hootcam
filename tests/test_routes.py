import time

from hootcam import create_app

from .conftest import FailingCamera, FakeCamera


def test_index_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "HootCam" in body
    assert "/static/app.js" in body
    assert "/static/studio.css" in body


def test_page_has_every_section(client):
    body = client.get("/").get_data(as_text=True)
    for section in (
        "studio",
        "camera",
        "plumage",
        "perch",
        "gallery",
        "settings",
        "about",
    ):
        assert f'data-view="{section}"' in body
        assert f'id="view-{section}"' in body


def test_page_has_the_working_controls(client):
    body = client.get("/").get_data(as_text=True)
    for element_id in (
        "stream",
        "camera-source",
        "camera-resolution",
        "camera-fps",
        "apply-camera",
        "scan-devices",
        "camera-errors",
        "veil-reconnect",
        "perf-capture",
        "perf-detect",
        "perf-frame",
        "perf-late",
        "perf-dropped",
        "perf-cpu",
        "veil",
        "veil-action",
    ):
        assert f'id="{element_id}"' in body


def test_page_has_the_studio_controls(client):
    body = client.get("/").get_data(as_text=True)
    for element_id in (
        "fx-brightness",
        "fx-vignette",
        "fx-grain",
        "fx-lift",
        "fx-grayscale",
        "look-cards",
        "perch-enabled",
        "perch-hint",
        "perch-state",
        "roost-strip",
        "roost-light",
        "tracking-landmarks",
        "tracking-confidence",
        "gallery-grid",
        "media-dir",
        "btn-record",
        "btn-snapshot",
        "rec-pill",
        "overlay",
        "confirm-dialog",
        "player-dialog",
        "moment-dialog",
    ):
        assert f'id="{element_id}"' in body
    assert "Not built yet" not in body


def test_preview_lives_outside_the_switching_views(client):
    body = client.get("/").get_data(as_text=True)
    assert body.index('id="stream"') < body.index('id="view-studio"')


def test_stylesheet_is_served(client):
    response = client.get("/static/studio.css")
    assert response.status_code == 200
    assert "--ember" in response.get_data(as_text=True)


def test_static_script_is_served(client):
    response = client.get("/static/app.js")
    assert response.status_code == 200
    assert "refreshStatus" in response.get_data(as_text=True)


def test_status_reports_the_camera(app, client):
    app.extensions["hootcam"].camera.get = lambda: FakeCamera()
    response = client.get("/status")
    assert response.status_code == 200
    data = response.get_json()
    assert data["fps"] == 12.5
    assert data["faces"] == 1
    assert data["pose"] is True
    assert data["error"] is None


def test_video_streams_jpeg_frames(app, client):
    app.extensions["hootcam"].camera.get = lambda: FakeCamera()
    response = client.get("/video")
    assert response.status_code == 200
    assert response.mimetype == "multipart/x-mixed-replace"
    assert b"--frame" in response.get_data()


def test_video_reports_missing_camera(app, client):
    app.extensions["hootcam"].camera.get = lambda: FailingCamera()
    response = client.get("/video")
    assert response.status_code == 503
    assert "No camera found" in response.get_data(as_text=True)


def test_old_video_feed_path_still_works(app, client):
    app.extensions["hootcam"].camera.get = lambda: FakeCamera()
    assert client.get("/video_feed").status_code == 200


def test_synthetic_camera_end_to_end():
    """The full stack without a webcam: page, status and detection thread."""
    application = create_app(
        {
            "TESTING": True,
            "CAMERA_SOURCE": "synthetic",
            "RESOLUTION": (320, 240),
            "TARGET_FPS": 10,
        }
    )
    try:
        client = application.test_client()
        assert client.get("/").status_code == 200

        deadline = time.time() + 5.0
        status = client.get("/status").get_json()
        while status["fps"] == 0 and time.time() < deadline:
            time.sleep(0.05)
            status = client.get("/status").get_json()

        assert status["running"] is True
        assert status["source_kind"] == "synthetic"
        assert status["fps"] > 0
        assert status["error"] is None
    finally:
        application.extensions["hootcam"].camera.close()
