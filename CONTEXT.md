# nltl image generation

Renders the nltl shapes, in the nltl colours, as images that look physically
made: printed, inked, on a material. Also scans photos of notebook pages into
images of just their writing. Output is still images, mostly composited
into video elsewhere; this project never makes video itself.

## Language

### Shapes

**Shape**:
One of the named nltl shapes, drawn filling the square image (less any padding). Shapes come in pairs: a **face** and its **space**, where the space is the square minus the face, so the two fit together exactly. There are numbered variants of each pair (face2/space2, face3/space3), and every face's corner meets at the same point. Shapes are defined in nltl-values, never here.
_Avoid_: logo, mark, glyph

**Colour**:
One of the nltl art palette, by its short name (primary, secondary, ...). The website's interface colours are not colours here. Colours are defined in nltl-values, never here.
_Avoid_: art colour, brand colour, web colour

### Effects

**Form**:
An effect that changes the shape itself before anything is printed: it decides the outline that prints then work within. Unlike a print it can add ink outside the original shape. Overlay is a form.
_Avoid_: style, transform, distortion

**Overlay**:
A form where the shape is drawn twice, the second copy turned about the centre, and ink goes where a boolean of the two says: by default where exactly one of them is (xor), or where either is (union), both are (intersect), or only the shape is (subtract).
_Avoid_: twist, mirror

**Print**:
An effect that decides where ink lands within a shape. It can take ink away but never adds it beyond the shape's outline. Screenprint is a print.
_Avoid_: texture, coverage effect

**Surface**:
An effect that makes the whole image look like it is on a material, both the ink and the background. It changes colour only, never where ink is or how transparent anything is. Canvas is a surface.
_Avoid_: texture, substrate, finish

**Screenprint**:
A print where ink is pushed through a mesh by a squeegee. The ink runs out along the pull, leaving liquid-shaped gaps.

**Canvas**:
A surface that looks like artist's cotton canvas: a regular plain weave of slightly irregular threads. It shades colour lighter on the raised threads and darker between them.

**Flat**:
A render with no form, no print and no surface: every ink pixel is exactly the shape's colour. It is what you get when no effects are chosen.
_Avoid_: cel-shaded, plain

**Weave**:
The spacing of a canvas's threads, as a fraction of the image edge.

### Repeatability

**Seed**:
The single number that fixes every random choice in a render. Every render has one, chosen at random when not given.

**Recipe**:
Everything needed to render an image again exactly: shape, colour, size, padding, background, each effect (forms, prints, surfaces) with its settings, and the seed. Every image carries its own recipe.
_Avoid_: config, settings, metadata

**Preset**:
A named, partial recipe meant for reuse: typically effects and their settings, never a seed. A preset can extend another preset, and explicit choices override it. A recipe is a record of one image; a preset is a starting point for many.
_Avoid_: style, template, profile

### Material

**Background**:
The colour of the material the shape is printed on: a colour from the palette by name, or any other colour. With no background the image is transparent outside the ink, and a surface then shows only on the ink.
_Avoid_: paper colour, base

**Ink**:
The shape's colour as it ends up on the image, after any print has decided where it goes.

### Scans

**Scan**:
A transparent image of the writing on a photographed page, filled with one colour. Everything that isn't writing (the paper, its shadows) is transparent. Unlike a render, it has no shape, effects or seed.
_Avoid_: cut-out, extraction, trace

**Paper**:
In a scan, the page the writing is on, estimated around every point of the photo so uneven light cancels out. Not the background, which is a colour chosen for a render.

**Threshold**:
How much darker than the paper a mark must be to be kept, from 0 to 1. Found for each photo unless given.

**Softness**:
How gradually a scan goes from transparent at the threshold to solid: 0 makes every kept mark fully solid.

### Zooms

**Zoom**:
A close-up of an existing image: a randomly placed part of it, enlarged back to the image's own size. Its only random choice, where the part is, comes from a seed. Unlike a render it has no shape or effects; it records its source, zoom and the box it came from instead.
_Avoid_: crop (a zoom is always enlarged to full size), detail, close-up
