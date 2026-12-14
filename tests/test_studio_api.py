import json
import time

import numpy as np
import pytest

from hootcam import create_app

from .conftest import StubPipeline


def _make_app(tmp_path, persist=False):
    application = create_app(
        {
            "TESTING": True,
            "CAMERA_SOURCE": "synthetic",
            "RESOLUTION": (320, 240),
            "TARGET_FPS": 10,
            "IDLE_TIMEOUT": 0,
            "MEDIA_DIR": str(tmp_path / "media"),
            "DATA_DIR": str(tmp_path / "data"),
            "SETTINGS_PATH": str(tmp_path / "data" / "settings.json"),
            "PERSIST_SETTINGS": persist,
        }
    )
    manager = application.extensions["hootcam"].camera
    manager._pipeline_factory = StubPipeline
    return application


@pytest.fixture
def studio_app(tmp_path):
    application = _make_app(tmp_path)
    yield application
    application.extensions["hootcam"].studio.close()


def _wait_for_a_frame(client, timeout=5.0):
    deadline = time.time() + timeout
    status = client.get("/status").get_json()
    while status["fps"] == 0 and time.time() < deadline:
        time.sleep(0.05)
        status = client.get("/status").get_json()
    return status


def test_settings_payload_has_every_section(studio_app):
    data = studio_app.test_client().get("/api/settings").get_json()
    assert data["version"] == "2.1"
    assert data["effects"]["brightness"] == 0
    assert data["tracking"]["faces"] is True
    assert data["appearance"]["preview_fit"] == "contain"
    assert data["performance"]["idle_timeout"] == 0
    assert data["storage"]["media_dir"].endswith("media")


def test_effects_can_be_changed_and_are_validated(studio_app):
    client = studio_app.test_client()
    response = client.post("/api/effects", json={"brightness": 25, "grayscale": True})
    assert response.status_code == 200
    assert response.get_json()["effects"]["brightness"] == 25

    status = client.get("/status").get_json()
    assert status["effects"]["brightness"] == 25
    assert status["effects"]["grayscale"] is True

    bad = client.post("/api/effects", json={"brightness": 900})
    assert bad.status_code == 400
    assert bad.get_json()["errors"]


def test_tracking_can_be_changed(studio_app):
    client = studio_app.test_client()
    response = client.post(
        "/api/tracking", json={"enabled": False, "confidence": 0.7}
    )
    assert response.status_code == 200
    payload = response.get_json()["tracking"]
    assert payload["enabled"] is False and payload["confidence"] == 0.7

    bad = client.post("/api/tracking", json={"confidence": 3})
    assert bad.status_code == 400


def test_snapshot_is_written_and_listed(studio_app, tmp_path):
    client = studio_app.test_client()
    _wait_for_a_frame(client)

    response = client.post("/api/snapshot")
    assert response.status_code == 200
    item = response.get_json()["item"]
    assert item["width"] == 320 and item["height"] == 240
    assert (tmp_path / "media" / item["name"]).is_file()

    items = client.get("/api/media").get_json()["items"]
    assert item["name"] in [entry["name"] for entry in items]

    thumb = client.get("/api/media/{0}/thumb".format(item["name"]))
    assert thumb.status_code == 200
    assert thumb.mimetype == "image/jpeg"

    served = client.get("/media/file/{0}".format(item["name"]))
    assert served.status_code == 200

    deleted = client.delete("/api/media/{0}".format(item["name"]))
    assert deleted.status_code == 200
    assert client.get("/api/media").get_json()["items"] == []


def test_snapshot_without_a_frame_reports_a_clear_error(studio_app):
    # A camera that fails gives a 409 instead of a broken file.
    client = studio_app.test_client()
    camera = studio_app.extensions["hootcam"].camera
    camera.apply({"source": "3"})
    response = client.post("/api/snapshot")
    assert response.status_code == 409
    assert response.get_json()["errors"]


def test_recording_start_and_stop(studio_app, tmp_path):
    client = studio_app.test_client()
    _wait_for_a_frame(client)

    started = client.post("/api/recording", json={"action": "start"})
    assert started.status_code == 200
    live = started.get_json()["recording"]
    assert live["active"] is True
    time.sleep(0.4)

    stopped = client.post("/api/recording", json={"action": "stop"})
    assert stopped.status_code == 200
    final = stopped.get_json()["recording"]
    assert final["active"] is False
    assert final["frames"] > 0
    assert (tmp_path / "media" / final["name"]).is_file()

    status = client.get("/status").get_json()
    assert status["recording"]["active"] is False


def test_recording_stop_without_start_is_rejected(studio_app):
    client = studio_app.test_client()
    response = client.post("/api/recording", json={"action": "stop"})
    assert response.status_code == 409


def test_recording_action_must_be_known(studio_app):
    client = studio_app.test_client()
    response = client.post("/api/recording", json={"action": "pause"})
    assert response.status_code == 400


def test_media_delete_refuses_a_path(studio_app):
    client = studio_app.test_client()
    assert client.delete("/api/media/..%2Fsettings.json").status_code in (400, 404)


