"""Command-line front end for scans: photos of notebook pages -> transparent
PNGs of just the writing, filled with a colour. No image logic lives here;
see ``nltl_image.scan``.

Every photo is scanned once and filled with each --color, so a batch of
photos x colours costs one threshold per photo.
"""

import argparse
from pathlib import Path

from PIL import Image, ImageColor

from nltl_image import palette
from nltl_image.cli import OUTPUT_DIR, OUTPUT_DIR_ENV, output_dir
from nltl_image.render import fill
from nltl_image.scan import DEFAULT_SOFTNESS, ScanInfo, ink, save_scan, square, trim

EXAMPLES = f"""\
examples:
  nltl-scan page.jpg                          # writing in primary, rest transparent
  nltl-scan pages/*.jpg --color secondary     # a whole notebook
  nltl-scan page.jpg --color '#FFFFFF' primary  # one PNG per colour
  nltl-scan page.jpg --trim --square          # cropped to the writing, then squared
  nltl-scan page.jpg --threshold 0.2          # drop fainter marks than the auto pick
  nltl-scan page.jpg --softness 0             # hard edges, every mark fully solid

The threshold is found per photo and printed; pass it back with --threshold
to make a page the same again. Colours: {", ".join(palette.color_names())}, or
any colour such as '#FFFFFF'.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nltl-scan",
        description="Lift the writing off photos of notebook pages: the paper "
        "becomes transparent and the writing is filled with one colour.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("photos", nargs="+", type=Path, metavar="PHOTO")
    parser.add_argument(
        "--color",
        nargs="+",
        default=["primary"],
        help="fill colour(s): a palette colour or e.g. '#000000' (default primary)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        help="how much darker than the paper a mark must be to keep it, 0-1 "
        "(default: found per photo, just above the paper's grain)",
    )
    parser.add_argument(
        "--softness",
        type=float,
        default=DEFAULT_SOFTNESS,
        help="0 cuts hard at the threshold; towards 1 faint marks and stroke "
        f"edges fade out gradually (default {DEFAULT_SOFTNESS})",
    )
    parser.add_argument(
        "--trim", action="store_true", help="crop to the writing plus a small margin"
    )
    parser.add_argument(
        "--square",
        action="store_true",
        help="pad to a square with transparency, so a square crop loses nothing",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help=f"output .png for a single photo and colour (default: "
        f"<photo>-<color>.png in ${OUTPUT_DIR_ENV}, or {OUTPUT_DIR}/ if unset)",
    )
    return parser


def check_color(value: str) -> str:
    """The colour's value for Pillow; raises ``ValueError`` if it isn't one."""
    resolved = palette.resolve(value)
    ImageColor.getrgb(resolved)  # ValueError: unknown color specifier
    return resolved


def color_slug(value: str) -> str:
    """A colour as it appears in a file name: palette names as they are,
    '#FFFFFF' as 'FFFFFF'."""
    return value.removeprefix("#")


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        colors = {name: check_color(name) for name in dict.fromkeys(args.color)}
        missing = [str(p) for p in args.photos if not p.is_file()]
        if missing:
            raise ValueError(f"no such photo: {', '.join(missing)}")
        if args.output and len(args.photos) * len(colors) > 1:
            raise ValueError(
                "--output names one file but this makes "
                f"{len(args.photos) * len(colors)} images; leave it out to write "
                f"them to ${OUTPUT_DIR_ENV} or {OUTPUT_DIR}/"
            )
        if args.output and args.output.suffix.lower() != ".png":
            raise ValueError("--output must be a .png: scans are transparent")
        if not 0 <= args.softness <= 1:
            raise ValueError(f"softness must be in [0, 1], got {args.softness}")
        if args.threshold is not None and not 0 <= args.threshold < 1:
            raise ValueError(f"threshold must be in [0, 1), got {args.threshold}")

        for photo_path in args.photos:
            with Image.open(photo_path) as photo:
                alpha, threshold = ink(photo, args.threshold, args.softness)
            for name, value in colors.items():
                image = fill(alpha, value)
                if args.trim:
                    image = trim(image)
                if args.square:
                    image = square(image)
                path: Path = (
                    args.output
                    or output_dir() / f"{photo_path.stem}-{color_slug(name)}.png"
                )
                path.parent.mkdir(parents=True, exist_ok=True)
                info = ScanInfo(
                    source=photo_path.name,
                    color=name,
                    threshold=threshold,
                    softness=args.softness,
                    trim=args.trim,
                    square=args.square,
                )
                save_scan(image, info, path)
                print(f"saved {path} (threshold {threshold:g})")
    except (ValueError, OSError) as e:
        parser.error(str(e))
