from hootcam.tracking.perch import GOOD, perch_guidance


def box(centre_x=0.5, centre_y=0.5, width=0.25, height=0.33):
    return [centre_x - width / 2, centre_y - height / 2, width, height]


def test_no_face_gives_a_calm_empty_state():
    result = perch_guidance([])
    assert result["present"] is False
    assert result["state"] == "empty"
    assert result["hint"]


def test_a_centred_face_is_a_good_perch():
    result = perch_guidance([box()])
    assert result["present"] is True
    assert result["state"] == "good"
    assert result["hint"] == GOOD["hint"]
    assert len(result["box"]) == 4


def test_a_small_face_asks_for_a_step_closer():
    result = perch_guidance([box(width=0.08, height=0.1)])
    assert result["state"] == "far"


def test_a_large_face_asks_for_a_step_back():
    result = perch_guidance([box(width=0.7, height=0.9)])
    assert result["state"] == "near"


def test_a_face_on_the_left_asks_to_shift_right():
    result = perch_guidance([box(centre_x=0.2)])
    assert result["state"] == "left"


def test_a_face_on_the_right_asks_to_shift_left():
    result = perch_guidance([box(centre_x=0.82)])
    assert result["state"] == "right"


def test_a_high_face_asks_for_a_camera_tilt():
    result = perch_guidance([box(centre_y=0.15)])
    assert result["state"] == "high"


def test_a_low_face_asks_for_a_camera_tilt():
    result = perch_guidance([box(centre_y=0.9)])
    assert result["state"] == "low"


def test_the_biggest_face_is_the_one_the_coach_follows():
    small = box(centre_x=0.2, width=0.1, height=0.12)
    large = box(centre_x=0.5, width=0.4, height=0.5)
    result = perch_guidance([small, large])
    assert result["state"] == "good"


def test_broken_boxes_are_ignored():
    result = perch_guidance([("a", "b", "c", "d"), None, box()])
    assert result["present"] is True
    assert result["state"] == "good"


def test_boxes_are_clamped_to_the_frame():
    result = perch_guidance([[0.9, -0.2, 0.6, 0.5]])
    x, y, w, h = result["box"]
    assert 0 <= x <= 1 and 0 <= y <= 1
    assert x + w <= 1.0001 and y + h <= 1.0001