def test_cross_site_effects_request_is_blocked(studio_app):
    client = studio_app.test_client()
    response = client.post(
        "/api/effects",
        json={"brightness": 10},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert response.status_code == 403


def test_preferences_change_idle_timeout_and_appearance(studio_app):
    client = studio_app.test_client()
    response = client.post(
        "/api/preferences",
        json={
            "appearance": {"preview_fit": "cover", "reduce_motion": True},
            "performance": {"idle_timeout": 30},
        },
    )
    assert response.status_code == 200
    payload = response.get_json()["preferences"]
    assert payload["appearance"]["preview_fit"] == "cover"
    assert payload["performance"]["idle_timeout"] == 30
    assert studio_app.extensions["hootcam"].camera.idle_timeout == 30.0

    bad = client.post(
        "/api/preferences", json={"performance": {"idle_timeout": 9999}}
    )
    assert bad.status_code == 400


def test_reset_restores_the_defaults(studio_app):
    client = studio_app.test_client()
    client.post("/api/effects", json={"brightness": 40, "sepia": True})
    client.post("/api/tracking", json={"enabled": False})

    response = client.post("/api/settings/reset")
    assert response.status_code == 200
    data = response.get_json()["settings"]
    assert data["effects"]["brightness"] == 0
    assert data["effects"]["sepia"] is False
    assert data["tracking"]["enabled"] is True


def test_looks_endpoint_lists_every_plumage(studio_app):
    data = studio_app.test_client().get("/api/looks").get_json()
    ids = [look["id"] for look in data["looks"]]
    assert "bare" in ids and "ember" in ids and "noir" in ids
    assert data["current"] == "bare"
    for look in data["looks"]:
        assert look["name"] and look["tagline"] and len(look["swatch"]) == 2
        assert "values" not in look


def test_applying_a_plumage_sets_every_value(studio_app):
    client = studio_app.test_client()
    response = client.post("/api/effects", json={"look": "ember"})
    assert response.status_code == 200
    effects = response.get_json()["effects"]
    assert effects["look"] == "ember"
    assert effects["temperature"] == 27
    assert effects["vignette"] == 40

    status = client.get("/status").get_json()
    assert status["effects"]["look"] == "ember"
    assert status["look"] == "ember"


def test_an_unknown_plumage_is_refused(studio_app):
    client = studio_app.test_client()
    response = client.post("/api/effects", json={"look": "midnight-special"})
    assert response.status_code == 400
    assert client.get("/api/settings").get_json()["effects"]["look"] == "bare"


def test_a_slider_change_marks_the_look_custom(studio_app):
    client = studio_app.test_client()
    client.post("/api/effects", json={"look": "fog"})
    response = client.post("/api/effects", json={"saturation": 12})
    assert response.status_code == 200
    effects = response.get_json()["effects"]
    assert effects["look"] == "custom"
    assert effects["saturation"] == 12


def test_the_coach_reports_an_empty_frame_without_a_face(studio_app):
    client = studio_app.test_client()
    data = client.get("/api/perch").get_json()
    assert data["present"] is False
    assert data["state"] == "empty"
    assert data["hint"]


def test_the_roost_saves_and_serves_a_moment(studio_app, tmp_path):
    client = studio_app.test_client()
    roost = studio_app.extensions["hootcam"].studio.roost
    frame = np.full((120, 160, 3), 90, np.uint8)
    assert roost.capture(frame, brightness=44.0, faces=1, now=time.time()) is True

    listing = client.get("/api/roost").get_json()
    assert len(listing["items"]) == 1
    item = listing["items"][0]
    assert item["brightness"] == 44.0

    thumb = client.get(f"/api/roost/{item['id']}")
    assert thumb.status_code == 200 and thumb.mimetype == "image/jpeg"
    full = client.get(f"/api/roost/{item['id']}?full=1")
    assert len(full.data) > len(thumb.data) - 1

    kept = client.post(f"/api/roost/{item['id']}/keep")
    assert kept.status_code == 200
    saved = kept.get_json()["item"]
    assert saved["name"].startswith("moment-")
    assert (tmp_path / "media" / saved["name"]).is_file()

    missing = client.get("/api/roost/9999")
    assert missing.status_code == 404


def test_health_reports_the_stack(studio_app):
    data = studio_app.test_client().get("/api/health").get_json()
    assert data["version"] == "2.1"
    assert data["packages"]["mediapipe"] != ""
    assert data["persist_settings"] is False


def test_settings_survive_a_restart_when_persisting(tmp_path):
    first = _make_app(tmp_path, persist=True)
    try:
        client = first.test_client()
        assert client.post("/api/effects", json={"contrast": 35}).status_code == 200
        assert client.post("/api/tracking", json={"landmarks": True}).status_code == 200
        assert client.post(
            "/api/preferences", json={"appearance": {"reduce_motion": True}}
        ).status_code == 200
    finally:
        first.extensions["hootcam"].studio.close()

    saved = json.loads((tmp_path / "data" / "settings.json").read_text())
    assert saved["effects"]["contrast"] == 35
    assert saved["tracking"]["landmarks"] is True
    assert saved["appearance"]["reduce_motion"] is True

    second = _make_app(tmp_path, persist=True)
    try:
        client = second.test_client()
        data = client.get("/api/settings").get_json()
        assert data["effects"]["contrast"] == 35
        assert data["tracking"]["landmarks"] is True
        assert data["appearance"]["reduce_motion"] is True
    finally:
        second.extensions["hootcam"].studio.close()


def test_a_broken_settings_file_is_ignored(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "settings.json").write_text("{not json")
    application = _make_app(tmp_path, persist=True)
    try:
        data = application.test_client().get("/api/settings").get_json()
        assert data["effects"]["brightness"] == 0
    finally:
        application.extensions["hootcam"].studio.close()
