# sprite-packer examples

`input/` holds the seven cutouts `remove-background` produced from
`samples/fox-girl.mp4`: 128x128 RGBA, the character keyed off its white
background, each frame still on its full canvas.

`result/fox.png` and `result/fox.json` are example 2's output, committed so the
sheet can be looked at without running anything.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. What would the sheet look like?

```powershell
uv run pack-sprites examples/input --dry-run
```

```
7 sprites packed into 384x384 (grid, 3x3 of 128x128 cells, 78% used)
dry run: nothing written
```

The geometry is worked out from the image headers, so this is fast and answers
the only question that usually matters: how big is the sheet going to be.

## 2. The default grid

```powershell
uv run pack-sprites examples/input -o examples/out/fox.png
```

```
7 sprites packed into 384x384 (grid, 3x3 of 128x128 cells, 78% used)
written to examples\out\fox.png and examples\out\fox.json
```

This is `result/fox.png`. Seven frames into a 3x3 lattice, so the last two cells
are empty and 78% of the sheet is claimed. Columns default to near-square; `-c 4`
would give 4x2 and waste one cell instead of two.

A grid is fully described by three numbers — columns, rows, cell size — so an
engine can slice it without reading the atlas at all. That is what Godot's
`AnimatedSprite2D` and Unity's grid slicer both expect, and it is why the grid is
the default for animation frames.

```json
{
  "sheet": {
    "file": "fox.png",
    "width": 384, "height": 384,
    "layout": "grid",
    "columns": 3, "rows": 3,
    "cell": { "width": 128, "height": 128 }
  },
  "source": { "dir": "...\sprite-packer\examples\input", "count": 7 }
}
```

## 3. Packed and trimmed

```powershell
uv run pack-sprites examples/input --layout packed --trim -o examples/out/packed.png
```

```
7 sprites packed into 773x123 (packed, 96% used)
written to examples\out\packed.png and examples\out\packed.json
```

| layout              | sheet   | used |
| ------------------- | ------- | ---- |
| `grid`              | 384x384 | 78%  |
| `packed` + `--trim` | 773x123 | 96%  |

147456 pixels against 95079, for the same seven frames. The character never
fills its 128x128 canvas, so `--trim` crops the transparent border off each
frame, and `packed` then shelves the odd sizes that come out against each other
instead of putting them back on a lattice.

Nothing lines up afterwards, so the atlas is the only way to find a frame — and
it records what was cropped away, which is what an engine needs to draw the
sprite as if it had never been trimmed:

```json
{
  "name": "frame_000005_t0.208s",
  "index": 0,
  "x": 0, "y": 0, "w": 109, "h": 123,
  "source": { "w": 128, "h": 128, "offset_x": 14, "offset_y": 2 }
}
```

`x/y/w/h` is the rectangle on the sheet. `source` is the frame it came from: a
128x128 canvas whose kept pixels started 14 across and 2 down.

Trimming a **grid** would save nothing here — the cells stay the size of the
source canvas, because frames drawn back at their original offsets are what keeps
an animation from jittering. `--trim` only pays off alongside `packed`.

## 4. One padded strip

```powershell
uv run pack-sprites examples/input -c 7 --padding 2 --pot -o examples/out/strip.png
```

```
7 sprites packed into 1024x128 (grid, 7x1 of 128x128 cells, 88% used)
written to examples\out\strip.png and examples\out\strip.json
```

Seven columns is one row, which is what `hframes` wants. The padding keeps a
neighbouring frame's edge pixels from bleeding in under bilinear filtering, and
`--pot` rounds 908 up to 1024 for hardware that still cares about powers of two.
The 12% unused is that rounding.
