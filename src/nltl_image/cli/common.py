"""Helpers shared by the command-line front ends."""

from pathlib import Path


def output_dir(value: Path | None) -> Path:
    """Where images go: the --output directory, else the current directory.
    Raises ``ValueError`` if --output names something that isn't a directory."""
    if value is None:
        return Path()
    if value.exists() and not value.is_dir():
        raise ValueError(f"--output must be a directory, but {value} is a file")
    return value
