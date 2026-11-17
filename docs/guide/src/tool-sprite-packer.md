# sprite-packer

Packs a folder of images into one sprite sheet PNG and a `.json` atlas recording where each frame landed. It can also write Godot, Aseprite and Unity files beside the sheet.

## Usage

Run these from the tool's folder, `tools/sprite-packer/`.

```
uv sync
uv run pack-sprites frames/run
uv run pack-sprites frames/run -c 12 --padding 2
uv run pack-sprites frames/run --dry-run
uv run pack-sprites icons --layout packed --trim --pot -o out/icons.png
uv run pack-sprites cutouts/run --export godot --export aseprite
```

The first command writes `sheets/run.png` and `sheets/run.json`.

## Layouts

- **grid** (default): every frame in a cell of the same size. An engine can slice it from columns, rows and cell size alone. Best for animation frames.
- **packed**: frames on shelves, tallest first. Much smaller when sizes differ; the atlas is the only way to find a frame. Best for icons and odds and ends.

`--trim` crops transparent borders and records the offset, so trimmed frames still line up. It saves the most space with `--layout packed`.

## Pixel snap

`--pixel-snap` finds the block size an image model painted pixel art at and shrinks each block back to one pixel (`--pixel-snap 8` sets the size yourself). `--colors N` shares one palette of at most N colours across all frames. `--keep-size` scales the result back up.

## Engine exports

| `--export` | File                    | What it is                           |
| ---------- | ----------------------- | ------------------------------------ |
| `godot`    | `<sheet>.tres`          | a Godot 4 SpriteFrames               |
| `aseprite` | `<sheet>.aseprite.json` | Aseprite JSON, a tag per animation   |
| `unity`    | `<sheet>.png.meta`      | Unity importer settings, rects named |

By default the export holds one animation over every frame (`--animation`, `--fps`, `--no-loop`). `--animations FILE` gives a JSON list of named animations instead.

## Options

| Option          | Default               | Meaning                                    |
| --------------- | --------------------- | ------------------------------------------ |
| `input`         |                       | folder of images                           |
| `-o, --output`  | `sheets/<folder>.png` | output sheet                               |
| `--layout`      | `grid`                | `grid` or `packed`                         |
| `-c, --columns` | near-square           | grid columns                               |
| `-r, --rows`    | derived               | grid rows                                  |
| `--cell`        | largest image         | cell size as `WxH`                         |
| `-p, --padding` | 0                     | gap between sprites                        |
| `-m, --margin`  | 0                     | border around the sheet                    |
| `--trim`        | off                   | crop transparent borders                   |
| `--max-width`   | 2048                  | wrap width for `packed`                    |
| `--pot`         | off                   | round up to a power of two                 |
| `--square`      | off                   | make the sheet square                      |
| `--background`  | transparent           | sheet background colour                    |
| `--sort`        | `natural`             | `natural`, `name`, `mtime`, `none`         |
| `--recursive`   | off                   | include subfolders                         |
| `--atlas`       | `<sheet>.json`        | atlas path                                 |
| `--no-atlas`    | off                   | write the sheet only                       |
| `--pixel-snap`  | off                   | snap pixel art to its grid                 |
| `--colors`      | all                   | shared palette size                        |
| `--keep-size`   | off                   | scale snapped frames back up               |
| `--export`      | none                  | `godot`, `aseprite`, `unity`; repeatable   |
| `--animation`   | the sheet's name      | exported animation name                    |
| `--fps`         | 12                    | exported frame rate                        |
| `--no-loop`     | off                   | play once                                  |
| `--animations`  | none                  | JSON file of named animations              |
| `--dry-run`     | off                   | report, write nothing                      |
| `--force`       | off                   | overwrite                                  |
| `-q, --quiet`   | off                   | no progress or summary; errors still print |

## Recolour

The project's second command, `recolour-sprites`, recolours a folder of frames. `--groups` prints the set's colours gathered into groups by hue; `--look FILE` writes a copy with each group moved by a hue turn, a saturation factor, a lightness shift or a target colour, into `-o DIR` (default `recoloured/<folder>`). Shading is kept, and pixels of groups the look leaves alone come out unchanged. It takes `--dry-run`, `--force`, `--sort`, `--recursive` and `-q` as `pack-sprites` does.

It can also be used as a Python library (`pack`, `compose`, `write_sheet`). A whole Godot level and its tilesets come from the Godot adapter, [export-godot](https://github.com/ppincak/smidja-studio/tree/main/libs/export-godot). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/sprite-packer/README.md).
