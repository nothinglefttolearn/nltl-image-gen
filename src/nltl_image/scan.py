"""Lift the writing off a photo of a notebook page.

A scan turns a photo of a page into a transparent image of just the marks on
it, filled with one colour. It runs in four steps, each a building block:

1. ``darkness`` measures how much darker than the paper each pixel is, 0 on
   bare paper. The paper's brightness is estimated locally, so uneven light,
   shadows and vignetting across the photo cancel out.
2. ``find_threshold`` picks the faintest darkness that is clearly not paper:
   just above the paper's own noise, so faint pencil is kept.
3. ``ink_alpha`` turns darkness into opacity: none below the threshold,
   rising over a soft edge to full on the typical stroke.
4. ``fill`` (from ``render``) paints the colour through that opacity.

``ink`` runs the first three and ``lift`` all four. Sizes are fractions of the photo's long edge, so a
scan looks the same at any resolution::

    with Image.open("page.jpg") as photo:
        image, threshold = lift(photo, "#000000")
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageFilter, ImageMath, ImageOps
from PIL.PngImagePlugin import PngInfo

from nltl_image.render import fill

SCAN_KEY = "nltl-scan"  # PNG text chunk name
DEFAULT_SOFTNESS = 0.25

# The paper is estimated at this long edge: small enough to be fast, large
# enough to follow shadows across the page.
_PAPER_EDGE = 400
# Writing narrower than this (fraction of the long edge) is removed when
# estimating the paper; a thick marker heading is about 1.5%.
_PAPER_STROKE = 0.02
# Smoothing before measuring darkness, against sensor and JPEG noise. Small
# enough that a pencil line in a phone photo (~4 px at 4000) survives.
_DENOISE = 0.0004
# How far above the paper's typical noise the threshold sits, in robust
# standard deviations, and its least distance from the paper (0-255).
_NOISE_SIGMAS = 6.0
_MIN_GAP = 6


@dataclass(frozen=True)
class ScanInfo:
    """How a scan was made: stored in the PNG so it can be made again."""

    source: str
    color: str
    threshold: float
    softness: float
    trim: bool
    square: bool


def upright(photo: Image.Image) -> Image.Image:
    """``photo`` rotated the way the camera held it (phones store rotation as
    EXIF orientation rather than turning the pixels)."""
    return ImageOps.exif_transpose(photo)


def darkness(photo: Image.Image) -> Image.Image:
    """An "L" image of how much darker than the paper each pixel is: 0 on
    paper, 255 for black on white paper.

    The paper's brightness is estimated around every pixel by shrinking the
    photo, taking the brightest value nearby (which skips over writing) and
    blurring. Dividing by it evens out light and shadow across the page.
    """
    grey = photo.convert("L")
    edge = max(grey.size)
    if radius := _DENOISE * edge:
        grey = grey.filter(ImageFilter.GaussianBlur(radius))

    scale = min(1.0, _PAPER_EDGE / edge)
    small = grey.resize(
        (max(1, round(grey.width * scale)), max(1, round(grey.height * scale))),
        Image.Resampling.BOX,
    )
    reach = max(3, round(_PAPER_STROKE * max(small.size)) | 1)  # odd
    paper = (
        small.filter(ImageFilter.MaxFilter(reach))
        .filter(ImageFilter.GaussianBlur(reach))
        .resize(grey.size, Image.Resampling.BILINEAR)
    )
    out = ImageMath.lambda_eval(
        lambda a: 255 - a["min"](a["g"] * 255 / a["max"](a["p"], 1), 255),
        g=grey.convert("F"),
        p=paper.convert("F"),
    )
    assert isinstance(out, Image.Image)
    # A 3 px median drops lone noisy pixels (worst in shadow, where the
    # division amplifies noise) without thinning strokes.
    return out.convert("L").filter(ImageFilter.MedianFilter(3))


def _percentile(histogram: list[int], fraction: float) -> int:
    """The smallest value at or below which ``fraction`` of pixels fall."""
    target = fraction * sum(histogram)
    seen = 0
    for value, count in enumerate(histogram):
        seen += count
        if seen >= target:
            return value
    return len(histogram) - 1


def find_threshold(dark: Image.Image) -> int:
    """The faintest darkness (0-255) that is clearly writing, not paper.

    Paper is assumed to be most of the page. Its typical darkness and noise
    are measured robustly (median and median absolute deviation, so up to
    half the page can be writing), and the threshold sits well above that
    noise, so all but the very faintest marks are kept.
    """
    histogram = dark.histogram()
    median = _percentile(histogram, 0.5)
    deviations = [0] * 256
    for value, count in enumerate(histogram):
        deviations[abs(value - median)] += count
    sigma = 1.4826 * _percentile(deviations, 0.5)
    return min(254, median + max(_MIN_GAP, round(_NOISE_SIGMAS * sigma)))


def ink_alpha(dark: Image.Image, threshold: int, softness: float) -> Image.Image:
    """Opacity from darkness: 0 at or below ``threshold``, rising to 255.

    ``softness`` (0-1) is how gradual the rise is: 0 cuts hard at the
    threshold; 1 rises over the whole way to the typical stroke, so fainter
    parts of a stroke stay partly see-through. Edges are anti-aliased either
    way by the photo's own softness, except at 0.
    """
    if not 0 <= softness <= 1:
        raise ValueError(f"softness must be in [0, 1], got {softness}")
    if not 0 <= threshold < 255:
        raise ValueError(f"threshold must be in [0, 255), got {threshold}")
    above = dark.histogram()[threshold + 1 :]
    stroke = threshold + 1 + _percentile(above, 0.5) if sum(above) else 255
    ramp = max(1.0, softness * (stroke - threshold))
    lut = [
        0 if v <= threshold else min(255, round(255 * (v - threshold) / ramp))
        for v in range(256)
    ]
    return dark.point(lut)


def ink(
    photo: Image.Image,
    threshold: float | None = None,
    softness: float = DEFAULT_SOFTNESS,
) -> tuple[Image.Image, float]:
    """The opacity ("L") of the writing in ``photo``, and the threshold used.

    ``threshold`` is the darkness, 0-1 relative to the paper, below which
    marks are dropped; None finds it (see ``find_threshold``). The threshold
    is returned so an automatic one can be reported and reused.
    """
    if threshold is not None and not 0 <= threshold < 1:
        raise ValueError(f"threshold must be in [0, 1), got {threshold}")
    dark = darkness(upright(photo))
    if threshold is None:
        level = find_threshold(dark)
        threshold = round(level / 255, 3)
    else:
        level = round(threshold * 255)
    return ink_alpha(dark, level, softness), threshold


def lift(
    photo: Image.Image,
    color: str,
    threshold: float | None = None,
    softness: float = DEFAULT_SOFTNESS,
) -> tuple[Image.Image, float]:
    """The writing in ``photo``, filled with ``color`` on transparency (RGBA),
    and the threshold used. ``color`` is any colour Pillow understands
    (resolve palette names first); see ``ink`` for the rest."""
    alpha, used = ink(photo, threshold, softness)
    return fill(alpha, color), used


def trim(image: Image.Image, margin: float = 0.02) -> Image.Image:
    """``image`` cropped to its writing plus ``margin`` (a fraction of the
    writing's long edge) on every side. Empty images are unchanged.

    The bounds are found at about 1/200 of the long edge, where a lone
    speck of noise averages away but any real stroke still shows.
    """
    factor = max(1, max(image.size) // 200)
    coarse = image.getchannel("A").reduce(factor).point(lambda v: 255 * (v >= 24))
    box = coarse.getbbox()
    if box is None:
        return image
    left, top, right, bottom = (v * factor for v in box)
    pad = round(margin * max(right - left, bottom - top))
    return image.crop(
        (
            max(0, left - pad),
            max(0, top - pad),
            min(image.width, right + pad),
            min(image.height, bottom + pad),
        )
    )


def square(image: Image.Image) -> Image.Image:
    """``image`` centred on a transparent square as wide as its long edge,
    so a square crop (e.g. in a video) cannot cut anything off."""
    edge = max(image.size)
    out = Image.new("RGBA", (edge, edge), (0, 0, 0, 0))
    out.paste(image, ((edge - image.width) // 2, (edge - image.height) // 2))
    return out


def save_scan(image: Image.Image, info: ScanInfo, path: str | Path) -> None:
    """Save a scan as PNG (it needs transparency) with ``info`` embedded."""
    path = Path(path)
    if path.suffix.lower() != ".png":
        raise ValueError(f"a scan is saved as .png (it is transparent), not {path}")
    meta = PngInfo()
    meta.add_text(SCAN_KEY, json.dumps(asdict(info)))
    image.save(path, pnginfo=meta)


def read_scan_info(path: str | Path) -> ScanInfo:
    """The ``ScanInfo`` embedded in a PNG written by ``save_scan``."""
    with Image.open(path) as image:
        text = image.info.get(SCAN_KEY)
    if not text:
        raise ValueError(f"{path} has no nltl scan info")
    return ScanInfo(**json.loads(text))
