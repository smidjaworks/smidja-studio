# sprite-cleaner

Take stray pixels out of a cutout: specks floating beside the sprite, pinholes
in it, and bits of the old background still stuck to its edge.

One link of a chain, and an optional one: `background-remover` cuts the frames
off their background, `sprite-cleaner` tidies what the cut left behind,
`frame-sizer` brings them to one size. Clean before sizing: a resize blends a
stray pixel into its neighbours, and then nothing can tell it from the sprite.

```powershell
uv run --project ../background-remover remove-background picked/run -o cutouts/run
uv run clean-sprites cutouts/run --background white
uv run --project ../sprite-packer pack-sprites cleaned/run --trim
```

## Setup

```powershell
uv sync
```

Pillow and NumPy.

## Usage

```powershell
uv run clean-sprites cutouts/hero.png
```

Writes `cleaned/hero.png` with loose specks cleared and pinholes filled. Name
the colour that was removed and the leftovers of it go too:

```powershell
uv run clean-sprites cutouts/hero.png --background white
uv run clean-sprites cutouts/hero.png --background "#00ff00" --tolerance 80
```

It need only be about right. The key already took the close matches, so what is
left sits a little off the colour, and `--tolerance` says how far off counts.

A folder works the same way. See what would change before anything is written:

```powershell
uv run clean-sprites cutouts/run --background white --dry-run
```

Upscaled pixel art is cleaned on its own grid, where a stray is a whole block:

```powershell
uv run clean-sprites render.png --grid auto
```

## Examples

[`examples/`](examples/README.md) runs the flags above on the seven frames
`background-remover` cuts out in its own examples, and on a piece of pixel art.
`pwsh examples/run.ps1` or `bash examples/run.sh` runs the lot.

## How it decides

Four checks, in this order, each on what the one before left:

| check     | what it finds                                               | what happens                              | on when              |
| --------- | ----------------------------------------------------------- | ----------------------------------------- | -------------------- |
| leftovers | about the background's colour, or mixed with it, on the cut | cleared                                   | `--background` given |
| specks    | a group of touching pixels apart from the sprite            | cleared                                   | always               |
| pinholes  | a see-through gap the sprite closes in                      | filled with the commonest colour near it  | always               |
| odd       | one pixel unlike all eight around it, when those agree      | repainted in the commonest colour of them | `--odd`              |

A group counts up to a size, `--speck-size`, `--hole-size` and
`--leftover-size`; 0 turns its check off. Pixels touching at a corner are one
group. The largest group in the picture is the sprite and is never a speck,
however small it is.

**A leftover has to touch the cut.** Clear every white pixel off a character cut
from a white sheet and the whites of the eyes go too. So a patch the sprite
closes in on all sides stays, and a note says how many did. `--enclosed` clears
those as well, for a sprite with no such colour of its own.

**A fringe is a mix.** A soft edge leaves pixels that are half background and
half outline: grey around a dark sprite cut from white, and too far from white
for `--tolerance` to call background. So a pixel on the cut goes too when its
colour lies between the background's and that of every sprite pixel behind it,
40% of the way at least. `--tolerance` is how far off that line it may be. One
pixel of its own colour behind it and it stays, which spares a cream coat or a
white tail. At most two pixels deep; `--no-fringe` turns it off.

**An odd colour is a guess.** A glint on a sword is one pixel unlike the rest
just as noise is, and nothing in one picture tells them apart. So the check is
off until asked for, and it wants all eight neighbours to agree, which leaves
lines and corners alone. Try it with `--dry-run`.

**Small on purpose is still small.** Sparks, dust and sweat drops are loose
groups too, and pale ones look like a white background. Lower `--speck-size` or
`--tolerance` when they go. A note says so when more than 5% of a picture went.

A repaired pixel takes a colour one of its neighbours has, never a blend, so the
palette stays the sprite's own.

**`--grid`** finds the block of screen pixels one art pixel is painted as
(`auto`) or takes its size (where the blocks start is found either way), and snaps the picture to it before the checks: each
block becomes the one colour most of its middle is. Sizes then count art pixels.
The snap flattens the blur between blocks across the whole picture, as
background-remover's `--grid` does. The detection is sprite-packer's
`--pixel-snap auto`, copied.

## Options

| flag               | default          |                                                     |
| ------------------ | ---------------- | --------------------------------------------------- |
| `input`            | —                | cutout, or folder of cutouts                        |
| `-o, --output`     | `cleaned/<name>` | output file or folder                               |
| `--speck-size`     | `4`              | clear loose groups of up to this many pixels        |
| `--hole-size`      | `4`              | fill enclosed gaps of up to this many pixels        |
| `--grid`           | off              | snap to the pixel grid first: `auto` or a size      |
| `-b, --background` | —                | about the colour that was removed                   |
| `-t, --tolerance`  | `48`             | how far a channel may stray and still be background |
| `--leftover-size`  | `16`             | clear background patches of up to this many pixels  |
| `--enclosed`       | off              | clear those inside the sprite too                   |
| `--no-fringe`      | off              | leave edge pixels the background is mixed into      |
| `--odd`            | off              | repaint single pixels unlike the eight around them  |
| `--odd-tolerance`  | `64`             | how far a channel must stray to be odd              |
| `--recursive`      | off              | include subfolders                                  |
| `--dry-run`        | off              | report what would change, write nothing             |
| `--force`          | off              | overwrite the output, replacing the last run        |
| `-q, --quiet`      | off              | no progress or summary output                       |

`--tolerance`, `--leftover-size`, `--enclosed` and `--no-fringe` are refused without
`--background`, and `--odd-tolerance` without `--odd`, rather than ignored.

## Output

Always RGBA PNG, the same size as the input, so frames stay registered and any
anchors placed on them still fit. A folder is written with a `manifest.json`:
the folder read, the settings, and for each picture every find with its kind,
its box in the picture (`[x, y, width, height]`) and its pixels.

```
128x128: 34 leftovers cleared (71 px), 1 speck cleared (1 px), 2 pinholes filled (4 px)
written to examples\out\background.png
```

A picture with nothing see-through in it still has its background, so there is
nothing for a speck to float in; a note says to cut it first.

A folder that is not empty is refused without `--force`. With it, the pictures an earlier run left there
(those its `manifest.json` lists) are replaced by the new ones once these are written, so a shorter
run does not leave the longer one's between them. Any other file stays, and a
note counts the pictures no manifest says this command wrote, as a run that was stopped leaves them.
The summary, and `--dry-run`, say how many files of the last run go. Refused with `--force` too: the
folder the pictures are read from, or one inside it with `--recursive`, a picture over itself, and a
folder whose `manifest.json` is another command's.

## As a library

```python
from PIL import Image
from sprite_cleaner import CleanSettings, clean

image = Image.open("hero.png")
settings = CleanSettings(background=(255, 255, 255))

look = clean(image, settings)
for find in look.finds:
    print(find.id, find.kind, find.box, find.pixels)

# The same again, leaving one find as it is.
cleaned = clean(image, settings, keep=[look.finds[0].id])
cleaned.image.save("hero-clean.png")
```

`clean_files` does a picture or a folder and writes the results. A setting that
cannot work raises `CleanError`, a `ValueError` with a stable `code`.

## Tests

```powershell
uv run pytest
```

The suite tests each check on pictures small enough to read, then runs the
command end to end and looks at what landed on disk.
