# frame-extractor

Writes the frames of a video as PNGs, with a `manifest.json` recording which source frame and timestamp each came from. FFmpeg comes inside the PyAV package, so there is nothing else to install.

## Usage

Run these from the tool's folder, `tools/frame-extractor/`.

```
uv sync
uv run extract-frames capture.mp4
uv run extract-frames capture.mp4 --dry-run
uv run extract-frames capture.mp4 --start 12 --end 18 -o out/clip
uv run extract-frames capture.mp4 --max-frames 50
```

Output goes to `frames/<name>/` by default. Every frame in range is written, so a minute of 60 fps video is 3600 PNGs. Use `--dry-run` to count them first.

## Options

| Option             | Default          | Meaning                                    |
| ------------------ | ---------------- | ------------------------------------------ |
| `input`            |                  | the video file                             |
| `-o, --output`     | `frames/<name>/` | output folder                              |
| `--start`, `--end` |                  | time range in seconds                      |
| `--max-frames`     |                  | stop after this many                       |
| `--dry-run`        | off              | count frames, write nothing                |
| `--force`          | off              | write into a non-empty folder              |
| `-q, --quiet`      | off              | no progress or summary; errors still print |

## Output

File names carry the frame number and timestamp (`frame_000001_t0.033s.png`), so each frame can be traced back to the video.

It can also be used as a Python library (`iter_frames`). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/frame-extractor/README.md).
