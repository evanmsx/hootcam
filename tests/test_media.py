import time

import cv2
import numpy as np

from hootcam.media.gallery import MediaLibrary, safe_name
from hootcam.media.recorder import Recorder


def _image():
    image = np.zeros((60, 80, 3), np.uint8)
    image[:, :, 1] = 180
    return image


def test_safe_name_rejects_paths():
    assert safe_name("snapshot-1.jpg") == "snapshot-1.jpg"
    assert safe_name("../secret.jpg") is None
    assert safe_name("sub/photo.jpg") is None
    assert safe_name("sub\\photo.jpg") is None
    assert safe_name(".hidden.jpg") is None
    assert safe_name("") is None
    assert safe_name(None) is None


def test_snapshot_is_saved_and_listed(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    item = library.save_jpeg(_image())
    assert item["name"].endswith(".jpg")
    assert item["width"] == 80 and item["height"] == 60
    assert (tmp_path / "media" / item["name"]).is_file()

    items = library.list()
    assert [entry["name"] for entry in items] == [item["name"]]
    assert items[0]["kind"] == "image"


def test_two_snapshots_get_different_names(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    first = library.save_jpeg(_image())
    second = library.save_jpeg(_image())
    assert first["name"] != second["name"]


def test_thumbnail_is_made_for_a_photo(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    item = library.save_jpeg(_image())
    thumb = library.thumb(item["name"])
    assert thumb is not None and thumb.is_file()
    image = cv2.imread(str(thumb))
    assert image.shape[1] == 80  # already smaller than the 320 px thumbnail


def test_list_ignores_other_files_and_folders(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    library.save_jpeg(_image())
    (tmp_path / "media" / "notes.txt").write_text("x")
    (tmp_path / "media" / "sub").mkdir()
    (tmp_path / "media" / "sub" / "photo.jpg").write_bytes(b"x")

    items = library.list()
    assert len(items) == 1
    assert items[0]["kind"] == "image"


def test_delete_works_and_refuses_traversal(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    item = library.save_jpeg(_image())
    assert library.delete(item["name"]) is True
    assert library.list() == []
    assert library.delete(item["name"]) is False
    assert library.delete("../settings.json") is False


def test_path_returns_none_for_missing_or_unsafe_names(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    assert library.path("missing.jpg") is None
    assert library.path("../x.jpg") is None


def test_recorder_writes_a_playable_file(tmp_path):
    recorder = Recorder(tmp_path, (64, 48), 10)
    try:
        assert recorder.start() is True
        assert recorder.active is True
        for _ in range(10):
            recorder.submit(np.full((48, 64, 3), 120, np.uint8))
            time.sleep(0.01)
    finally:
        info = recorder.stop()

    assert info["active"] is False
    assert info["frames"] >= 5
    path = tmp_path / info["name"]
    assert path.is_file()

    capture = cv2.VideoCapture(str(path))
    try:
        assert capture.isOpened()
        ok, frame = capture.read()
        assert ok and frame.shape[1] == 64
        assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) >= 5
    finally:
        capture.release()


def test_recorder_reports_when_no_recording_runs(tmp_path):
    recorder = Recorder(tmp_path, (32, 32), 10)
    info = recorder.stop()
    assert info["active"] is False


def test_library_can_change_folder(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    target = tmp_path / "other"
    assert library.set_folder(str(target)) is None
    assert library.folder == target
    assert target.is_dir()


def test_library_rejects_a_relative_folder(tmp_path):
    library = MediaLibrary(tmp_path / "media", tmp_path / "thumbs")
    assert library.set_folder("relative/path") is not None
    assert library.folder == tmp_path / "media"
