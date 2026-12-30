# sprite-packer

sprite-packer lays a folder of pictures onto one picture, a *sprite sheet*, which is how game engines like to load the frames of an animation or a set of icons. Beside the sheet it writes an *atlas*: a JSON file that records where on the sheet every frame landed and which file it came from. It can also write the files Godot, Aseprite and Unity read directly.

It is the end of the sprite chain. [`frame-extractor`](tool-frame-extractor.md) takes the frames out of a video, [`frame-picker`](tool-frame-picker.md) keeps the ones that differ, [`background-remover`](tool-background-remover.md) cuts them off their background, [`frame-sizer`](tool-frame-sizer.md) brings them to one height when they drift, and sprite-packer packs them into a sheet. [`animation-builder`](tool-animation-builder.md) can then play a sheet back as a GIF.

The same project has two more commands. `recolour-sprites` makes a copy of a set of frames in other colours, and `tiled-set` writes tilesets for the level editor Tiled. Both are described at the end of this page.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/sprite-packer
uv sync
```

Then run the commands below from that folder.

## A first run

`--dry-run` works out the sheet without writing it, which answers the usual first question: how big will it be? Here it is on the seven sample cutouts that come with the tool:

```
uv run pack-sprites examples/input --dry-run
```

```
7 sprites packed into 384x384 (grid, 3x3 of 128x128 cells, 78% used)
dry run: nothing written
```

Seven frames went into a grid of three by three, so two cells are empty and 78% of the sheet is used.

To write the sheet, give your folder:

```
uv run pack-sprites frames/run
```

This writes `sheets/run.png` and its atlas `sheets/run.json`, named after the folder. `-o` names another file.

## Choosing a layout

`--layout` picks between two arrangements.

**`grid`**, the default, gives every frame a cell of the same size. Cells are as large as the largest picture unless `--cell` says otherwise, and smaller pictures are centred in theirs. Such a sheet is fully described by three numbers (columns, rows and cell size), so an engine can cut it up without reading the atlas at all. This is what the usual animation players in Godot and Unity expect. Use it for animation frames, which are normally all one size.

**`packed`** sorts the pictures tallest first and sets them on shelves, starting a new shelf when the sheet reaches `--max-width`. Nothing lines up, so the atlas is the only way to find a frame, but when the sizes differ the sheet is much smaller. Use it for icons and odds and ends.

For a grid you can set the shape. `-c` gives the number of columns (the default is a nearly square sheet), so `-c 12` on twelve frames makes a single strip:

```
uv run pack-sprites frames/run -c 12 --padding 2
```

`--padding` leaves a gap between frames. A small gap keeps one frame's edge from showing in its neighbour when the engine smooths the picture. `--margin` adds a border around the whole sheet. `--pot` rounds the sheet up to a power of two (256, 512, 1024...) for hardware that needs it, and `--square` makes it square.

## Trimming

`--trim` crops the transparent border off every frame before packing. The atlas records each frame's original size and how much was cropped from its left and top, which is what an engine needs to draw the sprite as if it had never been cropped.

With `packed` this saves real space. The seven sample frames take 384x384 as a grid and 773x123 packed and trimmed:

```
uv run pack-sprites examples/input --layout packed --trim -o examples/out/packed.png
```

```
7 sprites packed into 773x123 (packed, 96% used)
written to examples\out\packed.png and examples\out\packed.json
```

With `grid`, trimming does not make the sheet smaller. Each frame is drawn back at the place it was cropped from, so a character that moves about inside its canvas still animates smoothly, and the cells stay the size of the original canvas.

Only transparency counts as empty. A transparent border is cropped whatever colour hides in it; an opaque black one is kept.

## Pixel art from an image generator

An image generator asked for pixel art paints each art pixel as a block of several screen pixels, with soft edges and a few more colours than the art really has. `--pixel-snap` puts such a picture back on its own grid. It finds the block size and shrinks every block to a single pixel of the block's main colour, so a 1024x1024 frame painted in 8-pixel blocks comes out 128x128. `--pixel-snap 8` gives the block size yourself. When no grid can be found, the frames are left as they are and a note says so.

`--colors N` reduces all frames to one shared palette of at most N colours, so the colours do not flicker from frame to frame. It works without `--pixel-snap` too. `--keep-size` scales the snapped frames back up to their old size, for a sheet at the original scale with clean square pixels.

## Files for a game engine

The atlas is this tool's own format. `--export` also writes a file your engine loads directly, beside the sheet. Repeat the flag for several engines.

| `--export` | File                    | What it is                                                     |
| ---------- | ----------------------- | -------------------------------------------------------------- |
| `godot`    | `<sheet>.tres`          | a Godot 4 SpriteFrames resource, ready for an AnimatedSprite2D |
| `aseprite` | `<sheet>.aseprite.json` | Aseprite's JSON export format, a tag per animation             |
| `unity`    | `<sheet>.png.meta`      | Unity import settings that slice the sheet into named sprites  |

```
uv run pack-sprites cutouts/run --export godot --export aseprite
```

Unless you say more, the export describes one animation that plays every frame. `--animation` names it (it takes the sheet's name otherwise), `--fps` sets its speed (12 frames a second by default) and `--no-loop` makes it play once.

A sheet often holds several animations, such as idle, run and hurt. Describe them in a JSON file and pass it with `--animations`. Each entry names the animation, lists the frames it plays (numbered from 0 in the order they were packed, and a frame may appear more than once), gives the time of each played frame in milliseconds, and says how many times it plays, where 0 means forever:

```json
[
  { "name": "idle", "frames": [0, 1, 2], "durations": [125, 125, 125], "loop": 0 },
  { "name": "run", "frames": [3, 4, 5, 4], "durations": [80, 80, 120, 80], "loop": 0 },
  { "name": "hurt", "frames": [6], "durations": [300], "loop": 1 }
]
```

The atlas keeps these animations too, and [`build-animation`](tool-animation-builder.md) can play any one of them from the sheet.

Trimmed frames keep their place in every export. The Godot file refers to the sheet by a path relative to itself, so keep the two files together.

## Anchors

In Smidja Studio's [edit](app-edit.md) you can mark, on each frame, where the character stands (its *pivot*, usually between the feet), where it can be hit, where it hits, and named points such as a hand. Those marks are saved beside the frames as `anchors.json`. When the folder you pack holds that file, sprite-packer carries the marks into the atlas, so a game can read them from the same place as the frames. Every frame gets a pivot: a frame you did not mark takes the marks of the first frame you did.

The marks are in each frame's own pixels, before any trimming, and the atlas records how each frame was trimmed, so a game can place them either way. `--no-anchors` leaves the file out. Pixel snap leaves it out too, with a note, because it changes the size of the frames the marks sit on. `--colors` without pixel snap changes no sizes, so the marks stay.

## Options

| Option          | Default               | Meaning                                                       |
| --------------- | --------------------- | ------------------------------------------------------------- |
| `input`         |                       | the folder of pictures                                        |
| `-o, --output`  | `sheets/<folder>.png` | the sheet to write                                            |
| `--layout`      | `grid`                | `grid` or `packed`                                            |
| `-c, --columns` | near-square           | grid columns                                                  |
| `-r, --rows`    | derived               | grid rows                                                     |
| `--cell`        | largest picture       | cell size as `WxH`                                            |
| `-p, --padding` | 0                     | gap between sprites                                           |
| `-m, --margin`  | 0                     | border around the sheet                                       |
| `--trim`        | off                   | crop transparent borders                                      |
| `--max-width`   | 2048                  | where `packed` starts a new shelf                             |
| `--pot`         | off                   | round the sheet up to a power of two                          |
| `--square`      | off                   | make the sheet square                                         |
| `--background`  | transparent           | the sheet's background: `none`, a hex code, a name or `r,g,b` |
| `--sort`        | `natural`             | frame order: `natural`, `name`, `mtime`, `none`               |
| `--recursive`   | off                   | include subfolders                                            |
| `--atlas`       | `<sheet>.json`        | where to write the atlas                                      |
| `--no-atlas`    | off                   | write the sheet only                                          |
| `--no-anchors`  | off                   | leave the folder's `anchors.json` out of the atlas            |
| `--pixel-snap`  | off                   | snap pixel art to its grid; a number gives the block size     |
| `--colors`      | all                   | share one palette of at most this many colours                |
| `--keep-size`   | off                   | scale snapped frames back up to their old size                |
| `--export`      | none                  | `godot`, `aseprite`, `unity`; repeatable                      |
| `--animation`   | the sheet's name      | the exported animation's name                                 |
| `--fps`         | 12                    | the exported animation's frame rate                           |
| `--no-loop`     | off                   | the exported animation plays once                             |
| `--animations`  | none                  | a JSON file of the sheet's named animations                   |
| `--dry-run`     | off                   | report the sheet, write nothing                               |
| `--force`       | off                   | overwrite an existing sheet, atlas or engine file             |
| `-q, --quiet`   | off                   | no progress or summary; errors still print                    |

Frames are laid out in `natural` order by default, which reads numbers in names as numbers: `frame_2` comes before `frame_10`. `--sort name` is plain alphabetical order, `mtime` is by the time the file was last changed, and `none` takes the folder as it comes.

## What it writes

Keep the sheet out of the folder your frames are in. The next time you pack that folder, the old sheet would be one of the frames, so the command refuses to write over it, even with `--force`.

```
sheets/
  run.png
  run.json
