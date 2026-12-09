"""Command-line front end for nltl-image: arguments -> Recipe -> render -> save.

Settings layer as recipe defaults < --preset < explicit options. --form,
--print and --surface choose effects; their options (--angle, --ink, --depth,
...) only adjust an effect that is active. No rendering logic lives here.

A batch: --shape, --color and the effect options take several values, and
--count renders each combination of them that many times, with a different
seed each time.
"""

import argparse
import itertools
from datetime import datetime
from pathlib import Path
from typing import Any

import nltl_values

from nltl_image import palette
from nltl_image.cli.common import batch_seeds, output_dir
from nltl_image.forms import COMBINES, FORMS
from nltl_image.presets import RECIPE_KEYS, builtin_presets, load_preset, preset_recipe
from nltl_image.prints import PRINTS
from nltl_image.recipe import DEFAULT_SIZE, Recipe, save
from nltl_image.render import render
from nltl_image.surfaces import SURFACES

NONE = "none"
FORMATS = ("png", "jpg")

# Effect options: which kind of effect and which effect each one adjusts.
EFFECT_OPTIONS = {
    "angle": ("form", "overlay"),
    "combine": ("form", "overlay"),
    "ink": ("print", "screenprint"),
    "pull": ("print", "screenprint"),
    "weave": ("surface", "canvas"),
    "depth": ("surface", "canvas"),
}

# Options that take several values; a batch renders every combination.
MULTI_OPTIONS = ("shape", "color", *EFFECT_OPTIONS)

EXAMPLES = """\
examples:
  nltl-image                                          # flat face, primary, 2160px
  nltl-image --shape space --color secondary
  nltl-image --shape face3 --background canvas        # palette background
  nltl-image --form overlay                           # face XOR face turned 90 degrees
  nltl-image --form overlay --angle 45 --combine union
  nltl-image --print screenprint --ink 0.6 --seed 7
  nltl-image --surface canvas --background '#FFFFFF'
  nltl-image --preset canvas-print --ink 0.7          # preset, one setting changed
  nltl-image --preset my-look.toml --surface none     # your preset, minus canvas
  nltl-image --print screenprint --count 10           # 10 pulls, 10 seeds
  nltl-image --shape face space --print screenprint --ink 0.4 0.7 --count 5
                                                      # 2 shapes x 2 inks x 5 = 20
  nltl-image --background '#FFFFFF' --format jpg --output renders

Images are written to the current directory, or the --output directory.
Every image carries its recipe (all settings and the seed) as metadata.
"""


def build_parser() -> argparse.ArgumentParser:
    presets = "\n".join(
        f"  {name:<14} {description}" for name, description in builtin_presets().items()
    )
    parser = argparse.ArgumentParser(
        prog="nltl-image",
        description="Render an nltl shape in an nltl colour onto a square image.",
        epilog=f"{EXAMPLES}\nbuilt-in presets:\n{presets}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--preset", metavar="NAME|FILE", help="built-in preset name or .toml path"
    )
    parser.add_argument("--shape", nargs="+", choices=nltl_values.shape_names())
    parser.add_argument("--color", nargs="+", choices=palette.color_names())
    parser.add_argument(
        "--size", type=int, help=f"image edge in pixels (default {DEFAULT_SIZE})"
    )
    parser.add_argument(
        "--padding",
        type=int,
        help="empty margin in pixels on every side (default 0: shape fills the square)",
    )
    parser.add_argument(
        "--background",
        help="colour of the material: a palette colour or e.g. '#FFFFFF' "
        "(default: transparent)",
    )

    forms = parser.add_argument_group("form: the shape itself")
    forms.add_argument("--form", choices=[*sorted(FORMS), NONE])
    forms.add_argument(
        "--angle",
        type=float,
        nargs="+",
        help="overlay: how far the copy is turned, in degrees counter-clockwise "
        "(default 90)",
    )
    forms.add_argument(
        "--combine",
        nargs="+",
        choices=list(COMBINES),
        help="overlay: how the shape and its turned copy combine (default xor: "
        "ink where exactly one of them is)",
    )

    prints = parser.add_argument_group("print: where ink lands")
    prints.add_argument("--print", choices=[*sorted(PRINTS), NONE])
    prints.add_argument(
        "--ink",
        type=float,
        nargs="+",
        help="screenprint: fraction of the shape that gets ink, 0-1 (default 0.7)",
    )
    prints.add_argument(
        "--pull",
        type=float,
        nargs="+",
        help="screenprint: squeegee direction in degrees counter-clockwise from "
        "rightward; ink runs out towards the end (default 270, top to bottom)",
    )

    surfaces = parser.add_argument_group("surface: the material it is printed on")
    surfaces.add_argument("--surface", choices=[*sorted(SURFACES), NONE])
    surfaces.add_argument(
        "--weave",
        type=float,
        nargs="+",
        help="canvas: thread spacing as a fraction of the image edge "
        "(default 0.006, about 170 threads across)",
    )
    surfaces.add_argument(
        "--depth",
        type=float,
        nargs="+",
        help="canvas: how strongly the weave shades colour, 0-1 (default 0.3)",
    )

    parser.add_argument(
        "--count",
        "-n",
        type=int,
        default=1,
        help="images per combination of --shape, --color and effect option "
        "values, each with its own seed (default 1)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="fixes every random choice (default: random); in a batch, the "
        "first of --count consecutive seeds",
    )
    parser.add_argument(
        "--output",
        type=Path,
        metavar="DIR",
        help="directory to write images into, created if needed "
        "(default: the current directory)",
    )
    parser.add_argument(
        "--format",
        choices=FORMATS,
        default="png",
        help="png (default, keeps transparency) or jpg (needs --background)",
    )
    return parser


