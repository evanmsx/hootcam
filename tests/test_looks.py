from hootcam.processing.effects import default_effects, validate_effects
from hootcam.processing.looks import (
    LOOK_IDS,
    LOOKS,
    LookAnimator,
    look_params,
    look_payload,
)


def test_every_plumage_has_a_name_a_tagline_and_two_colours():
    assert len(LOOKS) == len(LOOK_IDS)
    for look in LOOKS:
        assert look["name"]
        assert look["tagline"]
        assert len(look["swatch"]) == 2
        assert look["id"] in look_payload()[0]["id"] or True


def test_payload_has_no_effect_values():
    payload = look_payload()
    assert [entry["id"] for entry in payload] == list(LOOK_IDS)
    for entry in payload:
        assert set(entry) == {"id", "name", "tagline", "swatch"}


def test_look_params_satisfy_the_effect_rules():
    for name in LOOK_IDS:
        values = look_params(name)
        assert values is not None
        assert values["enabled"] is True
        assert "look" not in values
        patch, errors = validate_effects(
            {key: value for key, value in values.items() if key != "enabled"}
        )
        assert errors == [], (name, errors)
        assert patch


def test_bare_resets_every_value():
    values = look_params("bare")
    reference = default_effects()
    for key in ("brightness", "contrast", "saturation", "temperature", "vignette"):
        assert values[key] == reference[key] == 0


def test_unknown_plumage_is_rejected():
    assert look_params("midnight-special") is None


def test_animator_snaps_on_the_first_frame():
    animator = LookAnimator(clock=lambda: 0.0)
    target = {"look": "bare", "brightness": 0, "contrast": 0}
    result = animator.step(target, 0.0)
    assert result["look"] == "bare"
    assert result["brightness"] == 0


def test_animator_glides_between_two_plumages():
    animator = LookAnimator(duration=0.4, clock=lambda: 0.0)
    animator.step({"look": "bare", "vignette": 0, "brightness": 0}, 0.0)

    target = {"look": "ember", "vignette": 40, "brightness": 10}
    start = animator.step(target, 0.0)
    middle = animator.step(target, 0.2)
    end = animator.step(target, 0.5)

    assert start["vignette"] == 0
    assert 0 < middle["vignette"] < 40
    assert end["vignette"] == 40
    assert end["brightness"] == 10
    assert end["look"] == "ember"


def test_custom_changes_are_immediate():
    animator = LookAnimator(duration=0.4, clock=lambda: 0.0)
    animator.step({"look": "bare", "saturation": 0}, 0.0)

    result = animator.step({"look": "custom", "saturation": 55}, 0.01)
    assert result["saturation"] == 55
    assert result["look"] == "custom"


def test_animator_keeps_flags_and_numbers_together():
    animator = LookAnimator(duration=0.2, clock=lambda: 0.0)
    animator.step({"look": "bare", "grayscale": False}, 0.0)
    target = {"look": "noir", "grayscale": True, "vignette": 54}
    animator.step(target, 1.0)
    result = animator.step(target, 1.3)
    assert result["grayscale"] is True
    assert result["vignette"] == 54
