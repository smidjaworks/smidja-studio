# contact-sheet

Lays a folder of images out on one page, each with what made it written
underneath: its prompt and seed when a manifest beside the images says them,
else its file name. It is for looking at a batch of renders all at once,
sharing one, or keeping a record of which seed gave which picture. It is not a
sprite sheet (that is `pack-sprites`): the images are scaled to fit, and
nothing tells an engine where they landed.

## Setup

```powershell
cd contact-sheet
uv sync
```

Python 3.11 and [uv](https://docs.astral.sh/uv/). Pillow is the only dependency.

## Usage

```powershell
uv run contact-sheet renders/run-20261012-162200
```

writes `sheets/run-20261012-162200-contact.png` and its `.json` sidecar. Some
variations:

```powershell
# six across, smaller tiles, only the seeds
uv run contact-sheet exported -c 6 --tile 192 --caption seed

# how big would it be? Writes nothing.
uv run contact-sheet frames/deer-walk --dry-run

# who is taller? Cut-out figures on a line, all at one scale
uv run contact-sheet cutouts/people --layout one-scale --against sora --heights heights.json
```

## Examples

[`examples/`](examples/README.md) runs commands like these on the fox-girl
frames and shows what each printed and wrote.

## How it lays them out

Each image is scaled down to fit a square tile (`--tile`, 256 px by default)
and centred on a light ground. One smaller than the tile stays at its own size,
so pixel art is never blurred up. Transparency shows as the ground, so a cutout
reads as the shape it is. Tiles run in rows of `--columns` (4), 16 px apart.

Under each tile goes the caption `--caption` names:

| caption  | under each image                                                                   |
| -------- | ---------------------------------------------------------------------------------- |
| `auto`   | `prompt` when the manifest gives any prompt, else `name` (the default)             |
| `prompt` | the prompt, wrapped to the tile in up to three lines ("…" if it runs on), the seed |
| `seed`   | the seed alone                                                                     |
| `name`   | the file name                                                                      |
| `none`   | nothing                                                                            |

Prompts and seeds come from a manifest beside the images: the `manifest.json`
asset-workbench's export or `comfy-batch` writes, or a frame set's
`frameset.json`. An image the manifest does not mention gets no prompt.
`--manifest` points at one kept elsewhere. With `--recursive` each subfolder's
own manifest captions its images, then the one in the folder given. An entry is
matched by its path seen from its manifest first, then by its bare file name,
which counts only where it can mean one image: a name two folders share is left
without a prompt rather than given another picture's. With `auto` and no manifest at all, a note says so and how to give
one.

A file that does not open as an image is left out, and a note names it.

Names and prompts are written in Aileron, which has the accented letters of Czech, Polish, German and
the rest of Europe's Latin alphabets (`Jiří` stays `Jiří`). An accent it lacks is left out (`Việt` is `Viet`),
and Cyrillic, Greek or Chinese letters are drawn as boxes.

## At one scale

`--layout one-scale` stands cut-out figures on a line instead of fitting each into a tile. The one
`--against` names (else the first) stands first and is `--tile` pixels tall; its height is a dashed
line through every row, and a row's soles are on a solid one. Under each stands its name and its
height in percent of the first's (`--caption none` leaves it out; prompts and seeds are the grid's).

How tall a figure is goes from its soles to its head: the lowest and the highest row anything shows
in (alpha over 8 of 255, frame-sizer's floor), unless `--heights` says otherwise. It names a JSON
file, by the pictures' names with or without their ending:

```json
{ "emperor": { "head": 103, "tall": 125 }, "bather": { "soles": 120 } }
```

`head` and `soles` are rows of the picture; `tall` a percentage, 5 to 2000, and left out the figure is
as large beside the first as it was drawn. The first is the measure: told any other `tall` than 100
it is refused, as is a picture told of twice. What reaches over the head or under the soles (a crown,
a blade) is drawn all the same. A picture is made smaller smoothly and larger in whole pixels first. One with
its background still (nothing in it more see-through than half) is refused: its height is not its
figure's. So is a sheet over 16384 pixels a side or 100 million in all, before anything is scaled,
and an output whose json would replace the heights file, `--force` or not.

## Options

| flag            | default                       |                                            |
| --------------- | ----------------------------- | ------------------------------------------ |
| `input`         | —                             | folder of images                           |
| `-o, --output`  | `sheets/<folder>-contact.png` | output sheet                               |
| `-c, --columns` | `4`                           | images per row, 1 to 12                    |
| `--tile`        | `256`                         | tile size in pixels, 64 to 1024            |
| `--caption`     | `auto`                        | `auto`, `prompt`, `seed`, `name`, `none`   |
| `--layout`      | `grid`                        | `grid`, or `one-scale` (figures on a line) |
| `--against`     | the first image               | `one-scale`: the one that is the measure   |
| `--heights`     | —                             | `one-scale`: a JSON file of heights        |
| `--manifest`    | beside the images             | where the prompts and seeds are            |
| `--sort`        | `natural`                     | `natural`, `name`, `mtime`, `none`         |
| `--recursive`   | off                           | include subfolders                         |
| `--dry-run`     | off                           | report the sheet, write nothing            |
| `--force`       | off                           | overwrite an existing sheet or its json    |
| `-q, --quiet`   | off                           | no progress or summary output              |

## Output

```
sheets/
  exported-contact.png
  exported-contact.json
```

```json
{
  "sheet": { "file": "exported-contact.png", "width": 560, "height": 704 },
  "source": "../exported",
  "settings": { "columns": 2, "tile": 256, "caption": "prompt",
                "captions_from": "../exported/manifest.json", "sort": "natural" },
  "count": 4,
  "skipped": [],
  "images": [
    { "tile": 1, "file": "001_fox-girl.png", "prompt": "a 2D game sprite of a fox girl, ...", "seed": 81241 }
  ]
}
```

`tile` is the image's place on the sheet, counted along each row; `skipped`
names the files that would not open. A `file` is its path in the folder laid
out, so a `--recursive` sheet says `walk/prompt-000_0.png`; `captions_from` is
then a list when more than one folder had a manifest. A json that would replace
a manifest the captions are read from is refused, `--force` or not, and so is a sheet that would
replace an image it is made from (one written into the folder it shows, made again). `source` and
`captions_from` are `/`-separated and seen from the sheet's own folder (absolute only on another drive), so the json reads the same on any
system and after the whole tree moves. The file is written with LF line ends everywhere.

A sheet at `one-scale` says `layout` and `against` in its settings, and of each image the `head` and
`soles` it stood between and how `tall` it came out, in percent.

## As a library

```python
from pathlib import Path

from contact_sheet import Tile, compose, write_contact_sheet

write_contact_sheet("exported", "sheets/exported.png", columns=3)

tiles = [Tile(Path("a.png"), prompt="a deer", seed=7), Tile(Path("b.png"), seed=8)]
compose(tiles, columns=2, tile=192, caption="prompt").save("two.png")
```

`compose` draws from records already in hand (asset-workbench calls it with its
renders' prompts and seeds), `readable` sorts out the files that will not open,
and `sheet_size` says how big a sheet would be without drawing it. `line_up` draws `Figure`s at one
scale and answers where each stands; a `FigureError` names the picture that cannot and why
(`uncut`, `empty`, `height`), a `SheetTooLarge` the size it would be. `shown_in` is the box a figure
shows in, as `line_up` finds it.

## Tests

```powershell
uv run pytest
```

The images and manifests are made in the tests; nothing is read from disk that
the tests did not write.
