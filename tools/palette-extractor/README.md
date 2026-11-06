# palette-extractor

Reads the colour palette out of an image, or one palette shared by a folder of
images, and writes it as JSON: each colour's hex and RGB, how much of the image
it covers, whether it is one of the image's dominant colours or a small accent
that still matters (eyes, a gem), and its value at a chosen bit depth (16-bit RGB565, 15-bit for SNES
and GBA, 9-bit for the Mega Drive, ...). It is for keeping a character's colours
in one place, checking what a render will lose on a retro target, or handing a
palette to an engine or to a prompt. The file follows a JSON Schema the package
ships, [`palette.schema.json`](src/palette_extractor/schema/palette.schema.json).

## Setup

```powershell
cd tools/palette-extractor
uv sync
```

Python 3.11 and [uv](https://docs.astral.sh/uv/). Pillow and NumPy are the
dependencies.

## Usage

```powershell
uv run extract-palette cutouts/fox-girl
```

writes `palettes/fox-girl.json`: up to 16 colours shared by every image in the
folder, most used first. Some variations:

```powershell
# eight colours a SNES could show, dark to light, with a swatch png beside
uv run extract-palette hero.png -n 8 --depth 15 --order luminance --swatch

# character art: five colours, the accents kept, most important first
uv run extract-palette fox-girl.png -n 5 --accents keep --order importance

# pixel art: every colour exactly as drawn, refusing if there are more than 32
uv run extract-palette tiles/ --method exact -n 32 --dry-run
```

## Examples

[`examples/`](examples/README.md) runs commands like these on the fox-girl
cutouts and shows what each printed and wrote.

## How it chooses the colours

Pixels with less alpha than `--alpha-threshold` (128) are not counted, so a
cutout's background and the faintest of its soft edge add nothing. The rest are
snapped to `--depth`: each channel rounded to the nearest level that depth has,
and those levels spread back over 0-255, so white and black survive every
depth. The distinct colours left are reduced to at most `--colors` (16) by
`--method`:

| method       | how                                                                     |
| ------------ | ----------------------------------------------------------------------- |
| `median-cut` | splits the colours into boxes along their widest channel (the default)  |
| `octree`     | Pillow's fast octree: quicker on big images, a little coarser           |
| `kmeans`     | median cut, then each colour moved to the weighted mean of its pixels   |
| `exact`      | every distinct colour as it is; refuses when there are more than asked  |

A method's colours are averages, so they are snapped to the depth once more;
two that land on the same level become one. Each pixel then counts toward the
colour nearest it, which gives every colour its `pixels` and `share`. Images
that hold fewer colours than asked give fewer, and a note says so. Every
method is deterministic: the same images give the same palette.

A folder gives one palette for all its images together, as the frames of one
sprite need. For a palette per image, run it per image.

| depth | name     | channels | known from                     |
| ----- | -------- | -------- | ------------------------------ |
| `24`  | `rgb888` | 8-8-8    | full colour (the default)      |
| `16`  | `rgb565` | 5-6-5    | 16-bit high colour             |
| `15`  | `rgb555` | 5-5-5    | SNES, GBA                      |
| `12`  | `rgb444` | 4-4-4    | Amiga OCS                      |
| `9`   | `rgb333` | 3-3-3    | Mega Drive                     |
| `8`   | `rgb332` | 3-3-2    | one byte a colour              |
| `6`   | `rgb222` | 2-2-2    | Master System                  |

## Which colours matter

Pixel share alone misreads character art: the eyes or a gem cover a few pixels
and still make the character, while a big shadow tone covers many and says
little. So each colour gets a `role`, and the summary lists the colours by it:

| role        | which colours                                                                       |
| ----------- | ----------------------------------------------------------------------------------- |
| `dominant`  | the largest, taken until they cover half the pixels; at least one, at most three    |
| `secondary` | any other colour covering 5% or more                                                |
| `accent`    | smaller (0.1% or more), but saturated and far from every colour larger than it      |
| `detail`    | the rest: shading steps, outlines, edge blends, specks                              |

"Saturated" is a CIELAB chroma of 30 or more (pure red is about 105, a muted
skin tone about 25); "far" is a CIELAB distance (delta E 1976) of 25 or more
from every larger colour, so a lighter step of the hair is not mistaken for an
accent. Each colour also gets an `importance`, 0 to 1:

```
importance = 0.6 x share / largest share  +  0.4 x min(1, chroma / 60) x min(1, distance / 50)
```

so a colourful colour can outrank a larger dull one (a red mane over a beige
skin), and a bright accent can outrank a larger shading step.

A short palette folds small accents into their neighbours whatever the method:
five colours cover a character best as its big areas. `--accents keep` turns
that around. It reads a wider palette (16 colours, or three times `--colors`),
keeps the `--colors` most important and shares the pixels out among them again,
so the eyes or a gem are among the few (examples 5 and 6). `exact` keeps every
colour either way.

`--order` lists the colours by `count` (most pixels first, the default),
`importance` (most important first), `luminance` (dark to light) or `hue`
(greys dark to light, then round the colour wheel from red). Ties fall back to
the hex code.

## Options

| flag                | default                  |                                                  |
| ------------------- | ------------------------ | ------------------------------------------------ |
| `input`             | —                        | an image, or a folder of images                  |
| `-o, --output`      | `palettes/<name>.json`   | palette file; must end in `.json`                |
| `-n, --colors`      | `16`                     | most colours in the palette, 1 to 256            |
| `-m, --method`      | `median-cut`             | `median-cut`, `octree`, `kmeans`, `exact`        |
| `-d, --depth`       | `24`                     | bits per colour: 24, 16, 15, 12, 9, 8, 6         |
| `--alpha-threshold` | `128`                    | skip pixels with less alpha; 0 counts every one  |
| `--accents`         | `fold`                   | `fold` small bright colours away, or `keep` them |
| `--order`           | `count`                  | `count`, `importance`, `luminance`, `hue`        |
| `--swatch`          | off                      | also write the palette as squares, `<name>.png`  |
| `--sort`            | `natural`                | image order: `natural`, `name`, `mtime`, `none`  |
| `--recursive`       | off                      | include subfolders                               |
| `--dry-run`         | off                      | print the palette, write nothing                 |
| `--force`           | off                      | overwrite an existing palette                    |
| `-q, --quiet`       | off                      | no progress or summary output                    |

`<name>` is the image's stem, or the folder's name.

## Output

```
palettes/
  fox-girl.json
  fox-girl.png          with --swatch: 32 px squares, 16 to a row, in the palette's order
```

```json
{
  "$schema": "https://smidja.studio/schema/palette-extractor/1/palette.schema.json",
  "version": 1,
  "name": "input",
  "source": "J:\\...\\examples\\input",
  "settings": { "colors": 8, "method": "median-cut", "depth": 15, "alpha_threshold": 128,
                "order": "luminance", "accents": "fold", "sort": "natural", "recursive": false },
  "depth": { "bits": 15, "name": "rgb555", "channels": [5, 5, 5] },
  "pixels": 57357,
  "distinct": 3283,
  "count": 8,
  "colors": [
    { "index": 0, "hex": "#080000", "rgb": [8, 0, 0], "levels": [1, 0, 0],
      "packed": 1024, "pixels": 6419, "share": 0.1119,
      "role": "secondary", "importance": 0.4439 }
  ],
  "images": [
    { "file": "frame_000005_t0.208s.png", "width": 128, "height": 128, "pixels": 8117 }
  ],
  "skipped": [],
  "swatch": "fox-girl-15bit.png"
}
```

| key          |                                                                                   |
| ------------ | --------------------------------------------------------------------------------- |
| `pixels`     | pixels counted across every image (at or above the alpha threshold)               |
| `distinct`   | distinct colours among them at the depth, before the palette was chosen           |
| `rgb`        | the colour as an 8-bit image shows it, already snapped to the depth               |
| `levels`     | each channel as a level of the depth: 0-31 for rgb555, 0-63 for rgb565's green    |
| `packed`     | the levels in one integer, red high and blue low (`0bRRRRRGGGGGBBBBB` at 15 bits) |
| `share`      | the colour's pixels over all counted pixels, to four places                       |
| `role`       | `dominant`, `secondary`, `accent` or `detail` (see Which colours matter)          |
| `importance` | 0 to 1, by the formula above                                                      |
| `skipped`    | files in the folder that would not open as images                                 |

The schema is draft 2020-12 and closed (`additionalProperties: false`); a new
key or a changed meaning raises `version` and the `$id`. `schema_text()` and
`schema()` hand it out from Python.

## As a library

```python
from PIL import Image

from palette_extractor import extract_palette, schema, swatch, write_palette

write_palette("cutouts/fox-girl", "palettes/fox-girl.json", colors=8, depth=15)

palette = extract_palette([Image.open("hero.png")], colors=4, method="kmeans", order="hue")
print([c.hex for c in palette.colours if c.role in ("dominant", "accent")])
swatch(palette).save("hero-swatch.png")
```

asset-workbench reads colours through it too (a palette's "from an image", an edit's
snap back to the original's colours), as `extract_palette(..., method="kmeans",
order="importance", accents=...)`, so the page and this command choose the same colours.

`Colour` carries `role` and `importance`; `assign_roles` marks a list of
colours on its own. `extract_palette` takes Pillow images or `(N, 3)` arrays of pixels already
counted; `snap`, `to_levels` and `pack` convert colours at a depth on their
own; `schema()` is the JSON Schema as a dict, for checking a file with
`jsonschema`.

## Tests

```powershell
uv run pytest
```

The images are drawn in the tests, and every palette the tests write is
checked against the schema.
