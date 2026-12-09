"""Turn shapes into images.

Rendering happens in two steps, and each one is a building block in its own right:

1. ``shape_mask`` rasterises a shape into a greyscale ("L") mask: 255 inside
   the shape, 0 outside. It says *where* the shape is.
2. ``fill`` paints a colour through a mask onto a background. It says *what*
   the shape looks like.

``render`` runs a whole ``Recipe``: forms reshape the mask (they may add ink
anywhere), prints transform it (they decide where ink lands within it),
surfaces transform the filled image (they change colour only), and none of
them needs to know about shape geometry.
"""

from PIL import Image, ImageColor, ImageDraw

from nltl_image import palette
from nltl_image.geometry import shape_points
from nltl_image.recipe import Recipe

TRANSPARENT = (0, 0, 0, 0)


def shape_mask(shape_name: str, size: int, padding: int = 0) -> Image.Image:
    """A ``size`` x ``size`` "L" mask of the named shape."""
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(shape_points(shape_name, size, padding), fill=255)
    return mask


def fill(mask: Image.Image, color: str, background: str | None = None) -> Image.Image:
    """Paint ``color`` through ``mask`` onto a background, returning an RGBA image.

    Colours are anything Pillow's ``ImageColor`` understands, e.g. ``"#DFA4E3"``.
    The background is transparent when ``background`` is None.
    """
    bg = ImageColor.getrgb(background) if background else TRANSPARENT
    image = Image.new("RGBA", mask.size, bg)
    image.paste(ImageColor.getrgb(color), mask=mask)
    return image


def render(recipe: Recipe) -> Image.Image:
    """A ``size`` x ``size`` RGBA image of the recipe's shape in its nltl colour.

    Forms reshape the mask, prints decide where ink lands within it (both
    mask -> mask), then the mask is filled,
    then surfaces change how everything looks (image -> image). Each effect
    gets its own random stream from the recipe's seed.

    The colour is a palette name; the background is a palette name or any
    colour Pillow understands. Raises ``ValueError`` for out-of-range padding
    or an unparseable background, and ``KeyError`` for an unknown shape or
    colour.
    """
    mask = shape_mask(recipe.shape, recipe.size, recipe.padding)
    for i, form in enumerate(recipe.forms):
        mask = form.apply(mask, recipe.rng("form", i, form))
    for i, effect in enumerate(recipe.prints):
        mask = effect.apply(mask, recipe.rng("print", i, effect))
    background = palette.resolve(recipe.background) if recipe.background else None
    image = fill(mask, palette.color(recipe.color), background)
    for i, effect in enumerate(recipe.surfaces):
        image = effect.apply(image, recipe.rng("surface", i, effect))
    return image
