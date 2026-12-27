# frame-extractor

frame-extractor takes a video apart into its frames. You point it at a video file and it writes every frame as a PNG picture into a folder, with a `manifest.json` that records which frame of the video, and which moment, each picture came from.

It is the first tool of the sprite chain. Use it when an animation exists only as a clip, such as a generated walk cycle or a screen capture of gameplay, and you want its frames as separate pictures. The folder it writes is what [`frame-picker`](tool-frame-picker.md) thins down next.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/frame-extractor
uv sync
```

Then run the commands below from that folder. The video decoder (FFmpeg) comes inside one of the packages `uv sync` installs, so there is nothing else to install.

## A first run

Ask how many frames there are before you fill a folder. Every frame becomes a file, so a minute of 60 fps video is 3600 PNGs. `--dry-run` counts them and writes nothing. Here it is on a five-second clip at 24 frames a second:

```
uv run extract-frames capture.mp4 --dry-run
```

```
124 of 124 decoded frames
dry run: nothing written
```

Then extract them:

```
uv run extract-frames capture.mp4
```

The frames go to `frames/capture/`, a folder named after the video. `-o` names another folder. A folder that already has files in it is refused unless you add `--force`. With `--force`, the frames the tool wrote there last time are replaced by the new ones. Your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the frames it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. A folder that holds the `manifest.json` of another tool is always refused, even with `--force`.

## Taking only part of a video

Often only a stretch of the clip is worth keeping. `--start` and `--end` give a range in seconds, counted from the video's first frame as your player shows it. Only the frames inside the range are written, and a range with no frame in it is an error:

```
uv run extract-frames capture.mp4 --start 0.7 --end 1.3 -o examples/out/stretch
```

```
15 of 33 decoded frames
written to examples\out\stretch
```

The summary has two numbers because a video cannot be read from an arbitrary point. The tool jumps to the nearest point before `--start` where reading can begin and reads forward from there. Here 33 frames were read, and the 15 that fell inside the range were written.

`--max-frames` stops after a number of frames. Reading stops there too, so taking the first few frames of a long video is quick:

```
uv run extract-frames capture.mp4 --max-frames 50
```

## Options

| Option             | Default          | Meaning                                                                |
| ------------------ | ---------------- | ---------------------------------------------------------------------- |
| `input`            |                  | the video file                                                         |
| `-o, --output`     | `frames/<name>/` | the output folder                                                      |
| `--start`, `--end` |                  | the time range, in seconds                                             |
| `--max-frames`     |                  | stop after writing this many frames                                    |
| `--dry-run`        | off              | count the frames, write nothing                                        |
| `--force`          | off              | write into a folder that is not empty, replacing the last run's frames |
| `-q, --quiet`      | off              | no progress or summary; errors still print                             |

## What it writes

```
frames/capture/
  frame_000000_t0.000s.png
  frame_000001_t0.033s.png
  manifest.json
```

Each file name carries the frame's number in the video and its time. A frame keeps its number whichever stretch you extract, so frame 17 is always frame 17, and any picture can be traced back to its moment in the video. The later tools keep these names.

`manifest.json` records the video's details (length, frame rate, size, number of frames), the settings of the run, and one entry per frame written, with its exact time.

The examples page runs these commands on the sample clip and shows what each printed.
