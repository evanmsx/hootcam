import numpy as np

from hootcam.processing.effects import (
    EffectRenderer,
    default_effects,
    validate_effects,
)


def _frame():
    frame = np.zeros((40, 60, 3), np.uint8)
    frame[:, :, 2] = 120  # red
    frame[:, :, 1] = 60
    frame[:, :, 0] = 30
    return frame


def test_default_settings_are_neutral():
    effects = default_effects()
    assert EffectRenderer.is_neutral(effects) is True


def test_brightness_makes_the_picture_lighter():
    effects = default_effects()
    effects["brightness"] = 40
    frame = _frame()
    result = EffectRenderer().apply(frame.copy(), effects)
    assert result.mean() > frame.mean()


def test_contrast_and_brightness_keep_the_frame_shape():
    effects = default_effects()
    effects["contrast"] = 50
    effects["brightness"] = -20
    frame = _frame()
    result = EffectRenderer().apply(frame.copy(), effects)
    assert result.shape == frame.shape
    assert result.dtype == np.uint8


def test_grayscale_makes_all_channels_equal():
    effects = default_effects()
    effects["grayscale"] = True
    result = EffectRenderer().apply(_frame(), effects)
    assert np.array_equal(result[:, :, 0], result[:, :, 1])
    assert np.array_equal(result[:, :, 1], result[:, :, 2])


def test_sepia_warms_a_grey_picture():
    frame = np.full((20, 20, 3), 120, np.uint8)
    effects = default_effects()
    effects["sepia"] = True
    result = EffectRenderer().apply(frame, effects)
    assert int(result[:, :, 2].mean()) > int(result[:, :, 0].mean())


def test_temperature_moves_red_and_blue_in_opposite_directions():
    frame = np.full((10, 10, 3), 120, np.uint8)
    effects = default_effects()
    effects["temperature"] = 50
    result = EffectRenderer().apply(frame, effects)
    assert int(result[:, :, 2].mean()) > 120
    assert int(result[:, :, 0].mean()) < 120


def test_saturation_zero_removes_colour():
    effects = default_effects()
    effects["saturation"] = -100
    result = EffectRenderer().apply(_frame(), effects)
    assert np.array_equal(result[:, :, 0], result[:, :, 1])


def test_blur_and_sharpen_keep_the_image_usable():
    frame = _frame()
    frame[20:24, 28:32] = 255
    blur = default_effects()
    blur["blur"] = 4
    sharp = default_effects()
    sharp["sharpen"] = 80
    renderer = EffectRenderer()
    blurry = renderer.apply(frame.copy(), blur)
    sharpened = renderer.apply(frame.copy(), sharp)
    assert blurry.shape == frame.shape and sharpened.shape == frame.shape
    assert int(blurry[22, 30].mean()) < 255


def test_mirror_swaps_left_and_right():
    frame = np.zeros((10, 20, 3), np.uint8)
    frame[:, :10] = 255
    effects = default_effects()
    effects["mirror"] = True
    result = EffectRenderer().apply(frame, effects)
    assert int(result[:, -1].mean()) == 255
    assert int(result[:, 0].mean()) == 0


def test_vignette_darkens_the_corners_more_than_the_centre():
    effects = default_effects()
    effects["vignette"] = 80
    frame = np.full((90, 160, 3), 200, np.uint8)
    result = EffectRenderer().apply(frame, effects)
    assert result[45, 80].mean() > result[2, 2].mean()
    assert result[2, 2].mean() < 200


def test_vignette_is_off_by_default():
    frame = np.full((40, 60, 3), 200, np.uint8)
    result = EffectRenderer().apply(frame, default_effects())
    assert int(result[0, 0].mean()) == 200


def test_grain_changes_the_frame_but_keeps_its_brightness():
    effects = default_effects()
    effects["grain"] = 60
    frame = np.full((120, 160, 3), 130, np.uint8)
    result = EffectRenderer().apply(frame, effects)
    assert not np.array_equal(result, frame)
    assert abs(float(result.mean()) - 130.0) < 12.0


def test_lift_opens_the_shadows_without_blowing_the_highlights():
    effects = default_effects()
    effects["lift"] = 80
    frame = np.zeros((20, 20, 3), np.uint8)
    frame[:10, :, :] = 20
    frame[10:, :, :] = 240
    result = EffectRenderer().apply(frame, effects)
    assert result[:10].mean() > 20
    assert abs(float(result[10:].mean()) - 240.0) < 6.0


def test_new_texture_values_are_validated():
    patch, errors = validate_effects({"vignette": 30, "grain": 10, "lift": 12})
    assert errors == []
    assert patch == {"vignette": 30, "grain": 10, "lift": 12}

    _, errors = validate_effects({"vignette": 500})
    assert errors
    _, errors = validate_effects({"grain": -2})
    assert errors


def test_disabled_effects_leave_the_frame_alone():
    effects = default_effects()
    effects["enabled"] = False
    effects["brightness"] = 80
    effects["mirror"] = True
    frame = _frame()
    result = EffectRenderer().apply(frame, effects)
    assert np.array_equal(result, frame)


def test_validation_accepts_good_values():
    patch, errors = validate_effects(
        {"brightness": -20, "blur": 3, "grayscale": True, "enabled": False}
    )
    assert errors == []
    assert patch == {
        "brightness": -20,
        "blur": 3,
        "grayscale": True,
        "enabled": False,
    }


def test_validation_rejects_out_of_range_and_wrong_types():
    _, errors = validate_effects({"brightness": 500})
    assert errors

    _, errors = validate_effects({"contrast": True})
    assert errors

    _, errors = validate_effects({"saturation": "high"})
    assert errors

    _, errors = validate_effects({"sepia": "yes"})
    assert errors

    _, errors = validate_effects({"blur": 99})
    assert errors


def test_validation_needs_something_to_change():
    _, errors = validate_effects({})
    assert errors == ["No effect settings to change."]
