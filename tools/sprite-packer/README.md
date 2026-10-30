# sprite-packer

Pack a folder of images into a sprite sheet. Point it at a directory, get back
one PNG plus a `.json` atlas recording where every frame landed and what it came
from.

The end of the chain that starts at `frame-extractor` — pull the frames out of a
capture, thin them to the unique ones with `frame-picker`, then pack those into
a sheet:

```powershell
uv run --project ../frame-extractor extract-frames run.mp4
uv run --project ../frame-picker pick-frames frames/run --unique
uv run pack-sprites picked/run
```

## Setup

```powershell
uv sync
```

Pillow is the only dependency.

## Usage

```powershell
uv run pack-sprites frames/run
```

Writes `sheets/run.png` and `sheets/run.json`. Some common variations:

```powershell
# A single horizontal strip, 2px between frames
uv run pack-sprites frames/run -c 12 --padding 2

# What would this look like? Writes nothing.
uv run pack-sprites frames/run --dry-run

# Icons of assorted sizes, packed tight and rounded to a power of two
uv run pack-sprites icons --layout packed --trim --pot -o out/icons.png
```

## Examples

[`examples/`](examples/README.md) works through the flags above against
`examples/input`, seven cutouts from the sample clip, and commits the sheet it
builds as `examples/result/fox.png`. `pwsh examples/run.ps1` or `bash examples/run.sh` runs the lot.

## Choosing a layout

`--layout` picks between two genuinely different arrangements.

**`grid` (the default) puts every frame on the same lattice.** Cells are the
size of the largest source image unless `--cell` says otherwise, and smaller
frames are centred in them. The sheet is then fully described by three numbers —
columns, rows, cell size — so an engine can slice it without reading the atlas
at all. This is what Godot's `AnimatedSprite2D`, Unity's grid slicer, and
`hframes`/`vframes` all expect.

**`packed` sorts frames tallest-first onto shelves**, wrapping at `--max-width`.
Nothing lines up, so the atlas is the only way to find a frame — but on
mismatched sizes it is dramatically smaller. One 64×64 icon plus eight 8×8 ones:

| layout   | sheet   | used by frames |
| -------- | ------- | -------------- |
| `grid`   | 192×192 | 12%            |
| `packed` | 128×64  | 56%            |

For animation frames, which are usually all one size, the grid wastes nothing
and you should keep it. For an atlas of odds and ends, use `packed`.

The summary line reports how much of the sheet the frames actually claim, and
says so when a grid is mostly empty cells.

## Trimming

`--trim` crops each frame's transparent border before packing, and the atlas
records the original size and the offset that was cropped away.

In grid mode the frames stay **registered**: each one is drawn back at the
offset it was cropped from, so a sprite that moves around inside its canvas
still animates smoothly. Trimming a grid therefore saves no space by itself —
the cells are still the size of the source canvas — it only shrinks what the
atlas claims per frame. `--trim --layout packed` is where it pays off:

|                   | sheet |
| ----------------- | ----- |
| grid              | 96×64 |
| grid + `--trim`   | 96×64 |
| packed + `--trim` | 48×8  |

(Six frames of an 8×8 dot wandering around a 32×32 canvas.)

Trimming judges emptiness by the alpha channel alone, so a transparent *white*
border is cropped and an opaque black one is kept.

## Frame order

Frames are laid out in **natural** order by default: `frame_2` comes before
`frame_10`, where plain lexicographic sorting would not. `--sort name` gives
that plain order, `--sort mtime` uses modification time, and `--sort none`
takes the directory as it comes.

## Pixel snap

An image model asked for pixel art paints blocks of about N x N screen pixels,
soft at the edges, with a few more colours than the art has. `--pixel-snap`
puts it back on its own grid: it finds N from where colour changes (edges in
pixel art fall on block boundaries, so their spacing repeats every N), then
takes each block's median colour, leaving its soft rim out, so a 1024x1024
frame painted in 8 px blocks comes out 128x128. `--pixel-snap 8` gives the
size instead of finding it; when none shows, the frames are left as they are
and a note says so. Alpha is made fully on or off.

