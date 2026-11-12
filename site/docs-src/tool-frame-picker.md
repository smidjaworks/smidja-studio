# frame-picker

Thins a folder of frames down to the ones that differ. A video gives hundreds of near-identical stills; this groups neighbouring frames that look the same and keeps one from each group, optionally the sharpest. It writes a smaller folder and a `manifest.json` saying why each frame was kept.

## Usage

Run these from the tool's folder, `tools/frame-picker/`.

```
uv sync
uv run pick-frames frames/capture --unique
uv run pick-frames frames/capture --unique --dry-run
uv run pick-frames frames/capture -t 10 --pick sharpest
uv run pick-frames frames/capture --scenes --max 16 -o out/contact
uv run pick-frames frames/capture --every 5
```

Output goes to `picked/<folder>/` by default. To pick by hand with the same grouping, use the app's [pick step](app-pick.md).

## How it groups

- `--unique` starts a new group when a frame's perceptual hash differs from the previous one by more than `-t`. 0 keeps only identical frames, 5 is a good start, 10 is loose. Giving `-t` alone turns `--unique` on.
- `--scenes` starts a new group at a hard cut. Giving `--scene-threshold` alone turns `--scenes` on.
- `--compare` sets what a frame is compared with: `last` (the frame before it), `first` (the first frame of its group), or `all` (also drops groups that repeat an earlier one).
- `--pick` chooses which frame of a group to keep: `first`, `middle` or `sharpest`.

## Options

| Option              | Default            | Meaning                                       |
| ------------------- | ------------------ | --------------------------------------------- |
| `input`             |                    | folder of frames                              |
| `-o, --output`      | `picked/<folder>/` | output folder                                 |
| `--recursive`       | off                | include subfolders                            |
| `--sort`            | `natural`          | `natural`, `name`, `mtime`, `none`            |
| `--every`           |                    | consider only every Nth frame                 |
| `--unique`          | off                | group near-duplicates                         |
| `-t, --threshold`   | 5                  | hash distance that ends a group, 0 to 64      |
| `--compare`         | `last`             | `last`, `first`, `all`                        |
| `--scenes`          | off                | end a group at a scene cut                    |
| `--scene-threshold` | 0.25               | how big a change counts as a cut, 0 to 1      |
| `--pick`            | `first`            | `first`, `middle`, `sharpest`                 |
| `--min-sharpness`   |                    | drop frames blurrier than this                |
| `--max`             |                    | keep at most this many, evenly spread         |
| `--dry-run`         | off                | report the picks, write nothing               |
| `--force`           | off                | write into a non-empty folder                 |
| `-q, --quiet`       | off                | no output                                     |

Picked frames keep their file names, so a frame from `extract-frames` still carries its frame number and timestamp.

It can also be used as a Python library (`pick_frames`, `write_picks`), including your own grouping rule. See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/frame-picker/README.md).
