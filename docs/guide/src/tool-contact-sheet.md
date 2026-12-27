# contact-sheet

contact-sheet lays a folder of images out on one page, with a line under each image saying what made it: its prompt and seed when they are known, or its file name. Use it to look over a batch of renders at once, to share a batch as one picture, or to keep a record of which seed gave which picture.

It usually comes after [`comfy-batch`](tool-comfy-batch.md), whose output folder it can read as it is, but any folder of images works, a folder of frames included.

A contact sheet is for people to look at. The images are scaled to fit and nothing records where each one sits, so a game engine cannot use it. For a sprite sheet an engine can read, use [`pack-sprites`](tool-sprite-packer.md).

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/contact-sheet
uv sync
```

Then run the commands below from that folder.

## A first run

Point it at a folder:

```
uv run contact-sheet renders/deer
```

This writes `sheets/deer-contact.png` and a `sheets/deer-contact.json` beside it. The sheet is named after the folder it lays out; `-o` names another file.

To see how big a sheet would be before writing it, add `--dry-run`. Here it is on the sample folder that comes with the tool:

```
uv run contact-sheet examples/input --dry-run
```

```
7 images on a 1104x608 sheet (4 across, 2 down, captioned by name)
dry run: nothing written

note: there is no manifest beside the images, so each is captioned with its file
      name. If the prompts and seeds are written down elsewhere, point at them:
        contact-sheet <folder> --manifest path/to/manifest.json
```

## How the page is laid out

Each image is scaled down to fit a square tile and centred in it. The tile is 256 pixels unless you set `--tile`. An image smaller than the tile keeps its own size, so pixel art is never blurred by enlarging. Transparent parts show the sheet's light background, so a cutout reads as the shape it is.

Tiles run in rows of four, 16 pixels apart. `--columns` (or `-c`) changes how many go in a row: more columns give a wider, shorter sheet.

A file in the folder that does not open as an image is left out, and a note names it.

## What goes under each image

`--caption` chooses the line under each tile.

| Caption  | Under each image                                                               |
| -------- | ------------------------------------------------------------------------------ |
| `auto`   | the prompt and seed when any prompt is known, else the file name (the default) |
| `prompt` | the prompt, wrapped to the tile in up to three lines, and the seed             |
| `seed`   | the seed alone                                                                 |
| `name`   | the file name                                                                  |
| `none`   | nothing                                                                        |

The prompts and seeds are read from a manifest beside the images. A *manifest* is the JSON file a tool writes to record what it made: the `manifest.json` that comfy-batch or Smidja Studio's export writes, or a frame set's `frameset.json`. It is found without your help when it sits in the folder. When it is kept somewhere else, point at it with `--manifest`. An image the manifest does not mention gets no prompt.

With `--recursive`, each subfolder's own manifest is read, so several comfy-batch runs can go on one sheet even though their files have the same names. Images are then called by their path, such as `walk/prompt-000_0.png`. When one manifest covers several folders and a name could mean more than one picture, that picture is left without a prompt.

A strip of seeds is handy for choosing a seed by eye: small tiles, more of them in a row, and only the seed under each.

```
uv run contact-sheet exported -c 6 --tile 192 --caption seed
```

## Who is taller than whom

A tile makes every picture the same size, so it cannot show that the emperor is taller than the girl. For that, stand them on a line at one scale:

```
uv run contact-sheet examples/input --layout one-scale --against frame_000005_t0.208s --heights examples/heights.json --tile 160
```

```
7 images on a 751x488 sheet (4 across, 2 down, at one scale beside frame_000005_t0.208s.png)
written to sheets\input-contact.png and sheets\input-contact.json
```

The pictures have to be cut out; one that still has its background is refused by name. The one `--against` names stands first and is drawn as tall as `--tile` says. Its height runs as a dashed line through every row, and the soles of a row stand on a solid line. Without `--against` the first picture in the folder is the measure. Under each figure stand its name and its height in percent of the first one's. A long name is cut short there, never the height. `--caption none` leaves the line under each out; `prompt` and `seed` belong to the grid.

A figure is as large beside the first as it was drawn, unless you say how tall it is. That goes in a small JSON file, by the pictures' names, which `--heights` points at:

```json
{
  "emperor": { "head": 103, "tall": 125 },
  "bather": { "soles": 120 }
}
```

- `tall` is the height in percent of the first figure's, from 5 to 2000: 125 is a quarter taller. The first is 100, whatever it is.
- `head` and `soles` are the rows of the picture, counted from its top, between which the figure stands. Without them they are the highest and the lowest row anything shows in, which is wrong for a crown, a raised sword or a jump. Name them there, and the crown rises above the line instead of making the emperor shorter.

## Options

| Option          | Default                       | Meaning                                     |
| --------------- | ----------------------------- | ------------------------------------------- |
| `input`         |                               | the folder of images                        |
| `-o, --output`  | `sheets/<folder>-contact.png` | the sheet to write                          |
| `-c, --columns` | 4                             | images in a row, 1 to 12                    |
| `--tile`        | 256                           | tile size in pixels, 64 to 1024             |
| `--caption`     | `auto`                        | `auto`, `prompt`, `seed`, `name`, `none`    |
| `--layout`      | `grid`                        | `grid`, or `one-scale`: figures on a line   |
| `--against`     | the first image               | `one-scale`: the figure that is the measure |
| `--heights`     |                               | `one-scale`: the JSON file of heights       |
| `--manifest`    | beside the images             | where the prompts and seeds are             |
| `--sort`        | `natural`                     | `natural`, `name`, `mtime`, `none`          |
| `--recursive`   | off                           | include subfolders                          |
| `--dry-run`     | off                           | report the sheet's size, write nothing      |
| `--force`       | off                           | overwrite an existing sheet or its JSON     |
| `-q, --quiet`   | off                           | no progress or summary; errors still print  |

`--sort` sets the order of the images on the page. `natural` reads numbers in names as numbers, so `frame_2` comes before `frame_10`; `name` is plain alphabetical order; `mtime` is oldest file first; `none` takes them as the folder lists them.

## What it writes

The sheet, a PNG, and a `.json` file of the same name beside it. The JSON records the sheet's size, the folder it came from, the settings, the files that were skipped, and for each image its place on the sheet (counted along each row), its file name, and its prompt and seed where known. Neither file is written over an existing one unless you add `--force`, and a manifest the prompts are read from, or an image shown on the sheet, is never written over at all. So if you put the sheet into the folder it shows, take it out before you make it again.

The examples page shows five runs with their sheets, one of them a folder exported from Smidja Studio, captioned by prompt and seed.
