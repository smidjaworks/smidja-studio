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

Its dependencies are Pillow, numpy (for recolour) and the export adapters it writes engine
files with (`export-model`, `export-godot`, `export-unity`, `export-aseprite`, `export-tiled`).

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
and a note says so. Alpha is made fully on or off. The set shares one grid: a
sprite painted a screen pixel off from one frame to the next, less than half a
block, lands on the same art pixels in both.

`--colors N` reduces every frame to one shared palette of at most N colours,
without dithering, so the colours do not flicker from frame to frame; it works
without `--pixel-snap` too. `--keep-size` scales the snapped frames back up by
the block size, for a sheet at the old scale with clean square pixels.
Snapping comes before `--trim`, so the crop lands on whole new pixels. The
atlas records what was done under `pixel_snap`: the block size, whether it was
found, the sizes before and after, and the palette.

## Recolour

A second command, `recolour-sprites`, makes a copy of a folder of frames in other colours:
the same character with a blue robe.

```powershell
# What colour groups does the set have? JSON on stdout, a summary on stderr. Writes nothing.
uv run recolour-sprites cutouts/fox --groups

# A recoloured copy, by a look
uv run recolour-sprites cutouts/fox --look blue-robe.json -o cutouts/fox-blue
```

A sprite's robe is not one colour but a ramp of them, dark to light. `--groups` reads every
opaque pixel of the folder as one set and gathers its colours twice. First into **shades**:
every colour when the set has at most 64 (pixel art), else the centres of a k-means in OKLab
over its colours (at most 32; a set with more than 4096 colours is counted at 5 bits a channel
first). The k-means starts from the same colours every time, so the same folder gives the same
groups. Then the shades into **groups** by hue: the vivid ones (OKLCh chroma 0.08 and up) in
runs where neighbours are within 12 degrees and a run spans at most 45, each duller shade with
the run it is nearest to; shades with next to no chroma are the blacks, the greys and the
whites. At most 12 groups are found: the smallest are folded into their nearest. Groups are
`g1`, `g2`, ... most pixels first, each with a `tone` (`red`, `brown`, `grey`, ...), its
shades dark to light with their pixel counts, and the shade that stands for it.

