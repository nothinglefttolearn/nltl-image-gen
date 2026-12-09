import random
from dataclasses import FrozenInstanceError

import pytest
from PIL import Image, ImageChops

from nltl_image import FORMS, Overlay, shape_mask

SIZE = 400


def formed(shape="face", **settings):
    return Overlay(**settings).apply(shape_mask(shape, SIZE), random.Random(0))


def same(a, b):
    return ImageChops.difference(a, b).getbbox() is None


def soft_pixels(mask):
    """How many pixels are neither empty nor fully inked."""
    return sum(mask.histogram()[1:255])


def inked(mask, xy):
    return mask.getpixel(xy) == 255


def test_xor_inks_where_exactly_one_of_shape_and_copy_is():
    face = shape_mask("face", SIZE)
    copy = face.transpose(Image.Transpose.ROTATE_90)
    result = formed()
    for xy in [(x, y) for x in range(5, SIZE, 37) for y in range(5, SIZE, 37)]:
        assert inked(result, xy) == (inked(face, xy) != inked(copy, xy)), xy


@pytest.mark.parametrize(
    ("combine", "expected"),
    [
        ("union", ImageChops.lighter),
        ("intersect", ImageChops.darker),
        ("subtract", ImageChops.subtract),
        ("xor", ImageChops.difference),
    ],
)
def test_combines(combine, expected):
    face = shape_mask("face", SIZE)
    copy = face.transpose(Image.Transpose.ROTATE_90)
    assert same(formed(combine=combine), expected(face, copy))


def test_can_ink_outside_the_shape():
    face = shape_mask("face", SIZE)
    assert ImageChops.subtract(formed(), face).getbbox() is not None


def test_a_full_turn_cancels_out_under_xor():
    assert formed(angle=360).getbbox() is None


def test_quarter_turns_keep_hard_edges():
    assert soft_pixels(formed(angle=90)) == 0


def test_other_angles_stay_square_and_anti_aliased():
    result = formed(angle=30, combine="union")
    assert result.size == (SIZE, SIZE) and result.mode == "L"
    assert soft_pixels(result) > 0


def test_turns_about_the_padded_square_centre():
    # space touches all four sides of the inner square, and a quarter turn of
    # the inner square is itself, so the union stays inside it.
    padding = 50
    mask = Overlay(combine="union").apply(
        shape_mask("space", SIZE, padding), random.Random(0)
    )
    assert mask.getbbox() == (padding, padding, SIZE - padding, SIZE - padding)


def test_rejects_unknown_combine():
    with pytest.raises(ValueError, match="combine must be one of"):
        Overlay(combine="and")


def test_settings_are_frozen():
    with pytest.raises(FrozenInstanceError):
        Overlay().angle = 10  # type: ignore[misc]


def test_registered_by_name():
    assert FORMS["overlay"] is Overlay
    assert Overlay.name == "overlay"