```

The atlas describes the sheet (its size, layout, columns, rows and cell size) and lists every frame: its name and file, its rectangle on the sheet (`x`, `y`, `w`, `h`), and under `source` the size of the picture it came from and where the kept pixels sat inside it. Without `--trim` that is always the whole picture.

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

With `--export` the atlas also lists the engine files written beside it, and with `--export` or `--animations` the animations the sheet carries. When the folder held anchors, each frame also has a `data` with its pivot and any boxes and points.

## Recolour

The project's second command, `recolour-sprites`, makes a copy of a folder of frames in other colours: the same character with a blue robe, say.

A robe is not one colour but a range of shades from dark to light. So the command first gathers the colours of the whole set into groups by hue. `--groups` prints them and writes nothing:

```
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

Each group has an id (`g1`, `g2`, ..., largest first), a colour name, the colour that stands for it and how many pixels it covers. The groups themselves are printed as JSON on standard output, which the example above throws away to show only the summary (`> $null` is how PowerShell does that; in bash, write `> /dev/null`). The same folder always gives the same groups.

Then you write a *look*: a small JSON file that says what happens to which group. This one turns the reds to blue and sends the gold to an ice blue:

```json
{
  "groups": {
    "g1": { "hue": -120 },
    "g6": { "target": "#7fd4ff" }
  }
}
```

