"""Helpers shared by the command-line front ends."""

import random
from pathlib import Path

from nltl_image.recipe import SEED_LIMIT


def output_dir(value: Path | None) -> Path:
    """Where images go: the --output directory, else the current directory.
    Raises ``ValueError`` if --output names something that isn't a directory."""
    if value is None:
        return Path()
    if value.exists() and not value.is_dir():
        raise ValueError(f"--output must be a directory, but {value} is a file")
    return value


def batch_seeds(count: int, first: int | None) -> list[int]:
    """``count`` distinct seeds: consecutive from ``first``, else random.

    Every item in a batch (a combination of settings, an input image) uses
    the same seeds, so outputs with the same seed differ only in that item:
    the same pull at two inks, the same spot zoomed in two images.
    """
    if count < 1:
        raise ValueError("--count must be at least 1")
    if first is None:
        return random.sample(range(SEED_LIMIT), count)
    return [first + i for i in range(count)]
