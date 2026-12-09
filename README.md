# nltl-image-gen

Generate square images of the nltl shapes (`face` and `space`, and their
variants `face2`/`space2`, `face3`/`space3`) in the nltl colours (the art
palette: `primary`, `secondary`, `bg-dark`, `bg-light`, `canvas`). Optional
effects make them look physically printed. Shapes and colours come from
[nltl-values](https://github.com/nothinglefttolearn/nltl-values), pinned in
`pyproject.toml`; colours are named without nltl-values' `art.` group
([why](docs/adr/0001-short-colour-names-in-recipes.md)).

```bash
mise install    # python + uv, pinned in mise.toml
uv sync         # pillow + nltl-values, pinned in uv.lock

uv run nltl-image                                   # flat face, primary, 2160px
uv run nltl-image --shape space --color secondary
uv run nltl-image --shape face3 --background canvas # palette colour as background
uv run nltl-image --padding 200                     # 200px margin on all sides
uv run nltl-image --background '#FFFFFF' --size 1080
```

Images are transparent PNGs written to the current directory as
`nltl-<shape>-<color>[-<preset>]-<timestamp>-s<seed>.png`. Pass
`--output DIR` to write them into another directory, which is created if
needed. `--format jpg` writes JPEGs instead, and needs `--background`. The default size, 2160px,
is the height of a 4K video frame and halves exactly to 1080p.
`python -m nltl_image` works too, and inside the mise-activated venv plain
`nltl-image` does.

## Batches

`--shape`, `--color` and the effect options (`--angle`, `--combine`,
`--ink`, `--pull`, `--weave`, `--depth`) take several values, and `--count`
(`-n`) renders each combination of them that many times, each time with a
different seed, so the print's pattern varies:

```bash
uv run nltl-image --print screenprint --ink 0.6 -n 10       # 10 different pulls
uv run nltl-image --shape face space3 --print screenprint --ink 0.4 0.7 0.9 -n 5
                                                            # 2 × 3 × 5 = 30 images
```

Every combination uses the same `--count` seeds, so images with the same
seed differ only in the settings you varied: the same pull at different
inks. With `--seed N` the seeds are N, N+1, …; without it they're random.
An effect option given several values goes in the file name too
(`nltl-face-primary-ink0.4-…-s123.png`).

## Effects

There are three kinds of effect, and you can use any of them, all or none:

- A **form** changes *the shape itself* before anything is printed. Unlike
  a print it can add ink outside the original outline. Choose one with
  `--form`.
- A **print** decides *where ink lands* inside the shape. It can leave gaps
  but never inks outside the outline. Choose one with `--print`.
- A **surface** makes the whole image look like it is on a material, ink
  and background alike. It changes colour only, never where ink is or how
  transparent anything is, so a transparent PNG keeps a clean edge. Choose
  one with `--surface`.

Effect settings are fractions of the image edge, so a render looks the same
at any size, just with more or fewer pixels.

| `flat` | `poster` | `worn` | `canvas-print` |
|---|---|---|---|
| ![flat](docs/images/flat.png) | ![poster](docs/images/poster.png) | ![worn](docs/images/worn.png) | ![canvas-print](docs/images/canvas-print.jpg) |

These are four of the built-in [presets](#presets) at 1080px on a white
background, seed 7. Regenerate them with `mise run examples`.

### Overlay (form)

The shape drawn twice, the second time turned about the centre of the
image, with ink wherever a boolean of the two says. By default that's
*xor*: the copy cuts holes where it overlaps the shape and adds ink where
it doesn't. It works on any `--shape`, and prints and surfaces then apply
to the combined shape as usual.

```bash
uv run nltl-image --form overlay                            # face xor face turned 90°
uv run nltl-image --shape face3 --form overlay --angle 180
uv run nltl-image --form overlay --angle 45 --combine union
uv run nltl-image --preset overlay --print screenprint --surface canvas
```

| Option | Default | Meaning |
|---|---|---|
| `--angle` | `90` | How far the copy is turned, in degrees counter-clockwise. Multiples of 90 stay inside the square exactly with hard edges; other angles cut the copy's corners off at the image edge. |
| `--combine` | `xor` | `xor`: ink where exactly one of them is. `union`: where either is. `intersect`: where both are. `subtract`: the shape minus the copy. |

![overlay](docs/images/overlay.png)

### Screenprint (print)

An ink-starved screen print. Ink is pushed through a mesh by a squeegee and
runs out along the pull, leaving liquid-shaped gaps: rounded edges,
droplets, pinholes.

```bash
uv run nltl-image --print screenprint                       # ink 0.7, pulled top to bottom
uv run nltl-image --print screenprint --ink 0.9             # a good, nearly full pull
uv run nltl-image --print screenprint --ink 0.4 --pull 0    # sparse, pulled left to right
```

| Option | Default | Meaning |
|---|---|---|
| `--ink` | `0.7` | Roughly the fraction of the shape that gets ink, 0–1. |
| `--pull` | `270` | Squeegee direction in degrees counter-clockwise from rightward (270 = top to bottom). Patches streak along it and ink runs out towards its end. |

### Canvas (surface)

Artist's cotton canvas: a plain over-under weave of slightly irregular
threads, with faint uneven patches. Colour is lightened on the raised
threads and darkened between them. On a transparent background the weave
shows only on the ink; add `--background` to see the whole canvas.

```bash
uv run nltl-image --surface canvas --background '#FFFFFF'
uv run nltl-image --surface canvas --depth 0.6              # stronger weave
uv run nltl-image --surface canvas --weave 0.01             # coarser, ~100 threads across
uv run nltl-image --print screenprint --surface canvas --background '#FFFFFF'
```

| Option | Default | Meaning |
|---|---|---|
| `--weave` | `0.006` | Thread spacing as a fraction of the image edge (about 170 threads across). |
| `--depth` | `0.3` | How strongly the weave shades colour, 0–1. |

The defaults are tuned for video: threads are about 13px at 2160 and 6px at
1080, coarse enough to survive compression without shimmering. Much finer
weaves turn to mush or moiré once the image is encoded or zoomed.

Options only adjust an effect that is active: `--ink` without
`--print screenprint` (or a preset that has it) is an error, and so is
`--angle` without `--form overlay`.

## Presets

A preset is a named, reusable starting point: effects and their settings,
and optionally shape, colour, size, padding or background, but never a seed.
Explicit options override it.

```bash
uv run nltl-image --preset worn
uv run nltl-image --preset canvas-print --ink 0.7       # change one setting
uv run nltl-image --preset canvas-print --surface none  # drop the canvas
uv run nltl-image --preset my-look.toml                 # your own file
```

| Preset | Look |
|---|---|
| `flat` | Perfect flat colour: no print, no surface. Same as no preset. |
| `poster` | A good screenprint pull: nearly full, slight wear towards the end. |
| `worn` | The end of the run: the screen is drying out and gaps take over. Extends `poster`. |
| `canvas-print` | A `poster` pull on canvas. Extends `poster`. |
| `overlay` | The shape xor itself turned a quarter (the Overlay form), flat. |

A preset file is TOML. `extends` takes a built-in name or a path relative
to the file, and settings in the extending file win:

```toml
description = "Canvas print, heavier weave, faded"
extends = "canvas-print"

[print.screenprint]
ink = 0.6

[surface.canvas]
depth = 0.45
```

Library-only settings work here too: screenprint's `starve`, `scale` and
`tension`, and canvas's `irregularity` and `mottle` (see the docstrings in
`prints.py` and `surfaces.py`). `nltl-image --help` lists the built-ins.

## Scanning notebook pages

`nltl-scan` lifts the writing off photos of notebook pages: the paper
becomes transparent and everything written on it is filled with one colour,
ready to composite.

```bash
uv run nltl-scan page.jpg                             # writing in primary
uv run nltl-scan pages/*.jpg --color secondary        # a whole notebook
uv run nltl-scan page.jpg --color '#FFFFFF' primary   # one PNG per colour
uv run nltl-scan page.jpg --trim --square             # cropped to the writing, squared
```

The paper's brightness is measured across the photo, so uneven light and
soft shadows don't matter. The **threshold**, how much darker than the
paper a mark must be to keep, is then chosen per photo just above the
paper's own grain, so faint pencil survives. It's printed with each image
(`saved page-scanned-primary.png (threshold 0.125)`).

| Option | Default | Meaning |
|---|---|---|
| `--color` | `primary` | Fill colour(s): a palette name or e.g. `'#000000'`. Several make one PNG each. |
| `--threshold` | found per photo | Darkness relative to the paper, 0–1, below which marks are dropped. Raise it if paper grain or ruled lines come through. |
| `--softness` | `0.25` | 0 cuts hard: every kept mark is fully solid. Towards 1, faint marks and stroke edges fade out gradually. |
| `--trim` | off | Crop to the writing plus a small margin. |
| `--square` | off | Pad to a square with transparency, so a square video crop loses nothing. |

Output is a PNG the size of the photo (after any trim or square), named
`<photo>-scanned-<colour>.png` in the current directory, or in `--output DIR`. Each
PNG carries how it was made (source, colour, threshold, softness) in its
metadata: `read_scan_info("page-scanned-primary.png")`.

For best results, fill the frame with the page: a dark desk around it shows
up as a dark band along the page's edge. Ruled lines are kept if they're
darker than the threshold; raise `--threshold` until they go.

## Zooming into images

`nltl-zoom` makes close-ups of images you already have (renders, scans,
photos, anything): it crops a randomly placed part of each image and
enlarges it back to the image's own size, so every output has the same
dimensions as its input.

```bash
uv run nltl-zoom face.png                        # one 2x zoom
uv run nltl-zoom face.png --count 10             # 10 zooms, each somewhere else
uv run nltl-zoom renders/*.png -n 5 --zoom 4     # 5 closer zooms of every image
uv run nltl-zoom face.png -n 3 --seed 7          # seeds 7, 8, 9: repeatable
```

| Option | Default | Meaning |
|---|---|---|
| `--count` (`-n`) | `1` | Zooms to make of each image, each at its own random place. |
| `--zoom` | `2` | How much to enlarge: the crop is 1/zoom of the image's width and height. At least 1. |
| `--seed` | random | Seed for the first zoom; the rest use the following seeds. |

The crop always lies wholly inside the image. Each zoom has its own seed,
and every image uses the same seeds, so with images of one size the same
seed zooms into the same spot of each. Output is named
`<image>-zoom<zoom>-s<seed>.png` (`.jpg` for a JPEG input) in the current
directory, or in `--output DIR`. PNGs keep their transparency. Each image
carries how it was made (source, zoom, seed and the exact crop box) in its
metadata: `read_zoom_info("face-zoom2-s7.png")`.

Zooming enlarges pixels, so a 4x zoom of a 2160px render has the detail of
a 540px one. Render bigger (`--size`) if close-ups need to stay sharp.

## Seeds and recipes

Every render has a seed that fixes all its random choices. Without `--seed`
one is picked at random and shown in the filename and the output
(`saved … (seed 48213)`).

Every image also carries its **recipe**: shape, colour, size, padding,
background, each effect (forms, prints, surfaces) with all its settings, and the seed. It's stored as
JSON in the PNG metadata (or the JPEG comment), so an image you like can be
reproduced exactly, even after you've forgotten how you made it:

```bash
uv run python -c "from nltl_image import read_recipe; print(read_recipe('nltl-face-primary-….png'))"
```

## Library

The same building blocks are importable:

```python
import random
from nltl_image import Canvas, Recipe, Screenprint, fill, render, save, shape_mask

recipe = Recipe("face", "primary", 2160, prints=[Screenprint(ink=0.6)], seed=7)
save(render(recipe), recipe, "face.png")  # recipe embedded

# Or compose by hand:
mask = Screenprint().apply(shape_mask("space", 2160), random.Random(1))
Canvas().apply(fill(mask, "#000000", background="#FFFFFF"), random.Random(2))
```

`Recipe` accepts any number of forms, prints and surfaces, applied in that
order; the CLI chooses at most one of each. `Overlay(angle=45).apply(mask, rng)`
works on any mask by hand, like the others.

## Development

```bash
mise run test        # pytest (extra args pass through: mise run test -k padding)
mise run lint        # ruff check
mise run format      # ruff format
mise run check       # format check + lint + test, changes nothing
mise run examples    # re-render docs/images/
```
