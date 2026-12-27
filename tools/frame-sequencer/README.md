# frame-sequencer

Copy the frames of a folder by number, in the order they play, a frame as often as it is named.

`pick-frames` finds the good frames of a new clip: it decides, keeps the clip's order and never
takes a frame twice. `sequence-frames` is for when you know them. It takes exactly the frames you
name, so a sheet comes out the same every time, and it plays them as you write them: a hit that
goes back to the frame before, a landing held for two frames, a fall played backwards to get up.

It sits beside `pick-frames` in the chain:

```
extract-frames -> frames/ -> sequence-frames -> sequenced/ -> remove-background
```

## Setup

```powershell
cd tools/frame-sequencer
uv sync
```

## Usage

```powershell
# Every second frame from 7 to 51, into sequenced/walk/
uv run sequence-frames frames/walk --frames 7-51/2

# Four frames, frame 10 shown twice
uv run sequence-frames frames/down --frames 8,10,13,10 -o sequenced/hurt

# A fall played backwards
uv run sequence-frames frames/fall --frames 46-6/4 -o sequenced/getting-up
```

## Examples

[`examples/`](examples/README.md) runs each of these on sixteen frames of a short clip, with what
they printed.

## How it decides

It does not: you say which frames. A frame's number is its place in the folder, counted from 0,
in the order `--sort` gives (as `pick-frames --range` counts them). That is the number
`extract-frames` puts in the name, as long as every frame was extracted.

`--frames` is a list of parts, put apart by commas or spaces, that follow one another:

- `10` is one frame.
- `12-23` is every frame from 12 to 23.
- `7-51/2` is every second one. An end no step lands on is not reached: `7-14/2` stops at 13.
- `23-12` runs down, so it plays backwards; `46-6/4` does with every fourth.

A frame may be named as often as you like, up to 10,000 in all. One the folder does not have is
refused, and nothing is written.

A folder's `anchors.json` (the pivots and boxes `pack-sprites` carries) is not copied: it is kept
by the frames' names, and they have new ones. The command says so.

## Options

| flag           | default               |                                                      |
| -------------- | --------------------- | ---------------------------------------------------- |
| `input`        | —                     | folder of frames                                     |
| `--frames`     | required              | the frames in the order they play, counted from 0    |
| `-o, --output` | `sequenced/<folder>`  | output folder                                        |
| `--sort`       | `natural`             | what the numbers count: `natural`, `name`, `mtime`, `none` |
| `--dry-run`    | off                   | report what would be copied, write nothing           |
| `--force`      | off                   | write to a non-empty folder, replacing the last run  |
| `-q, --quiet`  | off                   | no progress or summary output                        |

## Output

```
sequenced/
  hurt/
    000_frame_000008_t0.333s.png
    001_frame_000010_t0.417s.png
    002_frame_000013_t0.542s.png
    003_frame_000010_t0.417s.png
    manifest.json
```

Every copy is byte for byte its frame, under its place and then the frame's own name: the next
tool sorts by name, so it plays them in this order. `manifest.json` records the folder read (as a
path from the manifest's own folder), the `order`, and per frame its `place`, its `index` in the
folder, its `source` and its `file`.

A folder that is not empty is refused without `--force`. With it, the frames an earlier run wrote
there (its manifest names them) go once the new ones are written, so a shorter sequence does not end
in the old one's frames. Any other file stays, and a
note counts the pictures no manifest says this command wrote, as a run that was stopped leaves them.
The summary, and `--dry-run`, say how many files of the last run go. Refused with `--force` too: the
folder the frames are read from, and a folder whose `manifest.json` is another command's.

## As a library

```python
from frame_sequencer import parse_sequence, sequence_folder

order = parse_sequence("8,10,13,10")  # [8, 10, 13, 10]
manifest = sequence_folder("frames/down", "sequenced/hurt", order)
```

`check_sequence(order, count)` refuses a frame that is not one of `count`; `names_of(paths, order)`
is what the copies are called, and `own_name(name)` the name a copy had before. An order it cannot read raises a `SequenceError`: a `ValueError`
that also carries a stable `code`, the sentence's `template` and its `params`.

## Tests

```powershell
uv run pytest
```
