# frame-extractor

Pull the frames out of a video and write them as PNGs. Points at an mp4, gives
back a folder of frames plus a `manifest.json` recording which source frame and
timestamp each one came from.

Useful for harvesting reference stills from gameplay footage, or for pulling a
specific stretch of an animation out of screen-capture video.

## Setup

```powershell
uv sync
```

FFmpeg comes bundled inside the PyAV wheel, so there is nothing else to install.

## Usage

```powershell
uv run extract-frames capture.mp4
```

Writes to `frames/capture/` by default. Some common variations:

```powershell
# How many frames is that? Writes nothing.
uv run extract-frames capture.mp4 --dry-run

# Just the 12s-18s stretch, somewhere else
uv run extract-frames capture.mp4 --start 12 --end 18 -o out/clip

# Stop after the first 50
uv run extract-frames capture.mp4 --max-frames 50
```

Every decoded frame in range is written, so a minute of 60 fps footage is 3600
PNGs. Use `--dry-run` first if you are not sure what you are pointing at.

Times count from the video's first frame, as a player shows them, also when the file's own
timestamps start later (a transport stream, a clip cut without rewriting them). A range that
holds no frame is an error and writes nothing.

A folder that is not empty is refused without `--force`. With it, the frames an earlier
extraction left there (those its `manifest.json` lists) are replaced by the new ones, so a
shorter range does not leave the longer one's frames between them. Any other file stays,
and a note counts the pictures no manifest says this command wrote, as a run that was stopped
leaves them. The summary, and `--dry-run`, say how many files of the last run go. A folder whose
`manifest.json` is another command's is refused, `--force` or not.

## Examples

[`examples/`](examples/README.md) works through the flags above against
`clip.mp4`, a five-second clip, with the output each
command printed. `pwsh examples/run.ps1 <clip>` or `bash examples/run.sh <clip>` runs the lot
on a clip of yours.

## Options

| flag               | default          |                                                                            |
| ------------------ | ---------------- | -------------------------------------------------------------------------- |
| `input`            | —                | the video file                                                             |
| `-o, --output`     | `frames/<name>/` | output directory                                                           |
| `--start`, `--end` | —                | time range, in seconds                                                     |
| `--max-frames`     | —                | stop after extracting this many                                            |
| `--dry-run`        | off              | count frames, write nothing                                                |
| `--force`          | off              | write into a non-empty output directory, replacing an earlier run's frames |
| `-q, --quiet`      | off              | no progress or summary output                                              |

## Output

```
frames/capture/
  frame_000000_t0.000s.png
  frame_000001_t0.033s.png
  manifest.json
```

Filenames carry the source frame number and its timestamp, so any extracted
frame can be traced back to its moment in the video. `manifest.json` records
the source details, the settings used, and one entry per frame written. The video's
`source.path` is `/`-separated and seen from the manifest's own folder (absolute only on
another drive), and the file is written with LF line ends on every system.

## As a library

```python
from frame_extractor import iter_frames

for extracted in iter_frames("capture.mp4", start=12, end=18):
    print(extracted.index, extracted.time_s)
    extracted.frame.to_image().save(f"{extracted.index}.png")
```

`iter_frames` is a generator over `av.VideoFrame`s, so a long video is never
held in memory all at once.

## Tests

```powershell
uv run pytest
```

The suite runs the extractor end to end against a small mp4 it encodes on the
fly.