A group can be changed in these ways:

| Key          | What it does                                                                    |
| ------------ | ------------------------------------------------------------------------------- |
| `hue`        | turns the group's hue by this many degrees, -180 to 180                         |
| `saturation` | multiplies how vivid it is, 0 to 4; 1 leaves it                                 |
| `lightness`  | makes it lighter or darker, -100 to 100                                         |
| `target`     | a colour as `#rrggbb`: the group takes this colour, each shade keeping its step |
| `flat`       | with `target`: one flat colour, with the shading gone                           |

`--look` writes the recoloured copy:

```
uv run recolour-sprites examples/input --look examples/fox-look.json -o examples/out/fox-blue
```

```
7 frames recoloured (g1, g6): 35689 pixels changed in 7 of them
written to examples\out\fox-blue
```

Shading is kept: a hue turn leaves every shade as light or dark as it was. Pixels of the groups the look does not name come out exactly as they were, and transparency is never changed.

The copy goes to `-o`, or to `recoloured/<folder>` when you give none: one PNG per picture under its own name, with a `manifest.json` that records the folder read, the groups, the look and how many pixels changed in each file. The command takes `--dry-run` (count what would change, write nothing), `--force`, `--sort`, `--recursive` and `-q` as `pack-sprites` does. With `--force`, the frames the last recolour put in that folder are replaced by the new ones, and your own files there are left alone. The command tells you how many old files it took out, and a note counts any other pictures there. The folder your frames are read from (or one inside it, with `--recursive`), and one that holds the `manifest.json` of another tool, are always refused, even with `--force`.

## Tilesets for Tiled

