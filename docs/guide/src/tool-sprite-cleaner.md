# sprite-cleaner

sprite-cleaner tidies up after the background is gone. A cutout that looks fine on white often shows its flaws on a dark level: a few white dots along the outline, a crumb floating beside the character, a tiny hole in the hair where the background shows through. Each is only a pixel or two, and painting them out by hand on forty frames is a long afternoon. sprite-cleaner finds them and takes them out.

It works on *cutouts*: frames with the background already taken out, as [`background-remover`](tool-background-remover.md) writes them. Run it straight after, and before [`frame-sizer`](tool-frame-sizer.md): once a frame is resized, a stray pixel is blended into the ones around it and can no longer be told apart. If your cutouts are already clean, skip it.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/sprite-cleaner
uv sync
```

Then run the commands below from that folder.

## Specks and pinholes

Give it a cutout, or a folder of them:

```
uv run clean-sprites cutouts/fox-girl
```

Two things happen to each frame. *Specks*, small groups of pixels that float apart from the character, are cleared. *Pinholes*, tiny see-through gaps inside it, are filled with the colour around them. The cleaned frames go into `cleaned/fox-girl/` under their old names, and your cutouts are left as they were.

Up to 4 pixels counts as small. `--speck-size 10` clears bigger crumbs, and `--hole-size 0` leaves every gap alone.

Sparks, dust and sweat drops float apart from the character too. If yours are that small, lower `--speck-size` so they stay.

## Leftovers of the background

The white dots along an outline are not loose: they touch the character. To find those, sprite-cleaner needs to know what colour the background was:

```
uv run clean-sprites cutouts/fox-girl --background white
```

You can write a name, a code such as `"#00ff00"`, or three numbers such as `0,255,0`. About right is good enough. The tool accepts colours near the one you name, and `--tolerance` sets how near: 48 to start with, lower to be stricter, higher to be looser.

Often what stays behind is not white at all but grey: the white of the background blended into a dark outline. The tool finds that fringe too. It compares each pixel on the edge with the ones just behind it, so a grey dot on a black outline goes, while a cream coat or a white tail that reaches the edge stays. If your character loses a pale edge that was drawn on purpose, `--no-fringe` leaves such pixels alone.

Only leftovers on the edge of the cutout go. White inside the character, like the white of an eye, stays, and the tool tells you how many such spots it left. If your character has nothing in that colour, `--enclosed` clears those as well.

## Look before you clean

Add `--dry-run` to any command and it only tells you what it would do:

```
uv run clean-sprites cutouts/fox-girl --background white --dry-run
```

You get a line per frame with how many of each it found. A frame with far more than the others is worth opening.

## Pixel art

An image model asked for pixel art paints each art pixel as a block of many screen pixels, so one stray art pixel is far bigger than 4. Add `--grid auto` and the tool finds the block size, puts the picture back on it, and counts in art pixels:

```
uv run clean-sprites renders/slime.png --grid auto
```

If it finds no grid, count the pixels across one block and give the number, like `--grid 8`.

## Single pixels of the wrong colour

`--odd` also looks for one pixel inside the character that is unlike all eight around it, and repaints it in their colour. It is off unless you ask, because a glint in an eye or on a blade is exactly that too. Run it with `--dry-run` first, and compare the result with the original.

## Options

| Option             | Default          | Meaning                                                    |
| ------------------ | ---------------- | ---------------------------------------------------------- |
| `input`            |                  | a cutout, or a folder of them                              |
| `-o, --output`     | `cleaned/<name>` | where the result is written                                |
| `--speck-size`     | 4                | clear loose groups up to this many pixels                  |
| `--hole-size`      | 4                | fill gaps up to this many pixels                           |
| `--grid`           | off              | count in art pixels: `auto`, or the block size             |
| `-b, --background` |                  | about the colour that was removed                          |
| `-t, --tolerance`  | 48               | how near that colour still counts, 0 to 255                |
| `--leftover-size`  | 16               | clear leftovers up to this many pixels                     |
| `--enclosed`       | off              | clear leftovers inside the character too                   |
| `--no-fringe`      | off              | leave edge pixels the background is blended into           |
| `--odd`            | off              | repaint single pixels unlike all those around them         |
| `--odd-tolerance`  | 64               | how different such a pixel must be, 0 to 255               |
| `--recursive`      | off              | include subfolders                                         |
| `--dry-run`        | off              | say what would change, write nothing                       |
| `--force`          | off              | write over results already there, replacing the last run    |
| `-q, --quiet`      | off              | no progress or summary; errors still print                 |

## What it writes

```
cleaned/
  fox-girl/
    frame_000005_t0.208s.png
    ...
    manifest.json
```

Every frame is a PNG of the same size as before, so an animation stays lined up. `manifest.json` records the folder that was read, the settings, and everything that was found in each frame and where.

To run it again into the same folder, add `--force`. The frames the last run put there are replaced by the new ones, so a shorter run leaves none of the old ones behind, and your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the frames it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your frames are read from (or one inside it, with `--recursive`), and one that holds the `manifest.json` of another tool.

The examples page shows each of these commands run on sample cutouts, with what they printed.
