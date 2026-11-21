# frame-sizer

Measure a folder of frames, and bring them to one character height or one pixel-art size.

Frames cut from a video or painted by a model seldom hold the character at one size: a camera
zooms, a model draws one frame a head taller, and the animation shows it as the sprite shrinking
for a frame. `size-frames` measures the character in every frame (the box of its alpha), says which
frames sit off the set's own height, and brings them back onto it with the feet on one line. It
also brings a whole set to one size, snapping pixel art to the grid it was painted on first.

It sits between `remove-background` and `pack-sprites` in the chain:

```
remove-background -> cutouts/ -> size-frames -> sized/ -> pack-sprites / build-animation
```

## Setup

```powershell
cd tools/frame-sizer
uv sync
```

## Usage

```powershell
# Which frames are off? A table on stdout, nothing written.
uv run size-frames cutouts/run

# The off frames brought to the set's height, feet on one line, into sized/run/
uv run size-frames cutouts/run --normalise

# A crouch is short on purpose: leave frame 5 alone
uv run size-frames cutouts/run --normalise --keep 5

# The zoomed frames brought back to the first frame's height
uv run size-frames cutouts/run --normalise --reference 1

# The whole set at 32x32, standing on the bottom edge
uv run size-frames cutouts/slime --to 32x32 --anchor feet

# Pixel art at the size it was painted at
uv run size-frames cutouts/slime --to art
```

## Examples

[`examples/`](examples/README.md) runs each of these on a set cut from `samples/fox-girl.mp4`, with
what they printed.

## How it decides

**The character** is what the frame's alpha keeps (alpha over 8 of 255, so a soft edge or a stray
speck does not count). Run `remove-background` first: a frame with no transparency at all has
nothing to tell the character from the background, so its box is the whole frame, and the command
says how many such frames it found.

**Off** is more than `--flag` percent (default 10) from the target: the median of the frames that
have a character in them, `--target` pixels, or the height of the `--reference` frame. Frames
without a character do not pull the median.

**Normalise** rescales only the frames that are off (and those named by `--rescale`, but never
those named by `--keep`) to the target, each about its own box. It then moves each so its anchor
(the feet, the centre or the top of its box) lies on the line the untouched frames share, its box's
centre staying on its column. Frames inside the band keep every pixel. The cell stays the frames'
size, so a frame scaled up is cut at the edge, unless `--grow` lets the cell grow to hold every
frame and every rescaled character (moving them all down or right when one would pass the top or
the left edge). Frames of mixed sizes need `--grow`: without it they are refused rather than padded
or cut to the first frame's size. `nearest` (the default) keeps pixels hard; `smooth` (Lanczos) is
for art that is not pixel art.

**Resize** treats the set as one: one snap, one crop, one scale, so a walk cycle stays registered.

1. **Snap** (the default resample): the block size the art was painted at is found once for the
   whole set, and each block becomes one pixel. Without a grid it says so and scales with nearest.
2. **Trim**: the set is cropped to the box that holds every frame's sprite (`--no-trim` keeps the
   canvas). Alpha of 8 or under, a soft edge's last specks, is not the sprite.
3. **Fit**: `pad` scales to fit inside the size and pads with transparency, `crop` scales to cover
   and cuts the overflow, `stretch` ignores the aspect. `--anchor centre` (the default) or `feet`.

`--to art` stops after the snap and the trim. When a nearest-neighbour step is not whole, so that
some pixels come out wider than others, a `note:` names a size that keeps them even.

A folder's `anchors.json` (the pivots and boxes `pack-sprites` carries) is not copied: the frames
moved, so its numbers would not fit them. The command says so.

## Options

| flag           | default                    |                                                            |
| -------------- | -------------------------- | ---------------------------------------------------------- |
| `input`        | —                          | folder of frames (cutouts)                                 |
| `-o, --output` | `sized/<folder>`           | output folder                                              |
| `--normalise`  | off                        | bring the frames to the set's one height                   |
| `--to`         | —                          | bring the set to one size: `WxH`, one side, or `art`       |
| `--anchor`     | `feet`; `centre` (`--to`)  | `feet`, `centre`, `top`; `--to` takes `centre`, `feet`     |
| `--resample`   | `nearest`; `snap` (`--to`) | `nearest`, `smooth`; `--to` also `snap`                    |
| `--flag`       | `10`                       | percent off the target that counts as off                  |
| `--target`     | the median                 | the height, in pixels, to bring frames to                  |
| `--reference`  | —                          | this frame's height is the target (from 1)                 |
| `--keep`       | —                          | frames left alone, as `4,9` (from 1)                       |
| `--rescale`    | —                          | frames rescaled though inside the band                     |
| `--grow`       | off                        | the cell grows to hold every frame and character           |
| `--fit`        | `pad`                      | `pad`, `crop`, `stretch` (`--to`)                          |
| `--no-trim`    | off                        | keep the canvas instead of cropping to the sprite (`--to`) |
| `--sort`       | `natural`                  | `natural`, `name`, `mtime`, `none`                         |
| `--dry-run`    | off                        | report what would change, write nothing                    |
| `--force`      | off                        | write into a non-empty folder                              |
| `-q, --quiet`  | off                        | no progress or summary output                              |

Without `--normalise` or `--to` the command only surveys; `--flag` and `--target` still apply, and
the flags only a normalise or a resize uses are refused. Two frames that share a name (`a.png`,
`a.webp`) are refused, since each is written as its name's PNG.

## Output

```
sized/
  run/
    run_0.png
    ...
    manifest.json
```

Every frame is written as a PNG under its own name. `manifest.json` records the folder read (as a
path from the manifest's own folder), what was done (`normalise` or `resize`: the survey, the
settings, the cell or the size, the `note`), the frames with no transparency, whether an
`anchors.json` was left behind, and per frame its `source`, `file`, `from` and `to` sizes and, for
a normalise, the `scale` it got (`null`: its pixels were kept).

## As a library

```python
from PIL import Image

from frame_sizer import measure, normalise_set, normalise_settings, resize_set, resize_settings

frames = [Image.open(f"cutouts/run/run_{i}.png") for i in range(8)]
even, info = normalise_set(frames, normalise_settings({"anchor": "feet", "keep": [4]}))
small, info = resize_set(frames, resize_settings({"width": 32, "height": 32}))
print(measure(frames[0]).height, info["note"])
```

`measure(image, silhouette=...)` measures whatever mask the function gives back, and
`normalise_set` and `match_height` take the same `silhouette`: asset-workbench hands in a key from
background-remover, so a frame it has not cut is measured as a cut would leave it.
`survey(measures)` flags the frames off the median; `plan` says the scale each frame would get;
`match_height(image, 60)` brings one picture's character to a height on its own canvas.
`survey_folder` and `size_folder` are the command's two halves.

A setting or a set it cannot work with raises a `SizeError`: a `ValueError` that also carries a
stable `code`, the sentence's `template` and its `params`.

## Tests

```powershell
uv run pytest
```
