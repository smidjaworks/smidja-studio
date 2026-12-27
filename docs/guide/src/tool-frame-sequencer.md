# frame-sequencer

frame-sequencer copies the frames you name, in the order you name them. A hit goes to its furthest frame and back to the one before; a landing is held for two frames; a fall played backwards is a girl getting up. You write that down once, and the sheet comes out the same every time you make it.

[`frame-picker`](tool-frame-picker.md) is the tool for a new clip, when you do not know yet which frames are good: it looks at them and decides, keeps them in the clip's order and never takes one twice. frame-sequencer decides nothing. Use it once you know the numbers, from looking at the frames or from an earlier sheet.

It stands in frame-picker's place in the chain: after [`frame-extractor`](tool-frame-extractor.md) and before [`background-remover`](tool-background-remover.md).

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/frame-sequencer
uv sync
```

Then run the commands below from that folder.

## Naming the frames

```
uv run sequence-frames frames/down --frames 8,10,13,10 -o sequenced/hurt
```

```
4 frames of 73, 3 different ones: 8, 10, 13, 10
written to sequenced\hurt
```

A frame's number is its place in the folder, counted from 0. For frames that came from `extract-frames` it is the number in the file name.

`--frames` takes parts that follow one another, with commas or spaces between them:

| You write | You get                                             |
| --------- | --------------------------------------------------- |
| `10`      | frame 10                                            |
| `12-23`   | every frame from 12 to 23                           |
| `7-51/2`  | every second frame from 7 to 51                     |
| `23-12`   | the same frames from the last to the first          |
| `8,8,8`   | frame 8 three times, which holds it for three beats |

So `0-8/4,8,8-0/4` plays 0, 4, 8, holds 8, and goes back. A frame the folder does not have is refused, and then nothing is written.

## Options

| Option         | Default              | Meaning                                                               |
| -------------- | -------------------- | --------------------------------------------------------------------- |
| `input`        |                      | the folder of frames                                                  |
| `--frames`     |                      | the frames in the order they play, counted from 0; you have to say it |
| `-o, --output` | `sequenced/<folder>` | the output folder                                                     |
| `--sort`       | `natural`            | what the numbers count: `natural`, `name`, `mtime`, `none`            |
| `--dry-run`    | off                  | say what would be copied, write nothing                               |
| `--force`      | off                  | write into a used folder, replacing the last run                      |
| `-q, --quiet`  | off                  | no progress or summary; errors still print                            |

## What it writes

```
sequenced/hurt/
  000_frame_000008_t0.333s.png
  001_frame_000010_t0.417s.png
  002_frame_000013_t0.542s.png
  003_frame_000010_t0.417s.png
  manifest.json
```

Each picture is an exact copy with its place in front of its old name, so the next tool, which goes by name, plays them in your order. `manifest.json` records the folder, the order, and which frame each copy is.

If you run it again into the same folder with `--force`, the copies of the last run are taken out once the new ones are written, so a shorter order does not end in old frames. Your own files there stay. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the frames it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your frames are read from, and one that holds the `manifest.json` of another tool.

In Smidja Studio an agent does the same to a frame set with `sequence_frames` (see [What an agent can do](app-agent-tools.md#sprites)), and the recipe **pixel clip to sheet** has a step for it. The examples page shows three orders run on the sample frames.