**A pixel belongs to the group of the shade nearest to its colour** in OKLab (the first in the
table's order when two are as near). The table alone decides it, so a look can be laid on other
frames of the same character, and anything holding the table can draw a preview.

A **look** is a JSON file saying what happens to which group:

```json
{ "groups": { "g1": { "hue": -120 }, "g6": { "target": "#7fd4ff" } } }
```

| key          |                                                                                  |
| ------------ | -------------------------------------------------------------------------------- |
| `hue`        | degrees the group's hue turns, -180 to 180                                       |
| `saturation` | a factor on its chroma, 0 to 4; 1 leaves it                                      |
| `lightness`  | a shift, -100 to 100 (percent of the way from black to white)                    |
| `target`     | `#rrggbb`: the group takes this colour's hue and chroma, each shade its own step |
| `flat`       | with `target`: one flat colour instead, the shading gone                         |

The move is made in OKLCh, so a hue turn leaves every shade's lightness where it was and the
shading stays. With a `target`, the shade standing for the group lands on the target itself
and the others keep their distance from it in lightness; the sliders, when given too, come
after. A group the look does not name is byte for byte what it was, wholly see-through pixels
are never read or written, and alpha is never touched. The look may carry the `table` its ids
come from (what `--groups` printed, perhaps with groups joined or split by hand); without one
the groups are found in the folder again.

The copy is a PNG per image under the name it had, with a `manifest.json` beside them: the
folder read (as a path from the copy), the table, the look, and how many pixels changed in
each file.

A folder that is not empty is refused without `--force`. With it, the frames an earlier run left there
(those its `manifest.json` lists) are replaced by the new ones once these are written, so a shorter
run does not leave the longer one's between them. Any other file stays, and a
note counts the pictures no manifest says this command wrote, as a run that was stopped leaves them.
The summary, and `--dry-run`, say how many files of the last run go. Refused with `--force` too: the
folder the frames are read from, or one inside it with `--recursive`, and a folder whose
`manifest.json` is another command's.

| flag           | default                  |                                                       |
| -------------- | ------------------------ | ----------------------------------------------------- |
| `input`        | —                        | folder of frames                                      |
| `-o, --output` | `recoloured/<folder>`    | folder for the recoloured copy                        |
| `--groups`     | —                        | print the colour groups as JSON, write nothing        |
| `--look`       | —                        | a look file; writes the copy (this or `--groups`)     |
| `--sort`       | `natural`                | `natural`, `name`, `mtime`, `none`                    |
| `--recursive`  | off                      | include subfolders                                    |
| `--dry-run`    | off                      | count what the look would change, write nothing       |
| `--force`      | off                      | write to a non-empty folder, replacing the last run   |
| `-q, --quiet`  | off                      | no progress or summary output                         |

## Tilesets for Tiled

A third command, `tiled-set`, writes what a game's levels are laid out with in
[Tiled](https://www.mapeditor.org/) (1.10 and later): tilesets as files of their own, and the
types of a project.

```powershell
uv run tiled-set levels/tiled_set.json            # beside the list
uv run tiled-set levels/tiled_set.json --dry-run  # what would be new, and what would go
uv run tiled-set levels/tiled_set.json --force    # after a change: written over, ids kept
```

The list is one JSON file the game keeps. Its paths are read from where it lies:

```json
{
  "tilesets": [
    { "name": "grounds", "tile": [60, 60],
      "tiles": [
        { "name": "pass",  "picture": "../art/ground/pass.png",  "at": [0, 840], "collision": "solid" },
        { "name": "ledge", "picture": "../art/ground/ledge.png", "at": [60, 0],  "collision": "one_way" } ] },
    { "name": "things", "align": "bottom",
      "pictures": [
        { "picture": "../art/chest.png", "class": "chest" },
        { "picture": "../art/wolf.png", "rect": [0, 0, 160, 110], "class": "wolf", "properties": { "left": 300 } },
        { "folder": "../art/snow", "class": "loose" } ] }
  ],
  "project": "dungeons",
  "enums": [ { "name": "rope_side", "values": ["left", "straight", "right"] } ],
  "types": [
    { "name": "wolf", "color": "#6fb8ff", "fields": { "left": 300, "right": 300 } },
    { "name": "rope", "fields": { "side": { "type": "rope_side", "value": "right" } } }
  ]
}
```

A tileset has one of two kinds of tiles:

- **`tiles`** are cut out of pictures at `at` (x, y), each one `tile` large, and laid side by side
  into `<name>.png`, tile 0 the first from the left; `<name>.tsj` names it. A tile's class is its
  `name`. `collision` (`solid`, `one_way`, or left out) marks it as `export_tiled` marks a level's
  solid tiles: bools of that name and a box.
- **`pictures`** are tiles where they lie, never copied: a `picture`, a `rect` (x, y, width, height)
  of one, or every picture directly in a `folder`, in natural order. A picture named by an entry of
  its own wins over a folder that holds it; the same picture and rect twice is refused. `class` and
  `properties` go on each.

`places` may stand at a tile, a picture, a folder or a type: a list of words saying where in the game
it belongs, `"places": ["snow_pass", "ice_cave"]`. It is for a level editor that reads the same list
and offers only what fits. The command checks that it is a list of texts and writes it nowhere, as
Tiled has nothing to keep it in.

`align` is where a tile stands on an object's point, in Tiled's words (`bottom`, `topleft`, ...).

`enums` and `types` go into `<project>.tiled-project`; all three may be left out. A value gives its
type (`true`, `3`, `3.0`, `"x"`), or `{"type": T, "value": V}` says it: `bool`, `int`, `float`,
`string`, `color` (`#rrggbb`, or Tiled's `#aarrggbb`), `file`, `object`, or an enum of the list. A
tile's property named like a field of its class is written with that field's type.

Pictures that are tiles where they lie are of the kinds Tiled is sure to read (`export_tiled.PICTURES`:
png, jpg, bmp); what is cut into a strip may be of any kind. A `file` is a path like every other here:
read from where the list lies, and written as the output folder sees it.

**Ids hold.** A map points at a tile by its id, and an id once given never means another tile. The
tileset keeps every id it ever gave, by the tile's name, in its property `tile_ids`, which Tiled
leaves alone. That alone says which tile is which, never the class, which can be typed over in Tiled.
So when the command runs again:

- a tile still in the list keeps its id: a ground is known by its name, a picture by its path and
  rect. Renamed or moved, it is a new tile;
- a new tile gets an id no tile ever had, wherever it stands in the list;
- a ground taken away leaves its place in the strip empty, and the summary names what went. Put back
  into the list, a tile has its old id again;
- a picture added to the tileset in Tiled keeps its id when the list names it, and goes otherwise.
  Tiled may have given it the id of one that was taken away: that is refused, with both named.

A tileset none of whose pictures is in the list any more is refused: that is a folder that was moved,
and every tile would get a new id. Put the new path for the old one everywhere in the `.tsj`,
`tile_ids` too, and the ids hold.

**What was set in Tiled stays** where the list says nothing of it: terrain sets, animations,
probabilities, shapes, a class, properties, `align`, what a type may be used on, other types, folders
and commands of the project. So does what the list says no longer: take it out in Tiled. Only the
marks and the box of a `collision` go with it, when they are just as they were written. Where the
list says something else it wins, and the summary (`replaced` in `--json`) names what it replaced, with
`--dry-run` before it happens. The fields of a type the list gives fields to, and the values of its
enums, are the list's whole. Terrains and animations lose the tiles that are gone, and that is said
too. With nothing to change, nothing is written; line ends alone are no change.

**`--force` writes over this command's own files only:** a tileset that has its `tile_ids`, the strip
that tileset names, and the project, into which the types are laid. Any other file in the way is
refused, with `--force` too: move it away, or give the tileset another name. Refused as well are a
tileset or a project that cannot be read, since its ids or the rest of it would be lost, and a strip
that would land on a picture the list reads or in a `folder` it takes. With anything wrong in the
list nothing is written, and every problem is said with its place. Two runs into one folder at once
are not kept apart: the last one wins, so do not start them together.

| flag              | default           |                                                                |
| ----------------- | ----------------- | -------------------------------------------------------------- |
| `input`           | —                 | the list, a JSON file                                          |
| `-o, --output`    | the list's folder | folder to write into                                           |
| `--this-computer` | off               | refuse a list naming a path on another computer (`//host/...`) |
| `--json`          | off               | print what was made as JSON                                    |
| `--dry-run`       | off               | say what would be written, write nothing                       |
| `--force`         | off               | write over this command's own files; tiles keep their ids      |
| `-q, --quiet`     | off               | no summary                                                     |

Terrain sets, object templates and reading a map back are not here
([next steps](../../docs/next-steps.md), PG1 and PG2).

## Engine exports

The atlas is this tool's own format. `--export` also writes what an engine
loads directly, beside the sheet, describing the sheet's animations. The
writers are the export adapters (`libs/export-godot`, `libs/export-aseprite`,
`libs/export-unity`, over `libs/export-model`), which read nothing but the
atlas; `ADAPTERS` is the ones this tool offers:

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

## Anchors

A folder may hold `anchors.json` beside its frames: for each frame (named by its file stem) a
`pivot` (where the engine places the sprite, normally between the feet), a `hurtbox` (where it can
be hit), a `hitbox` (where it hits) and named `points` (a hand, a muzzle). asset-workbench's edit
stage writes it; it can as well be written by hand:

```json
{
  "version": 1,
  "points": ["hand"],
  "frames": {
    "walk_0": {
      "pivot": [16, 44],
      "hurtbox": [8, 10, 16, 34],
      "hitbox": { "shape": "polygon", "points": [[20, 12], [30, 14], [28, 24]] },
      "points": { "hand": [22, 20] }
    }
  }
}
```

A box is `[x, y, w, h]`, or `{"shape": "ellipse" | "capsule", "box": [x, y, w, h]}`, or
`{"shape": "polygon", "points": [...]}` with 3 to 64 corners that do not cross. Everything is in the
frame's own pixels, before any trim.

When the folder has one, the atlas carries each frame's anchors under its `data`. Every frame gets a
pivot: an unmarked frame takes the first marked frame's anchors when the two are the same size, and
otherwise (or in a set with no marks at all) pivots at its bottom centre. The file is checked as the
edit stage checks it: a mark that does not fit its frame, or a file that is not JSON, stops the pack
(exit 1); marks for a frame not in the folder are left out. `--no-anchors` leaves the file out.
Pixel snap leaves it out too, with a note, because it resizes the frames the numbers sit on;
`--colors` on its own resizes nothing and keeps it.
`--recursive` is refused while the file is carried, since subfolders can repeat a frame's name.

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
| `--no-anchors`  | off                   | leave the folder's `anchors.json` out of the atlas   |
| `--pixel-snap`  | off                   | snap pixel art to its grid; `N` gives the block size |
| `--colors`      | all                   | share one palette of at most N colours               |
| `--keep-size`   | off                   | scale snapped frames back up to their old size       |
| `--export`      | none                  | `godot`, `aseprite`, `unity`; repeat for several     |
| `--animation`   | the sheet's name      | the exported animation's name                        |
| `--fps`         | `12`                  | the exported animation's frame rate                  |
| `--no-loop`     | off                   | the exported animation plays once                    |
| `--animations`  | none                  | a JSON file of the sheet's named animations          |
| `--dry-run`     | off                   | report the sheet, write nothing                      |
| `--force`       | off                   | overwrite an existing sheet, atlas or engine file    |
| `-q, --quiet`   | off                   | no progress or summary output                        |

## Output

A sheet that is one of the images it is packed from (written into their folder, then packed again) is
refused, `--force` or not.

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
  "source": { "dir": "../frames/run", "count": 16 },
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

`source.dir` names the folder the frames came from as a path from the atlas's
own folder, so it names no drive or home folder (it is absolute only when the
two are on different drives).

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
an atlas already on disk, and `render_export(atlas, "godot")` returns the text without
writing anything.

A whole 2D level (a `.tscn` and its `TileSet`s) is not this tool's: it is the Godot adapter's,
`libs/export-godot` (`level_scene`, `tileset`, `tile_map_data`).

`write_sheet(..., paths=[...])` packs those files, in that order, in place of the folder's: idle
and run from two folders on one sheet.

`sprite_packer.mirror.mirror_frames("sheet.json", [(3, "h"), (4, "h")])` puts mirrored copies of frames 3 and 4
(`h` left-right, `v` up-down) on a sheet already written, in rows under the packed frames, each
atlas entry saying `mirror_of` and `flip`; the atlas's `mirrored` maps `"3~h"` to the copy's
index. Asked again it takes the old copies off first, and the packed frames keep their indices
(`packed_count(atlas)` counts them). An animation that plays the copies is a run to the left
from a run to the right, for an engine that cannot flip a frame.

`write_sheet(..., frame_data={"walk_0": {...}})` keeps whatever you hand it for a frame (its file stem)
in the atlas, under that frame's `data`: pivots, hit boxes, anything an engine loader wants.
`write_sheet(..., anchors=True)` fills it from the folder's `anchors.json`. `sprite_packer.anchors`
is the file itself: `read` (forgiving: an unreadable file is no anchors), `write`, `clean` (checks a
document against the frames' sizes and raises an `AnchorError`, a `ValueError` with a `code`,
`template` and `params`), `load` (the file read and `clean`ed, as packing reads it), `frame_data` and `moved` (the marks
following frames that were cut and scaled: per stem a move `(sx, sy, dx, dy)`, a point at x landing
at x·sx + dx; a mark the new frame cuts off goes, a pivot is kept inside).

`find_groups(images)` answers a set's colour groups (a `GroupTable`), `recolour(images, table,
look)` the frames with the look's groups moved and `recolour_image` one of them; `assign(colours,
table)` says which group each colour is in, `check_table` and `check_look` read either from JSON
(a table joined or split by hand comes back with its shades ordered and its counts added up),
and `folder_groups` / `recolour_folder` are the command's two halves.

`read_tiled_list("tiled_set.json")` checks a list for Tiled whole (a `ListError` holds every one of its
`problems`), `plan_tiled_set(listed, output)` works out the files and writes nothing, and
`write_tiled_set(plan)` writes what differs. The files' format is `libs/export-tiled`'s.

`sprite_packer.parsing` reads `--cell` and `--background` for a caller of its own: `parse_cell("64x64")`
and `parse_color("#202030")` (None for `none`, `transparent` or nothing), refusing with a
`ParseError`, a `ValueError` with a `code`, `template` and `params` like `AnchorError`.

`grid_layout` and `shelf_layout` take plain `Sprite(width, height, ...)` records
and return rectangles, so a different source of images — or a different notion
of what to pack — needs none of the file handling above.

## Tests

```powershell
uv run pytest
```

The suite covers the packing geometry directly, then runs the packer end to end
over folders of generated PNGs and checks the pixels land where the atlas says.
