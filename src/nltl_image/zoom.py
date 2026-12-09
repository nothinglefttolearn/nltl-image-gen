"""Zoom into existing images: enlarge a randomly placed part of an image back
to the image's full size.

A zoom crops a box ``1 / factor`` of the image's width and height, placed at
random but always wholly inside the image, and enlarges it to the original
size, so the output has the same dimensions (and aspect ratio) as the input.
The box can sit at a fractional pixel position; Pillow resamples it exactly.

Where the box lands is the only random choice, fixed by a seed, so the same
image, factor and seed always give the same zoom::

    with Image.open("face.png") as image:
        zoomed, box = zoom(image, 3, seed=7)

Images are first turned upright by their EXIF orientation (phone photos store
rotation that way), and the box is in those upright pixels.
"""

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageOps
from PIL.PngImagePlugin import PngInfo

from nltl_image.recipe import JPEG_SUFFIXES

ZOOM_KEY = "nltl-zoom"  # PNG text chunk name
DEFAULT_ZOOM = 2.0

type Box = tuple[float, float, float, float]  # left, top, right, bottom

# Modes resampled as they are; anything else (palette, 1-bit, CMYK, ...) is
# converted to RGB, or RGBA if it has transparency.
_KEPT_MODES = {"L", "LA", "RGB", "RGBA"}


@dataclass(frozen=True)
class ZoomInfo:
    """How a zoom was made: stored in the image so it can be made again."""

    source: str
    zoom: float
    seed: int
    box: Box


def zoom_box(size: tuple[int, int], factor: float, rng: random.Random) -> Box:
    """A box ``1 / factor`` of ``size`` in each dimension, at a random place
    wholly inside it. ``factor`` 1 is the whole image."""
    if factor < 1:
        raise ValueError(f"zoom must be at least 1, got {factor}")
    width, height = size
    crop_width, crop_height = width / factor, height / factor
    left = rng.uniform(0, width - crop_width)
    top = rng.uniform(0, height - crop_height)
    return (left, top, left + crop_width, top + crop_height)


def zoom(
    image: Image.Image, factor: float = DEFAULT_ZOOM, seed: int = 0
) -> tuple[Image.Image, Box]:
    """A random part of ``image``, ``factor`` times enlarged to the image's
    own size, and the box (in upright source pixels) it came from."""
    image = ImageOps.exif_transpose(image)
    if image.mode not in _KEPT_MODES:
        image = image.convert("RGBA" if image.has_transparency_data else "RGB")
    box = zoom_box(image.size, factor, random.Random(f"{seed}:zoom"))
    return image.resize(image.size, Image.Resampling.LANCZOS, box=box), box


def zooms(
    image: Image.Image, factor: float, seeds: list[int]
) -> list[tuple[Image.Image, Box]]:
    """One ``zoom`` of ``image`` per seed, each at its own random place."""
    return [zoom(image, factor, seed) for seed in seeds]


def save_zoom(image: Image.Image, info: ZoomInfo, path: str | Path) -> None:
    """Save a zoom with ``info`` embedded: a PNG text chunk, or the JPEG
    comment (a JPEG loses any transparency)."""
    path = Path(path)
    text = json.dumps(asdict(info))
    if path.suffix.lower() in JPEG_SUFFIXES:
        image.convert("RGB").save(path, quality=95, comment=text)
    else:
        meta = PngInfo()
        meta.add_text(ZOOM_KEY, text)
        image.save(path, pnginfo=meta)


def read_zoom_info(path: str | Path) -> ZoomInfo:
    """The ``ZoomInfo`` embedded in an image written by ``save_zoom``."""
    with Image.open(path) as image:
        text = image.info.get(ZOOM_KEY) or image.info.get("comment")
    if isinstance(text, bytes):
        text = text.decode()
    if not text:
        raise ValueError(f"{path} has no nltl zoom info")
    data = json.loads(text)
    if not isinstance(data, dict) or "box" not in data:
        raise ValueError(f"{path} has no nltl zoom info")
    return ZoomInfo(**data | {"box": tuple(data["box"])})
