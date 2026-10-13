# background-remover

Erase a flat background colour from an image. Point it at a PNG, name the
colour, get back a cutout with a real alpha channel.

One of a set of four: `frame-extractor` pulls frames out of a capture,
`frame-picker` thins them to the ones worth keeping, `background-remover` cuts
those off their background, `sprite-packer` packs them into a sheet.

```powershell
uv run --project ../frame-extractor extract-frames run.mp4
uv run --project ../frame-picker pick-frames frames/run --unique
uv run remove-background picked/run "#00ff00" --soft 40 --despill -o clean/
uv run --project ../sprite-packer pack-sprites clean --trim --layout packed
```

## Setup

```powershell
uv sync
```

Pillow and NumPy.

## Usage

```powershell
uv run remove-background hero.png white
```

Writes `cutouts/hero.png`. The colour can be a hex code, a name, or `r,g,b`:

```powershell
uv run remove-background hero.png "#2b8a3e"
uv run remove-background hero.png 43,138,62
```

Leave it out and it is read off the border of the image — the commonest colour
around the edge:

```powershell
uv run remove-background hero.png
```

That is a guess, so the summary line always says which colour it used. It is
a good guess only when the border is one colour: a render with scenery running
off its edge (grass along the bottom, a sky that shades) has a border the key
can only partly clear. So a sampled run also measures how much of the border
sits off its main colour, and when more than a quarter does a note names the
worst image and the colour to give instead:

```
note: the border of 1 of 1 image is not one flat colour (a.png: 44% off
      its main colour), so a sampled key leaves some background behind. Name the
      colour and widen the match:
        remove-background <input> --color '#ffffff' --tolerance 40
```

## Examples

[`examples/`](examples/README.md) works through the flags above against
`examples/input`, seven frames of the sample clip drawn on flat white — including
what `--everywhere` does to the whites of the character's eyes.
`pwsh examples/run.ps1` or `bash examples/run.sh` runs the lot.

## How it decides

A pixel goes when it **matches the colour** *and* **can be reached from the
edge of the image** without crossing anything that does not.

The second half is the point. Key white off a character drawn on a white sheet
and the whites of their eyes stay: same colour, but the outline walls them off
from the border. A plain colour replacement cannot tell the difference, and
punches holes through the subject.

```
before                  edge-aware              --everywhere
+------------+          +------------+          +------------+
|WWWWWWWWWWWW|          |            |          |            |
|WWW######WWW|          |   ######   |          |   ######   |
|WWW#WW##WWW#|    ->    |   #WW##   #|    ->    |   #  ##   #|
|WWW######WWW|          |   ######   |          |   ######   |
|WWWWWWWWWWWW|          |            |          |            |
+------------+          +------------+          +------------+
                        eyes kept               eyes gone too
```

Pass `--everywhere` when you actually want every matching pixel, holes and all
— useful when the background shows through a window in the subject.

Already-transparent pixels count as background, so a fill travels through them.
Running the tool twice, or over a sprite that was cut out badly once already,
does the sensible thing.

## Soft edges

`--tolerance` (default 12) is how far a channel may stray from the colour and
still be erased outright — enough to absorb JPEG noise or a gradient that is
almost flat.

`--soft` extends that by a band in which pixels **fade** rather than vanish, in
proportion to how close they are. An anti-aliased outline lives in exactly that
band, so this is what keeps a cut edge smooth instead of turning it into a
staircase:

|                         | edge                                    |
| ----------------------- | --------------------------------------- |
| `-t 12`                 | hard, jagged, keeps a rim of background |
| `-t 12 -s 40`           | smooth, still slightly tinted           |
| `-t 12 -s 40 --despill` | smooth and clean                        |

`--despill` finishes the job. A half-transparent edge pixel is a *blend* of the
subject and whatever was behind it, so keying a strong background leaves a
fringe in its colour — the green rim of a bad chroma key. Undoing the blend
recovers the subject's own colour. It only touches the pixels that were faded.

`--defringe N` (default 2) handles the other half of the rim: pixels the key
*kept*. A white sheet leaves a ring of opaque, pale grey-ish outline pixels that
sit just beyond `--tolerance`. For the `N` rows of kept pixels along the cut, the
subject's own colour is borrowed from the pixels just inside them, the blend
`a*subject + (1-a)*white` is solved for `a`, and the pixel gets that coverage
and that colour back. A colour too close to the key to tell blend from subject
(a white eye) is left alone. `--defringe 0` turns it off.

Distance is measured per channel: `--tolerance 8` means no channel is more than
8 away from the key colour, not a diagonal through colour space.

## Folders

Point it at a directory to do the lot. Each image is keyed on **its own**
sampled colour unless one is named, so a batch of mismatched captures still
comes out right.

```powershell
uv run remove-background frames/run --recursive -o clean/
```

`--recursive` keeps the subfolder structure, so `run/idle.png` and
`walk/idle.png` do not land on each other.

## Options

| flag              | default              |                                                 |
| ----------------- | -------------------- | ----------------------------------------------- |
| `input`           | —                    | image, or folder of images                      |
| `color`           | sampled              | colour to remove: `#rrggbb`, a name, or `r,g,b` |
| `-o, --output`    | `cutouts/<name>.png` | output file or folder                           |
| `-t, --tolerance` | `12`                 | how far a channel may stray and still be erased |
| `-s, --soft`      | `0`                  | fade, rather than erase, over this much further |
| `--despill`       | off                  | take the key colour out of faded edge pixels    |
| `--defringe`      | `2`                  | rows of kept edge pixels to clear of key tint   |
| `--everywhere`    | off                  | ignore reachability; take every matching pixel  |
| `--border`        | `1`                  | how deep to sample the background from          |
| `--recursive`     | off                  | include subfolders                              |
| `--dry-run`       | off                  | report what would go, write nothing             |
| `--force`         | off                  | overwrite an existing output                    |
| `-q, --quiet`     | off                  | no per-image output                             |

## Output

Always RGBA PNG, the same size as the input — nothing is cropped, so frames
stay registered and `pack-sprites --trim` can decide what to do about the empty
space later.

The summary says what went:

```
512x512, #00ff00: 63% cleared (161284 pixels, 1902 faded)
written to cutouts/hero.png
```

and speaks up when a key plainly missed, or took the subject with it.

## As a library

```python
from background_remover import remove_background, sample_background
from PIL import Image

image = Image.open("hero.png")
cutout = remove_background(image, sample_background(image), soft=40, despill=True)
cutout.image.save("hero-cut.png")
print(cutout.removed, cutout.softened, cutout.cleared)
```

`border_flatness(image)` returns the share of the border that is its main
colour, and the colour; `is_busy(image)` says whether that share is too low for
a sampled key, and a sampled `Cutout` keeps it as `border_off`.

`background_mask` returns the per-pixel alpha multiplier on its own, for a
different notion of what to do with it, and `edge_connected` is just a flood
fill over a boolean array.

## Tests

```powershell
uv run pytest
```

The suite covers the reachability rule and the colour maths directly, then runs
the tool end to end over generated PNGs and checks the alpha channel that comes
out.
