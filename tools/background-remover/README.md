# background-remover

Erase a flat background colour from an image. Point it at a PNG, name the
colour, get back a cutout with a real alpha channel.

One link of a chain: `frame-extractor` pulls frames out of a capture,
`frame-picker` thins them to the ones worth keeping, `background-remover` cuts
those off their background, `frame-sizer` brings them to one size, `sprite-packer`
packs them into a sheet.

```powershell
uv run --project ../frame-extractor extract-frames run.mp4
uv run --project ../frame-picker pick-frames frames/run --unique
uv run remove-background picked/run "#00ff00" --soft 40 --despill
uv run --project ../sprite-packer pack-sprites cutouts/run --trim --layout packed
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
        remove-background <input> '#ffffff' --tolerance 40
```

Pixel art wants a different key altogether, one that never fades a pixel:

```powershell
uv run remove-background render.png --method pixel --grid auto
```

See [Pixel art](#pixel-art) for that and the other methods.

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

The colour itself, when you name none, is the most common one along all four edges. A hill or a
road that stands on the lower edge outvotes the sky over it; `--sample-from top` reads the upper
edge alone. It is for a colour that is sampled: with a colour named, or with `checker` or `outline`,
it is refused.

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

## Pixel art

Everything above is the `smooth` method, the default. It is built for
anti-aliased pictures, where an edge pixel really is part subject and part
background, so fading it is right. Pixel art has no such pixels. An image model
asked for pixel art still paints soft, blurred block edges, and the smooth key
fades every one of them, so the sprite comes out with a smeared rim.

`-m/--method` picks another way to tell background from sprite. Each one keeps a
pixel as it was or clears it, nothing in between:

| method    | what goes                                                         | reads                                            |
| --------- | ----------------------------------------------------------------- | ------------------------------------------------ |
| `smooth`  | the key above: matching, reachable pixels, faded at the edge      | colour, `-t`, `-s`, `--despill`, `--defringe`    |
| `pixel`   | the same match, with hard edges                                   | colour, `-t`                                     |
| `checker` | both squares of a painted transparency checkerboard               | `-t` (the colours are sampled)                   |
| `outline` | everything outside the sprite's dark outline, any background      | `--outline-dark`, `--outline-gap`                |
| `halo`    | `pixel`, then the pale rim on the cut repainted in sprite colours | colour, `-t`, `--halo-width`, `--halo-tolerance` |

A flag the method does not read is refused rather than ignored: `--soft` with
`--method pixel` is a usage error, not a silent no-op.

**`--grid`** goes with any of them but `smooth`. `--grid auto` finds the grid
the art was drawn on, a block of N screen pixels per art pixel, and snaps the
picture to it before the key: each block becomes the one colour most of its
middle is, so the blur between blocks is gone before anything is keyed. The cut
then follows the blocks, and the output is still the input's size. The
detection is sprite-packer's `--pixel-snap auto`, copied, so a render keyed here
and packed there is read as the same grid. When it finds none a note says so;
`--grid 8` names the size instead, and where the blocks start is still found.

**`halo`** is for the ring a hard key leaves: blurred outline pixels too far from
the background to key, too pale to be the sprite. For `--halo-width` rows of kept
pixels along the cut (default 2), any pixel within `--halo-tolerance` of the key
(default 128) is halo. Innermost first, each takes the colour of its neighbour
inside it that is furthest from the key. That is usually the outline, so the
ring becomes a clean outline. The pixels stay opaque, and no blended colour
appears: the palette stays the sprite's own.

**`checker`** samples the two commonest colours around the border and keys
either, still only where the fill can reach from the edge. A border of one
colour is refused, since that is not a checkerboard.

**`outline`** ignores colour. Pixels darker than `--outline-dark` (luma, default
60) are the wall, and everything the fill reaches from the edge without crossing
it goes, so a gradient or a busy backdrop clears as readily as a flat one. Breaks
in the outline up to twice `--outline-gap` wide (default 1) are bridged. It needs
a closed dark outline, and it keeps background walled in by one, between legs or
under an arm, as the colour key keeps the whites of the eyes.

A `smooth` run that looks like upscaled pixel art says so:

```
note: this looks like upscaled pixel art (8px blocks), which the smooth key
      fades at every block edge. Key it hard on its grid:
        remove-background <input> --method pixel --grid auto
```

## Folders

Point it at a directory to do the lot. Each image is keyed on **its own**
sampled colour unless one is named, so a batch of mismatched captures still
comes out right. The cutouts of `picked/walk` go to `cutouts/walk/`, or into
the folder `-o` names, so two clips never share one.

A folder that is not empty is refused without `--force`. With it, the cutouts an
earlier run left there (those its `manifest.json` lists) are replaced by the new
ones once these are written, so a run over fewer frames does not leave the others
between them. Any other file stays, and a note counts the pictures no manifest
says this command wrote, as a run that was stopped leaves them (or one made
before the command wrote a manifest). The summary, and `--dry-run`, say how many
files of the last run go. Refused with `--force` too: the folder the pictures are
read from, or one inside it with `--recursive`, a cutout over its own picture, and
a folder whose `manifest.json` is another command's.

```powershell
uv run remove-background frames/run --recursive -o clean/
```

`--recursive` keeps the subfolder structure, so `run/idle.png` and
`walk/idle.png` do not land on each other. Two images of one name in one folder,
`idle.png` and `idle.jpg`, would: every cutout is a PNG named after its image, so
the folder is refused (exit 2) until one is renamed. A folder is read in natural
order, `frame_9` before `frame_10`, as the other tools read it.

## Options

| flag               | default              |                                                   |
| ------------------ | -------------------- | ------------------------------------------------- |
| `input`            | —                    | image, or folder of images                        |
| `color`            | sampled              | colour to remove: `#rrggbb`, a name, or `r,g,b`   |
| `-o, --output`     | `cutouts/<name>`     | output file, or a folder (a name with no suffix)  |
| `-t, --tolerance`  | `12`                 | how far a channel may stray and still be erased   |
| `-s, --soft`       | `0`                  | fade, rather than erase, over this much further   |
| `--despill`        | off                  | take the key colour out of faded edge pixels      |
| `--defringe`       | `2`                  | rows of kept edge pixels to clear of key tint     |
| `--everywhere`     | off                  | ignore reachability; take every matching pixel    |
| `--border`         | `1`                  | how deep to sample the background from            |
| `--sample-from`    | `all`                | the edges it is sampled from: `all`, or the `top` |
| `-m, --method`     | `smooth`             | `smooth`, `pixel`, `checker`, `outline` or `halo` |
| `--grid`           | off                  | snap to the pixel grid first: `auto` or a size    |
| `--halo-width`     | `2`                  | `halo`: rows of kept pixels to repaint            |
| `--halo-tolerance` | `128`                | `halo`: how near the key a kept pixel is halo     |
| `--outline-dark`   | `60`                 | `outline`: how dark (luma) the outline is         |
| `--outline-gap`    | `1`                  | `outline`: bridge breaks up to twice this wide    |
| `--recursive`      | off                  | include subfolders                                |
| `--dry-run`        | off                  | report what would go, write nothing               |
| `--force`          | off                  | overwrite the output, replacing the last run      |
| `-q, --quiet`      | off                  | no progress or summary output                     |

## Output

Always RGBA PNG, the same size as the input — nothing is cropped, so frames
stay registered and `pack-sprites --trim` can decide what to do about the empty
space later.

The summary says what went:

```
512x512, #00ff00: 63% cleared (161284 pixels, 1902 faded)
written to cutouts/hero.png
```

A method other than `smooth` names itself, the grid it snapped to, and for
`halo` how many pixels it repainted:

```
256x256, #ffffff, pixel, 8px grid: 51% cleared (33600 pixels)
```

A folder's cutouts get a `manifest.json` beside them: the folder read (`source.dir`, as a path from
the manifest's own folder), the settings, and per picture its `source`, its `file`, the `color` keyed
(two for `checker`, `null` for `outline`), the cell of the `grid` it was snapped to, and the pixels
`removed`, `softened` and `repainted`. A single picture gets none.

It speaks up when a key plainly missed, or took the subject with it.

## As a library

```python
from background_remover import remove_background, sample_background
from PIL import Image

image = Image.open("hero.png")
cutout = remove_background(image, sample_background(image), soft=40, despill=True)
cutout.image.save("hero-cut.png")
print(cutout.removed, cutout.softened, cutout.cleared)
```

The other methods take the same call. `sample_key` gives the key each one
wants (one colour, a checkerboard's two, or none for outline):

```python
from background_remover import remove_background, sample_key

key = sample_key(image, "halo")
cutout = remove_background(image, key, method="halo", grid="auto", tolerance=24)
print(cutout.grid, cutout.repainted)
```

`detect_grid`, `to_cells` and `from_cells` are the grid snap on its own, and
`checker_mask`, `outline_mask` and `restroke` the pieces the methods are made of.

`border_flatness(image)` returns the share of the border that is its main
colour, and the colour; `is_busy(image)` says whether that share is too low for
a sampled key, and a sampled `Cutout` keeps it as `border_off`.

`median_background(images)` is another way to read the colour, for pictures a
model rendered: the median of what lies a little way in from the top and the
bottom, of one picture or of a whole clip. Their background is noise round one
colour, so the commonest exact colour of the edge can be that of a post which
stands on it.

`is_key_colour(rgb)` says whether a colour is a magenta or green a background is
painted in to be keyed: one no sprite is likely to hold, so a wide `tolerance`
takes what a model shades towards the corners and nothing of the figure.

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
