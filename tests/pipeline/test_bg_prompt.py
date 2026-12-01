from dataclasses import replace

import pytest
from PIL import Image

from pipeline.bg_prompt import (
    DETAILS,
    MOODS,
    PALETTES,
    STYLES,
    BackgroundSpec,
    apply_palette_lock,
    build_prompt,
)

BASE = BackgroundSpec(subject="a quiet house on a hill")
CONTROLS = {"style": STYLES, "mood": MOODS, "palette": PALETTES, "detail": DETAILS}


def test_subject_and_style_lead_the_prompt():
    built = build_prompt(replace(BASE, style="sketch"))
    assert built.positive.startswith("colored ink sketch of a quiet house on a hill")


@pytest.mark.parametrize("field", list(CONTROLS))
def test_each_control_changes_only_its_own_words(field):
    """Switching one control swaps exactly that control's fragment, nothing else."""
    options = list(CONTROLS[field])
    a = build_prompt(replace(BASE, **{field: options[0]}))
    for other in options[1:]:
        b = build_prompt(replace(BASE, **{field: other}))
        changed = {k for k in a.parts if a.parts[k] != b.parts[k]}
        expected = {"style": "Style + subject"}.get(field, field.capitalize())
        assert changed == {expected}, (field, other, changed)


def test_every_option_has_distinct_words():
    for field, options in CONTROLS.items():
        prompts = {build_prompt(replace(BASE, **{field: k})).positive for k in options}
        assert len(prompts) == len(options), field


def test_negative_prompt_follows_choices():
    mono = build_prompt(replace(BASE, palette="mono"))
    assert "colorful" in mono.negative
    minimal = build_prompt(replace(BASE, detail="minimal"))
    assert "cluttered" in minimal.negative
    assert "text" in minimal.negative  # base negatives always present


def test_from_dict_ignores_unknown_options():
    spec = BackgroundSpec.from_dict({"style": "cubism", "mood": "warm", "seed": "7", "junk": 1})
    assert spec.style == BackgroundSpec().style
    assert spec.mood == "warm"
    assert spec.seed == 7


def test_palette_lock_maps_luminance_onto_palette_ramp():
    stops = PALETTES["brand"].stops
    black = apply_palette_lock(Image.new("RGB", (4, 4), (0, 0, 0)), "brand", strength=1.0)
    white = apply_palette_lock(Image.new("RGB", (4, 4), (255, 255, 255)), "brand", strength=1.0)
    hex_ = lambda px: "#%02X%02X%02X" % px
    assert hex_(black.getpixel((0, 0))) == stops[0].upper()   # darkest stop
    assert hex_(white.getpixel((0, 0))) == stops[-1].upper()  # lightest stop
    img = Image.new("RGB", (8, 8), (200, 30, 200))
    assert apply_palette_lock(img, "brand", strength=0).getpixel((0, 0)) == (200, 30, 200)


def test_default_square_crop_matches_generator_center():
    from pipeline.background import crop_square, default_square_crop

    land = Image.new("RGB", (3440, 1800))
    for x in range(0, 3440, 10):
        land.putpixel((x, 900), (x % 256, 0, 0))
    expected = land.crop((820, 0, 2620, 1800))
    assert crop_square(land, default_square_crop()).tobytes() == expected.tobytes()


def test_square_crop_is_clamped_inside_the_image():
    from pipeline.background import MIN_CROP_SIDE, clamp_square_crop

    c = clamp_square_crop({"x": 2.0, "y": -1, "s": 0.01}, 3440, 1800)
    assert c["s"] == MIN_CROP_SIDE
    assert c["y"] == 0
    assert abs(c["x"] - (1 - MIN_CROP_SIDE * 1800 / 3440)) < 1e-9


def test_zoomed_crop_takes_the_requested_region():
    from pipeline.background import crop_square

    land = Image.new("RGB", (3440, 1800), (0, 0, 0))
    land.paste((255, 0, 0), (0, 900, 900, 1800))  # red block bottom-left
    out = crop_square(land, {"x": 0.0, "y": 0.5, "s": 0.5}, size=100)
    assert out.size == (100, 100)
    assert out.getpixel((50, 50)) == (255, 0, 0)
