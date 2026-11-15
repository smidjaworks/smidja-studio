# animation-builder

Builds a GIF, APNG or animated WebP from a folder of frames or from a sheet packed by [`pack-sprites`](tool-sprite-packer.md). A `.json` manifest beside it records how long each frame lasts and which file it came from.

## Usage

Run these from the tool's folder, `tools/animation-builder/`.

```
uv sync
uv run build-animation cutouts
uv run build-animation cutouts --fps 8 --hold last=400
uv run build-animation cutouts --format webp --boomerang --lossy
uv run build-animation picked/run --durations 60x4,300,60x2
uv run build-animation sheets/fox.png --animation run --format webp
uv run build-animation cutouts --dry-run
```

The first command writes `anims/cutouts.gif` and `anims/cutouts.json`.

## Timing

- `--fps` (default 12), `--duration` (ms per frame) or `--durations` (the whole list, such as `100x3,500,100x2`). Use only one of the three.
- `--hold` changes single frames: `--hold 3=200`, `--hold 4-7=500`, `--hold last=1000`. Frames count from zero.
- `--repeat` plays a frame more than once: `--repeat 3=2`.
- `--reverse` plays backwards. `--boomerang` plays there and back (0 1 2 3 2 1).

If the last frame jumps back to the first, a note names the two frames and suggests a fix.

## Formats

| Format | Transparency | Timing                 |
| ------ | ------------ | ---------------------- |
| gif    | on or off    | hundredths of a second |
| apng   | full         | exact milliseconds     |
| webp   | full         | exact milliseconds     |

The `-o` file extension picks the format. GIF uses one palette across all frames so colours don't shimmer, and rounds delays (the summary says by how much). WebP is lossless unless `--lossy` is given.

## From a packed sheet

Give it a sheet with its atlas beside it. Trimmed frames are put back at their offsets so nothing jumps. `--animation NAME` plays one of the atlas's named animations with its own timing, and writes `anims/<sheet>.<name>.gif` by default. The timing flags are refused beside it; `--reverse` and `--boomerang` still work.

## Options

| Option           | Default              | Meaning                                     |
| ---------------- | -------------------- | ------------------------------------------- |
| `input`          |                      | folder of frames, or a packed sheet         |
| `--animation`    |                      | a named animation of the sheet              |
| `-o, --output`   | `anims/<folder>.gif` | output file; see From a packed sheet        |
| `--format`       | from the extension   | `gif`, `apng`, `webp`                       |
| `--fps`          | 12                   | frames per second                           |
| `-d, --duration` |                      | ms per frame                                |
| `--durations`    |                      | ms per frame, as a list                     |
| `--hold`         |                      | one frame's duration; repeatable            |
| `--repeat`       |                      | play a frame N times; repeatable            |
| `--loop`         | 0                    | times to play, 0 for forever                |
| `--reverse`      | off                  | play backwards                              |
| `--boomerang`    | off                  | play there and back                         |
| `--scale`        |                      | resize by a factor                          |
| `--resize`       |                      | resize to `WxH`                             |
| `--resample`     | `nearest`            | `nearest`, `bilinear`, `bicubic`, `lanczos` |
| `--background`   | transparent          | background colour                           |
| `--colors`       | 256                  | gif palette size                            |
| `--no-dither`    | off                  | gif: flat bands, no dithering               |
| `--lossy`        | off                  | webp: lossy                                 |
| `--quality`      | 80                   | webp quality with `--lossy`                 |
| `--sort`         | `natural`            | `natural`, `name`, `mtime`, `none`          |
| `--recursive`    | off                  | include subfolders                          |
| `--dry-run`      | off                  | report, write nothing                       |
| `--force`        | off                  | overwrite                                   |
| `-q, --quiet`    | off                  | no progress or summary; errors still print  |

It can also be used as a Python library (`write_animation`, `frame_durations`). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/animation-builder/README.md).