def layer(preset: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    """Explicit command-line choices layered over a loaded preset."""
    layered = {k: v for k, v in preset.items() if k in RECIPE_KEYS}
    layered |= {k: v for k in RECIPE_KEYS if (v := getattr(args, k)) is not None}

    for kind in ("form", "print", "surface"):
        table = {name: dict(s) for name, s in preset.get(kind, {}).items()}
        match getattr(args, kind):
            case None:
                pass
            case "none":
                table = {}
            case chosen if chosen not in table:
                table = {chosen: {}}
        layered[kind] = table

    for option, (kind, effect) in EFFECT_OPTIONS.items():
        if (value := getattr(args, option)) is None:
            continue
        if effect not in layered[kind]:
            raise ValueError(f"--{option} needs --{kind} {effect}")
        layered[kind][effect][option] = value
    return layered


def combinations(args: argparse.Namespace) -> list[argparse.Namespace]:
    """One copy of ``args`` per combination of the values given to the
    multi-valued options, each holding a single value per option."""
    given = {
        option: list(dict.fromkeys(values))  # drop repeats, keep order
        for option in MULTI_OPTIONS
        if (values := getattr(args, option)) is not None
    }
    return [
        argparse.Namespace(**vars(args) | dict(zip(given, values, strict=True)))
        for values in itertools.product(*given.values())
    ]


def varied(args: argparse.Namespace) -> list[str]:
    """The effect options given more than one value: these go in file names
    so images that differ only in them don't overwrite each other."""
    return [
        option for option in EFFECT_OPTIONS if len(set(getattr(args, option) or ())) > 1
    ]


def _label(value: float | str) -> str:
    return f"{value:g}" if isinstance(value, float) else value


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        preset = load_preset(args.preset) if args.preset else {}
        seeds = batch_seeds(args.count, args.seed)
        # Build every recipe before rendering any, so a bad value fails the
        # whole batch up front rather than partway through.
        batch: list[tuple[argparse.Namespace, Recipe]] = [
            (combo, preset_recipe(layer(preset, combo), seed=seed))
            for combo in combinations(args)
            for seed in seeds
        ]
        if args.format == "jpg" and any(not r.background for _, r in batch):
            raise ValueError("--format jpg has no transparency; pass --background")
        directory = output_dir(args.output)
        stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
        named = varied(args)
        for combo, recipe in batch:
            path = directory / "-".join(
                [
                    "nltl",
                    recipe.shape,
                    recipe.color,
                    *([Path(args.preset).stem] if args.preset else []),
                    *(f"{option}{_label(getattr(combo, option))}" for option in named),
                    stamp,
                    f"s{recipe.seed}.{args.format}",
                ]
            )
            image = render(recipe)
            directory.mkdir(parents=True, exist_ok=True)
            save(image, recipe, path)
            print(f"saved {path} (seed {recipe.seed})")
    except ValueError as e:
        parser.error(str(e))
