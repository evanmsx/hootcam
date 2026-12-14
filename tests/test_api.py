import json

import pytest

from hootcam import create_app

from .conftest import StubPipeline


@pytest.fixture
def app_with_stub(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "CAMERA_SOURCE": "synthetic",
            "RESOLUTION": (320, 240),
            "TARGET_FPS": 10,
            "IDLE_TIMEOUT": 0,
            "MEDIA_DIR": str(tmp_path),
        }
    )
    manager = application.extensions["hootcam"].camera
    manager._pipeline_factory = StubPipeline
    manager._device_probe = lambda: [
        {"index": 0, "available": False},
        {"index": 1, "available": True},
    ]
    yield application
    manager.close()


@pytest.fixture
def api_client(app_with_stub):
    return app_with_stub.test_client()


def test_settings_endpoint_lists_limits(api_client):
    data = api_client.get("/api/settings").get_json()
    assert data["source"] == "synthetic"
    assert data["resolution"] == [320, 240]
    assert data["fps"] == 10
    assert [1280, 720] in data["allowed_resolutions"]
    assert data["fps_range"] == [5, 60]
    assert data["host"] == "127.0.0.1"


def test_devices_endpoint_reports_availability(api_client):
    data = api_client.get("/api/devices").get_json()
    assert data["max_index"] == 4
    assert data["current"] == "synthetic"
    assert [device["available"] for device in data["devices"]] == [False, True]


def test_devices_endpoint_can_force_a_rescan(app_with_stub, api_client):
    first = api_client.get("/api/devices").get_json()
    assert len(first["devices"]) == 2

    app_with_stub.extensions["hootcam"].camera._device_probe = lambda: [
        {"index": 0, "available": True}
    ]
    cached = api_client.get("/api/devices").get_json()
    assert len(cached["devices"]) == 2

    second = api_client.get("/api/devices?force=1").get_json()
    assert second["devices"] == [{"index": 0, "available": True}]


def test_camera_update_applies_valid_settings(api_client):
    response = api_client.post(
        "/api/camera",
        json={"source": "synthetic", "resolution": "640x360", "fps": 12},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["settings"]["resolution"] == [640, 360]
    assert body["settings"]["fps"] == 12
    assert body["status"]["resolution"] == [640, 360]
    assert body["status"]["running"] is True


def test_camera_update_rejects_a_bad_source(api_client):
    response = api_client.post("/api/camera", json={"source": "../../etc/passwd"})
    assert response.status_code == 400
    assert response.get_json()["errors"]

    for _ in range(3):
        api_client.get("/status")
    assert api_client.get("/api/settings").get_json()["source"] == "synthetic"


def test_camera_update_rejects_a_bad_frame_rate(api_client):
    response = api_client.post("/api/camera", json={"fps": 500})
    assert response.status_code == 400
    assert api_client.get("/api/settings").get_json()["fps"] == 10


def test_camera_update_rejects_a_bad_resolution(api_client):
    response = api_client.post("/api/camera", json={"resolution": "4000x3000"})
    assert response.status_code == 400


def test_camera_update_rejects_an_empty_body(api_client):
    response = api_client.post("/api/camera", data="not json", content_type="text/plain")
    assert response.status_code == 400


def test_camera_update_rejects_a_cross_site_request(api_client):
    response = api_client.post(
        "/api/camera",
        json={"fps": 20},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403


def test_camera_update_rejects_a_large_body(api_client):
    payload = json.dumps({"source": "0", "padding": "x" * 5000})
    response = api_client.post("/api/camera", data=payload, content_type="application/json")
    assert response.status_code == 413


def test_camera_update_reports_a_missing_camera(api_client):
    response = api_client.post("/api/camera", json={"source": "3"})
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"]["running"] is False
    assert body["status"]["error"]
