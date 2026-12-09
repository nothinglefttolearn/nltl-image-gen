"""Forms: effects that change the shape itself, before any print.

A form turns a shape mask into a new "L" mask of the same size. Unlike a
print it may put ink anywhere in the image, including outside the original
outline. Each form is a frozen dataclass of its settings; randomness comes in
through ``apply``, like every other effect::

    mask = Overlay(angle=90).apply(shape_mask("face", 2160), random.Random(7))
    fill(mask, "#DFA4E3").save("face.png")
"""

import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, ClassVar, Protocol

from PIL import Image, ImageChops


class Form(Protocol):
    name: ClassVar[str]
    # Effects are dataclasses; this lets type checkers accept them in
    # dataclasses.asdict() and fields().
    __dataclass_fields__: ClassVar[dict[str, Any]]

    def apply(self, mask: Image.Image, rng: random.Random) -> Image.Image: ...


# How two masks combine. Each works on soft (anti-aliased) masks too: a
# half-inked pixel in one mask and none in the other stays half-inked.
COMBINES: dict[str, Callable[[Image.Image, Image.Image], Image.Image]] = {
    "xor": ImageChops.difference,  # ink where exactly one of them is
    "union": ImageChops.lighter,  # ink where either is
    "intersect": ImageChops.darker,  # ink where both are
    "subtract": ImageChops.subtract,  # ink where the shape is but the copy isn't
}


@dataclass(frozen=True, kw_only=True)
class Overlay:
    """The shape drawn twice, the second time rotated, the two combined.

    The copy turns about the centre of the image. Ink is a boolean of the
    shape and its copy, so with the default ``xor`` the copy cuts holes
    where it overlaps the shape and adds ink where it doesn't.

    ``angle``   how far the copy is turned, in degrees counter-clockwise.
                Multiples of 90 keep the copy inside the square exactly; other
                angles cut off its corners at the image edge.
    ``combine`` how the shape and its copy combine: ``xor``, ``union``,
                ``intersect`` or ``subtract`` (the shape minus the copy).
    """

    name: ClassVar[str] = "overlay"

    angle: float = 90.0
    combine: str = "xor"

    def __post_init__(self) -> None:
        if self.combine not in COMBINES:
            raise ValueError(
                f"combine must be one of {', '.join(COMBINES)}, got {self.combine!r}"
            )

    def apply(self, mask: Image.Image, rng: random.Random) -> Image.Image:
        # Pillow turns square images by multiples of 90 exactly (a transpose);
        # anything else is resampled, which anti-aliases the copy's edges.
        copy = mask.rotate(self.angle, resample=Image.Resampling.BICUBIC)
        return COMBINES[self.combine](mask, copy)


FORMS: dict[str, type[Form]] = {cls.name: cls for cls in (Overlay,)}