`--colors N` reduces every frame to one shared palette of at most N colours,
without dithering, so the colours do not flicker from frame to frame; it works
without `--pixel-snap` too. `--keep-size` scales the snapped frames back up by
the block size, for a sheet at the old scale with clean square pixels.
Snapping comes before `--trim`, so the crop lands on whole new pixels. The
atlas records what was done under `pixel_snap`: the block size, whether it was
found, the sizes before and after, and the palette.

## Engine exports

The atlas is this tool's own format. `--export` also writes what an engine
loads directly, beside the sheet, describing the sheet's animations:

| `--export` | file                    | what it is                                                      |
| ---------- | ----------------------- | --------------------------------------------------------------- |
| `godot`    | `<sheet>.tres`          | a Godot 4 `SpriteFrames`: `AtlasTexture` regions of the sheet   |
| `aseprite` | `<sheet>.aseprite.json` | Aseprite's JSON export (array form), a frame tag per animation  |
| `unity`    | `<sheet>.png.meta`      | Unity's importer settings: a multiple-sprite sheet, rects named |

Repeat the flag for several. Without `--animations`, the files describe one
animation over every frame: `--animation` names it (default: the sheet's name),
`--fps` sets its rate (default 12) and `--no-loop` plays it once.

`--animations FILE` gives the sheet any number of named animations instead, a
JSON list of `{name, frames, durations, loop}`: frames are indices into the
sheet in packing order (repeats allowed), durations are milliseconds per played
frame, and loop counts plays (`0` is forever). Godot gets an entry per
animation, playing at the speed of its most common frame; Aseprite a frame tag
per animation over its own played frames.

A trimmed frame stays registered in each export: Godot pads it back out with
the atlas texture's margin, Aseprite records `spriteSourceSize`, and Unity's
pivot sits where the untrimmed frame's centre was. The Godot file names the
sheet by a path relative to itself, so keep the two together. The Unity
`.meta` carries only the slicing (point filtering, no mipmaps); Unity fills in
the rest of its importer settings the first time it imports the sheet, and its
GUID is derived from the sheet's name, so writing it again keeps references.

## Options

| flag            | default               |                                                      |
| --------------- | --------------------- | ---------------------------------------------------- |
| `input`         | —                     | folder of images                                     |
| `-o, --output`  | `sheets/<folder>.png` | output sheet                                         |
| `--layout`      | `grid`                | `grid` or `packed`                                   |
| `-c, --columns` | near-square           | grid columns                                         |
| `-r, --rows`    | derived               | grid rows                                            |
| `--cell`        | largest image         | force cell size, as `WxH`                            |
| `-p, --padding` | `0`                   | gap between sprites                                  |
| `-m, --margin`  | `0`                   | border around the sheet                              |
| `--trim`        | off                   | crop transparent borders                             |
| `--max-width`   | `2048`                | wrap width, packed layout                            |
| `--pot`         | off                   | round the sheet up to a power of two                 |
| `--square`      | off                   | make the sheet square                                |
| `--background`  | transparent           | `none`, `#rrggbb[aa]`, a colour name, or `r,g,b[,a]` |
| `--sort`        | `natural`             | `natural`, `name`, `mtime`, `none`                   |
| `--recursive`   | off                   | include subfolders                                   |
| `--atlas`       | `<sheet>.json`        | atlas path                                           |
| `--no-atlas`    | off                   | write the sheet only                                 |
| `--pixel-snap`  | off                   | snap pixel art to its grid; `N` gives the block size |
| `--colors`      | all                   | share one palette of at most N colours               |
| `--keep-size`   | off                   | scale snapped frames back up to their old size       |
| `--export`      | none                  | `godot`, `aseprite`, `unity`; repeat for several     |
| `--animation`   | the sheet's name      | the exported animation's name                        |
| `--fps`         | `12`                  | the exported animation's frame rate                  |
| `--no-loop`     | off                   | the exported animation plays once                    |
| `--animations`  | none                  | a JSON file of the sheet's named animations          |
| `--dry-run`     | off                   | report the sheet, write nothing                      |
| `--force`       | off                   | overwrite an existing sheet                          |
| `-q, --quiet`   | off                   | no progress or summary output                        |

## Output

```
sheets/
  run.png
  run.json
```

```json
{
  "sheet": {
    "file": "run.png",
    "width": 384, "height": 256,
    "layout": "grid",
    "columns": 4, "rows": 4,
    "cell": { "width": 96, "height": 64 }
  },
  "source": { "dir": "J:\\...\\frames\\run", "count": 16 },
  "occupancy": 1.0,
  "frames": [
    {
      "name": "frame_1", "file": "frame_1.png", "index": 0,
      "x": 0, "y": 0, "w": 96, "h": 64,
      "source": { "w": 96, "h": 64, "offset_x": 0, "offset_y": 0 }
    }
  ]
}
```

`x/y/w/h` is the rectangle on the sheet. `source` is the image it came from:
its full size, and where the kept pixels sat inside it. Without `--trim` those
are always the whole image; with it, they are what an engine needs to place the
sprite as if it had never been cropped.

With `--export`, the atlas also lists what was written beside it, and with
`--export` or `--animations` the animations the sheet carries:

```json
"exports": [{ "engine": "godot", "file": "run.tres" }],
"animations": [{ "name": "run", "frames": [0, 1, 2, 1], "durations": [83, 83, 83, 83], "loop": 0 }]
```

## As a library

```python
from sprite_packer import compose, find_images, load, pack

sources = [load(p, trim=True) for p in find_images("frames/run")]
layout = pack(sources, mode="packed", max_width=1024)
compose(sources, layout).save("sheet.png")

for box in layout.boxes:
    print(box.index, box.x, box.y, box.width, box.height)
```

`write_sheet(..., pixel_size="auto", colors=16)` snaps while packing;
`snap_frames(images)` does it to a list of images and says what it found, and
`detect_grid(image)` only looks.

`write_sheet(..., animations=[...])` keeps named animations in the atlas;
`set_animations("sheet.json", [...])` replaces them on a sheet already written
and writes the exports it lists again, and `check_animations` says what is
wrong with a list. `write_sheet(..., exports=["godot"], fps=10)` writes the exports with the
sheet; `write_exports(atlas, "sheet.png", ["aseprite"])` writes them later from
an atlas already on disk, and `godot_sprite_frames`, `aseprite_json` and
`unity_meta` return the text without writing anything.

A whole 2D level goes to Godot 4.3+ as text too, from plain dicts (nothing is read or written):
`godot_tileset("res://tiles/woods.png", (16, 16), (6, 4), solid=[[0, 0]])` is a `TileSet` of one
atlas, the `solid` tiles with a square collision shape (`one_way=True`: stood on from above only); `godot_level_scene({...})` is a `.tscn` of
`Parallax2D` layers (back to front), `TileMapLayer`s, `AnimatedSprite2D`s (each with a SpriteFrames
`.tres` above), `Marker2D`s and a `Camera2D` held inside the level. `tile_map_data(cells)` is the
bytes a `TileMapLayer` keeps its cells in; the module's docstring has the dict's shape.

`write_sheet(..., paths=[...])` packs those files, in that order, in place of the folder's: idle
and run from two folders on one sheet.

`mirror_frames("sheet.json", [(3, "h"), (4, "h")])` puts mirrored copies of frames 3 and 4
(`h` left-right, `v` up-down) on a sheet already written, in rows under the packed frames, each
atlas entry saying `mirror_of` and `flip`; the atlas's `mirrored` maps `"3~h"` to the copy's
index. Asked again it takes the old copies off first, and the packed frames keep their indices
(`packed_count(atlas)` counts them). An animation that plays the copies is a run to the left
from a run to the right, for an engine that cannot flip a frame.

`write_sheet(..., frame_data={"walk_0": {...}})` keeps whatever you hand it for a frame (its file stem)
in the atlas, under that frame's `data`: pivots, hit boxes, anything an engine loader wants.

`grid_layout` and `shelf_layout` take plain `Sprite(width, height, ...)` records
and return rectangles, so a different source of images — or a different notion
of what to pack — needs none of the file handling above.

## Tests

```powershell
uv run pytest
```

The suite covers the packing geometry directly, then runs the packer end to end
over folders of generated PNGs and checks the pixels land where the atlas says.