[Tiled](https://www.mapeditor.org/) is a free editor for laying out levels: you paint the ground with tiles and set things down on it. The project's third command, `tiled-set`, writes what Tiled needs for that, from a list you keep beside your levels. You need Tiled 1.10 or later.

The list is a JSON file. Its paths are read from the folder it lies in:

```json
{
  "tilesets": [
    { "name": "grounds", "tile": [60, 60],
      "tiles": [
        { "name": "pass",  "picture": "../art/pass.png",  "at": [0, 840], "collision": "solid" },
        { "name": "ledge", "picture": "../art/ledge.png", "at": [60, 0],  "collision": "one_way" } ] },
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

There are two kinds of tileset, and each of yours is one or the other.

**Ground tiles** go under `tiles`. Each is a piece cut out of a bigger drawing: `at` says how far from the left and from the top, and `tile` how large all of them are. The command lays them side by side into one picture, `grounds.png`, with `grounds.tsj` beside it, which is the file you open in Tiled. A tile you mark as `solid` carries that mark and a box to stand on, for your game to read; `one_way` is for a ledge you can jump up through.

**Things** go under `pictures`. Here every picture is a tile of its own, as large as it is, and stays where it lies in your game. Name a `picture`, or only a part of one with `rect` (from the left, from the top, width and height), or take every picture in a `folder`. A picture you also name on its own keeps what you said of it there. `class` says what kind of thing it is, and `properties` what is special about it. `align` says which point of a picture stands where you click in Tiled: `bottom` is right for whatever stands on the ground.

If your game has several places, you can note where something belongs: `"places": ["snow_pass", "ice_cave"]`, at a tile, a picture, a folder or a type. Tiled doesn't know places, so nothing of it reaches your tilesets. It is there for a level editor that reads the same list and shows only what fits.

**Types** tell Tiled what can be said of a thing, so that a wolf you set down shows its fields with their usual values, ready to change. Each has a `name`, a `color` it is shown in, and `fields`. A field takes its kind from the value you give it: `true`, `3`, `3.0` or `"text"`. For anything else, say it: `{ "type": "color", "value": "#ff0000" }`, where the type can be `bool`, `int`, `float`, `string`, `color`, `file`, `object` or one of your `enums`, which are lists of words to choose from. The types go into `dungeons.tiled-project`; open that in Tiled to have them.

Here is the sample list that comes with the tool, two tiles and seven foxes:

```
uv run tiled-set examples/fox-tiled.json -o examples/out/tiled
```

```
grounds.tsj: 2 tiles, all new
foxes.tsj: 7 tiles, all new
fox.tiled-project: 1 enum, 1 type
written to examples\out\tiled: grounds.png, grounds.tsj, foxes.tsj, fox.tiled-project
```

Leave `-o` out and the files go beside the list, which is where you want them for a game.

### When the list changes

A level remembers its tiles by number, so those numbers must never move. Run the command again with `--force`, and they do not: a tile that is still in your list keeps its number, wherever it stands in the list now, and a new one gets a number no tile ever had. Take a ground away and its place in the picture stays empty; put it back later and it has its old number again.

The command knows a ground by its name and a thing by where its picture lies. If you rename a ground, or move a picture to another folder, it is a new tile, and levels that used the old one show nothing there. The summary names every tile that is new or gone, and `--dry-run` tells you before anything is written.

The numbers are kept in the tileset itself, as a property called `tile_ids` that you can see in Tiled. Leave it there: without it the command cannot tell the file is its own, and refuses it. If you move the folder with your levels, change the paths in the tileset too, `tile_ids` among them, or the command finds none of its pictures and says so.

What you set in Tiled stays where the list says nothing of it: terrain brushes, animations, shapes, a class or properties you gave a tile, the project's folders and commands, and types of your own. So does what you take out of the list again, such as a type; remove it in Tiled if you no longer want it. Where the list says something else it wins, and the summary names what it replaced.

If anything in the list is wrong, a picture that is not there or a piece that reaches past its edge, nothing is written, and you are told every mistake with its place in the list. A file that is there already is only written over with `--force`, and only when it is the command's own. One it did not write is never written over: move it away, or give your tileset another name.

`-q` says nothing when all went well, `--json` prints what was made as data for a script, and `--this-computer` refuses a list that names a file on another computer, for a list somebody gave you.

The examples page shows every command on this page with its output, and the sheet and the recoloured frame they made.
