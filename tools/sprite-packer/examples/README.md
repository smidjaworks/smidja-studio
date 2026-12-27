# sprite-packer examples

`input/` holds the seven cutouts `remove-background` produced from
a short clip of a character: 128x128 RGBA, the character keyed off its white
background, each frame still on its full canvas.

`result/fox.png` and `result/fox.json` are example 2's output, committed so the
sheet can be looked at without running anything; `result/fox-blue.png` is the
first frame of example 9.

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
  "source": { "dir": "../input", "count": 7 }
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

## 5. What an engine loads

```powershell
uv run pack-sprites examples/input -o examples/out/fox-walk.png --export godot --export aseprite --export unity --animation walk --fps 10
```

```
7 sprites packed into 384x384 (grid, 3x3 of 128x128 cells, 78% used)
written to examples\out\fox-walk.png and examples\out\fox-walk.json
godot: wrote examples\out\fox-walk.tres
aseprite: wrote examples\out\fox-walk.aseprite.json
unity: wrote examples\out\fox-walk.png.meta
```

Each file describes the same seven rectangles in its engine's own terms, as one
animation called `walk` at 10 fps. Dropped beside the sheet in a Godot project,
`fox-walk.tres` is a `SpriteFrames` an `AnimatedSprite2D` plays as it is:

```
[ext_resource type="Texture2D" path="fox-walk.png" id="1"]

[sub_resource type="AtlasTexture" id="AtlasTexture_0"]
atlas = ExtResource("1")
region = Rect2(0, 0, 128, 128)
```

The sheet is named by a path relative to the `.tres`, so the two travel
together. `fox-walk.aseprite.json` is Aseprite's own export format, which most
engine loaders read, and `fox-walk.png.meta` makes Unity import the sheet as
seven named sprites.

## 6. One sheet, three named animations

A sheet usually carries more than one animation. `fox-animations.json` names three, each a list of
the sheet's frames (in packing order, repeats allowed), milliseconds per played frame, and how many
times it plays (`0` is forever):

```json
[
  { "name": "idle", "frames": [0, 1, 2], "durations": [125, 125, 125], "loop": 0 },
  { "name": "run", "frames": [3, 4, 5, 4], "durations": [80, 80, 120, 80], "loop": 0 },
  { "name": "hurt", "frames": [6], "durations": [300], "loop": 1 }
]
```

```powershell
uv run pack-sprites examples/input -o examples/out/fox-anims.png --export godot --export aseprite --animations examples/fox-animations.json
```

```
7 sprites packed into 384x384 (grid, 3x3 of 128x128 cells, 78% used)
written to examples\out\fox-anims.png and examples\out\fox-anims.json
godot: wrote examples\out\fox-anims.tres
aseprite: wrote examples\out\fox-anims.aseprite.json
animations: idle (3), run (4), hurt (1)
```

The atlas keeps them under `animations`, and both exports carry all three. In `fox-anims.tres`, `run`
plays at the speed of its most common frame and its longer third frame lasts one and a half of them:

```
"duration": 1.5,
"texture": SubResource("AtlasTexture_5")
}, {
"duration": 1.0,
"texture": SubResource("AtlasTexture_4")
}],
"loop": true,
"name": &"run",
"speed": 12.5
```

In `fox-anims.aseprite.json` each animation is a frame tag over its own played frames.

## 7. The colour groups of the set

`recolour-sprites` is this project's second command. `--groups` reads the seven frames as one set
and prints its colour groups as JSON; `-q` leaves only the JSON:

```powershell
uv run recolour-sprites examples/input --groups -q
```

```json
{
  "version": 1,
  "groups": [
    {
      "id": "g1",
      "tone": "red",
      "colour": "#871516",
      "count": 35056,
      "shades": [
        {
          "colour": "#2c1417",
          "count": 3170
        },
```

and so on: every group's shades dark to light with their pixel counts, then what they were found in
(`"frames": 7, "pixels": 58081, "colours": 3545, "considered": 3545, "reduced": true, "merged": 0`).

## 8. The same, as a summary

The summary goes to stderr, so the JSON can be piped to a file and the groups still read:

```powershell
uv run recolour-sprites examples/input --groups > $null
```

