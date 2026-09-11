# frame-picker

Thin a folder of frames down to the ones worth keeping. Points at a folder of
PNGs, gives back a smaller folder plus a `manifest.json` recording which frame
each pick came from and why it survived.

A video decodes to hundreds of near-identical stills, and almost all of them are
the frame before it again. This finds the handful that are actually different,
and — where a run of near-duplicates exists — hands back the one that is in
focus rather than whichever happened to come first.

It sits in the middle of the chain: `frame-extractor` fills a folder,
`frame-picker` thins it, `sprite-packer` or `background-remover` takes it from
there.

## Setup

```powershell
uv sync
```

## Usage

```powershell
uv run pick-frames frames/capture --unique
```

Writes to `picked/capture/` by default. The chain the tools are built for:

```powershell
uv run --project ../frame-extractor extract-frames capture.mp4
uv run pick-frames frames/capture --unique --pick sharpest
uv run --project ../sprite-packer pack-sprites picked/capture
```

Some common variations:

```powershell
# How many would survive? Writes nothing.
uv run pick-frames frames/capture --unique --dry-run

# Group harder, and take the crispest frame of each run
uv run pick-frames frames/capture -t 10 --pick sharpest

# One frame per shot, sixteen at most, somewhere else
uv run pick-frames frames/capture --scenes --max 16 -o out/contact

# No grouping at all, just every fifth frame
uv run pick-frames frames/capture --every 5
```

## How it picks

Frames run through a fixed pipeline, and every stage is off by default:

```
collect -> --every -> --min-sharpness -> group -> --pick -> --max
```

Grouping is the interesting part. Neighbouring frames that look like the same
moment collapse into a run, and each run gives up exactly one frame.

- `--unique` ends a run when the perceptual hash moves further than `-t`. The
  hash is a 64-bit thumbnail of the picture, so it shrugs off compression noise
  and a one-pixel drift but notices the subject moving.
- `--scenes` ends a run on a hard cut, when the colour histogram jumps further
  than `--scene-threshold`.
- Both together end a run on whichever notices first. With neither, nothing is
  grouped and every frame stands for itself.

`--compare` decides what each frame is measured against:

| mode    |                                                                                                                                    |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `last`  | the frame immediately before it, so a run ends when motion appears between neighbours                                              |
| `first` | the frame that opened the run, so a slow pan drifts away from its anchor and eventually breaks                                     |
| `all`   | as `first`, plus a pass that drops any run repeating one already kept, however far back — for footage that pans away and pans back |

`-t` is a distance between two 64-bit hashes: `0` keeps only frames identical in
miniature, `2` is strict, `5` is a good start, `10` is loose. Passing `-t` on its
own turns `--unique` on, and `--scene-threshold` on its own turns `--scenes` on.

`--pick sharpest` is what makes a run worth grouping. Sharpness is the variance
of the Laplacian, measured on a 512px-wide copy, so it compares frames of the
same scene well and frames of different scenes badly. That is exactly the
comparison a run needs.

## Options

| flag                | default                 |                                                                  |
| ------------------- | ----------------------- | ---------------------------------------------------------------- |
| `input`             | —                       | the folder of frames                                             |
| `-o, --output`      | `picked/<folder name>/` | output directory                                                 |
| `-r, --recursive`   | off                     | also pick from subfolders                                        |
| `--sort`            | `natural`               | `natural`, `name`, `mtime` or `none`                             |
| `--every`           | —                       | consider only every Nth frame                                    |
| `--unique`          | off                     | group near-duplicates and keep one of each                       |
| `-t, --threshold`   | `5`                     | hash distance that ends a run, 0-64; implies `--unique`          |
| `--compare`         | `last`                  | `last`, `first` or `all`                                         |
| `--scenes`          | off                     | end a run on a scene cut                                         |
| `--scene-threshold` | `0.25`                  | histogram distance that counts as a cut, 0-1; implies `--scenes` |
| `--pick`            | `first`                 | `first`, `middle` or `sharpest` frame of each run                |
| `--min-sharpness`   | —                       | drop frames blurrier than this outright                          |
| `--max`             | —                       | keep at most this many, spread evenly                            |
| `--dry-run`         | off                     | report the pick, write nothing                                   |
| `--force`           | off                     | write into a non-empty output directory                          |
| `-q, --quiet`       | off                     | no progress or summary output                                    |

## Output

```
picked/capture/
  frame_000000_t0.000s.png
  frame_000024_t1.000s.png
  manifest.json
```

Picks keep their source filename, so a frame extracted by `frame-extractor`
still carries its frame number and timestamp all the way through.
`manifest.json` records the source folder, the settings used, and one entry per
pick:

```json
{
  "source": { "folder": "frames/capture", "frames_found": 124, "recursive": false, "sort": "natural" },
  "settings": { "unique": true, "threshold": 5, "compare": "last", "pick": "sharpest", "max": null },
  "frames_scanned": 124,
  "frames_picked": 13,
  "frames": [
    { "file": "frame_000024_t1.000s.png", "source": "frames/capture/frame_000024_t1.000s.png",
      "index": 24, "hash": "9f3c1d0e5a2b7c40", "sharpness": 182.4, "group": 3, "group_size": 5 }
  ]
}
```

`group_size` says how many frames that pick stood in for, which is the quickest
way to tell whether the threshold is doing anything. `frames_found` is the size
of the folder and `frames_scanned` is how many were actually opened, so the two
part company as soon as `--every` is in play.

## As a library

```python
from frame_picker import pick_frames

for item in pick_frames("frames/capture", unique=True, pick="sharpest"):
    print(item.index, item.path.name, item.group_size, item.stats.sharpness)
```

`pick_frames` returns the selection and touches nothing on disk; `write_picks`
is the one that copies and writes the manifest. Every frame is opened exactly
once and reduced to a `FrameStats`, so a folder of a thousand PNGs is read from
disk once no matter how many stages are enabled.

## Tests

```powershell
uv run pytest
```

The suite builds its own folder of five shots with six near-identical frames
each, one of them planted in focus, and checks that the pick finds them.
