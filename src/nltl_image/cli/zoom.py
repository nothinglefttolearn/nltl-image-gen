"""Command-line front end for zooms: existing images -> enlarged crops of a
random part of each, at the image's own size. No image logic lives here; see
``nltl_image.zoom``.

Every image is zoomed with the same --count seeds, so outputs with the same
seed are the same relative spot of each image (for images of one shape).
"""

import argparse
from pathlib import Path

from PIL import Image

from nltl_image.cli.common import batch_seeds, output_dir
from nltl_image.recipe import JPEG_SUFFIXES
from nltl_image.zoom import DEFAULT_ZOOM, ZoomInfo, save_zoom, zoom

EXAMPLES = """\
examples:
  nltl-zoom face.png                       # one 2x zoom, same size as face.png
  nltl-zoom face.png --count 10            # 10 zooms, each somewhere else
  nltl-zoom renders/*.png -n 5 --zoom 4    # 5 closer zooms of every render
  nltl-zoom face.png -n 3 --seed 7         # seeds 7, 8, 9: repeatable
  nltl-zoom page.jpg --output crops        # into ./crops instead of here

Images are written to the current directory, or the --output directory, as
<image>-zoom<zoom>-s<seed>.png (.jpg for a JPEG input). Each carries how it
was made (source, zoom, seed and the box it came from) as metadata.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nltl-zoom",
        description="Zoom into images: enlarge a randomly placed part of each "
        "image to the image's full size.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("images", nargs="+", type=Path, metavar="IMAGE")
    parser.add_argument(
        "-n",
        "--count",
        type=int,
        default=1,
        help="zooms to make of each image, each at its own random place (default 1)",
    )
    parser.add_argument(
        "--zoom",
        type=float,
        default=DEFAULT_ZOOM,
        help="how much to enlarge: the crop is 1/ZOOM of the image's width and "
        f"height, at least 1 (default {DEFAULT_ZOOM:g})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="seed for where the first zoom lands; the rest use the following "
        "seeds (default: random)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        metavar="DIR",
        help="directory to write into, created if needed (default: the current "
        "directory)",
    )
    return parser


def output_suffix(source: Path) -> str:
    """JPEG inputs give JPEGs (photos stay small); everything else gives PNG,
    which keeps any transparency."""
    return ".jpg" if source.suffix.lower() in JPEG_SUFFIXES else ".png"


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.zoom < 1:
            raise ValueError(f"--zoom must be at least 1, got {args.zoom:g}")
        missing = [str(p) for p in args.images if not p.is_file()]
        if missing:
            raise ValueError(f"no such image: {', '.join(missing)}")
        seeds = batch_seeds(args.count, args.seed)
        directory = output_dir(args.output)

        for source in dict.fromkeys(args.images):
            with Image.open(source) as image:
                image.load()
                for seed in seeds:
                    zoomed, box = zoom(image, args.zoom, seed)
                    name = f"{source.stem}-zoom{args.zoom:g}-s{seed}"
                    path = directory / (name + output_suffix(source))
                    directory.mkdir(parents=True, exist_ok=True)
                    info = ZoomInfo(source.name, args.zoom, seed, box)
                    save_zoom(zoomed, info, path)
                    print(f"saved {path} (seed {seed})")
    except (ValueError, OSError) as e:
        parser.error(str(e))