```
9 groups in 7 frames (3545 colours, 58081 opaque pixels)
  g1  red     #871516  13 shades, 35056 px
  g2  black   #140707  3 shades, 10697 px
  g3  grey    #afa19c  6 shades, 5409 px
  g4  orange  #f8d6b3  3 shades, 4937 px
  g5  white   #fceee6  1 shade, 1452 px
  g6  orange  #f0bc66  1 shade, 312 px
  g7  yellow  #fae149  1 shade, 183 px
  g8  purple  #a69cc6  3 shades, 27 px
  g9  teal    #94d8c6  1 shade, 8 px
note: more colours than are read one by one; they were counted at 5 bits a
      channel (3545) and the 3545 commonest gathered into shades.
```

The sample is a downscaled render, so it has thousands of colours where pixel art has a dozen; the
note says how they were read. `g1` is the hair, the tail and the robe, `g4` the skin, `g6` the gold.

## 9. A recoloured copy

`fox-look.json` says what happens to which group: the reds turn 120 degrees back round the wheel,
to blue, and the gold goes to an ice blue, each shade keeping its step in lightness:

```json
{
  "groups": {
    "g1": { "hue": -120 },
    "g6": { "target": "#7fd4ff" }
  }
}
```

```powershell
uv run recolour-sprites examples/input --look examples/fox-look.json -o examples/out/fox-blue
```

```
7 frames recoloured (g1, g6): 35689 pixels changed in 7 of them
written to examples\out\fox-blue
```

`result/fox-blue.png` is the first of the seven. The skin, the blacks and the greys are byte for
byte what they were, and so is every pixel's alpha. `examples/out/fox-blue/manifest.json` records
the folder read, the groups, the look and how many pixels changed in each file.

## 10. A marked set

A folder can carry `anchors.json` beside its frames: where each frame stands (its pivot), where it
can be hit and where it hits, and named points such as a hand. asset-workbench's edit stage writes
it; `fox-anchors.json` is one written by hand, marking two of the seven frames. Copied in beside
the frames as `anchors.json`:

```powershell
New-Item -ItemType Directory -Force examples/out/marked | Out-Null
Copy-Item examples/input/*.png examples/out/marked/
Copy-Item examples/fox-anchors.json examples/out/marked/anchors.json
uv run pack-sprites examples/out/marked -o examples/out/fox-marked.png
```

```
7 sprites packed into 384x384 (grid, 3x3 of 128x128 cells, 78% used)
written to examples\out\fox-marked.png and examples\out\fox-marked.json
anchors: carried from anchors.json, a pivot on every frame
```

Every frame in the atlas gets a `data`. The two marked frames carry their own; the five unmarked
ones take the first marked frame's, so `frame_000018_t0.750s` has `frame_000005_t0.208s`'s marks:

```json
"data": {
  "pivot": [66, 124],
  "hurtbox": { "shape": "capsule", "box": [40, 20, 52, 104] },
  "points": { "hand": [96, 70] }
}
```

The numbers are in the frame's own pixels, before any `--trim`, so `source.offset_x`/`offset_y`
place them on a trimmed frame. `--no-anchors` leaves the file out, and so does pixel snap, which
resizes the frames the marks sit on.

## 11. Tilesets for Tiled

`fox-tiled.json` lists two tilesets and a project. The sample has no ground drawn, so the tiles of
`grounds` are two pieces of the fox's sheet; `foxes` takes every frame of `input` where it lies, the
first of them with a property of its own:

```json
{ "picture": "input/frame_000005_t0.208s.png", "class": "fox", "properties": { "looks": "left" } },
{ "folder": "input", "class": "fox" }
```

```powershell
uv run tiled-set examples/fox-tiled.json -o examples/out/tiled
```

```
grounds.tsj: 2 tiles, all new
foxes.tsj: 7 tiles, all new
fox.tiled-project: 1 enum, 1 type
written to examples\out\tiled: grounds.png, grounds.tsj, foxes.tsj, fox.tiled-project
```

Seven foxes and not eight: the frame that is named wins over the folder that holds it. Run again with
`--force` after a change to the list, every tile still in it keeps its id. The same list again:

```
grounds.tsj: 2 tiles
foxes.tsj: 7 tiles
fox.tiled-project: 1 enum, 1 type
nothing changed in examples\out\tiled
```
