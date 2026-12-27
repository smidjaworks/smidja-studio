# animation-builder

Build an animation from a folder of frames, or from a sheet `sprite-packer`
packed. Point it at a directory or a sheet, get back one GIF, APNG or animated
WebP plus a `.json` manifest recording how long every frame lasts and which
file it came from.

The other end of the chain that starts at `frame-extractor`. `sprite-packer`
makes the sheet an engine slices; this makes the file you can actually look at:

```powershell
uv run --project ../frame-extractor extract-frames run.mp4
uv run --project ../frame-picker pick-frames frames/run --unique
uv run build-animation picked/run
```

## Setup

```powershell
uv sync
```

Pillow is the only dependency.

## Usage

```powershell
uv run build-animation cutouts/run
```

Writes `anims/run.gif` and `anims/run.json`:

```
7 frames, 560ms, gif 640x640, loops forever
written to anims\run.gif and anims\run.json

note: gif stores delays in hundredths of a second, so 7 of 7 frames moved and the
      animation runs 560ms rather than 581ms. For exact timing:
        build-animation <folder> --format webp
```

Some common variations:

```powershell
# Slower, with the last pose held
uv run build-animation cutouts/run --fps 8 --hold last=400

# A ping-pong loop, small enough to paste anywhere
uv run build-animation cutouts/run --format webp --boomerang --lossy

# Four quick frames, one long one, two quick
uv run build-animation picked/run --durations 60x4,300,60x2

# A pose that needs to land twice in the sequence
uv run build-animation cutouts/run --repeat 3=2

# What would this look like? Writes nothing.
uv run build-animation cutouts/run --dry-run
```

## Examples

[`examples/`](examples/README.md) works through the flags above against
`examples/input`, seven cutouts from the sample clip, and commits the animation
it builds as `examples/result/fox.gif`. `pwsh examples/run.ps1` or `bash examples/run.sh` runs the lot.

## Timing

Every frame lasts `1000 / --fps` milliseconds, twelve a second by default.
`--duration` sets the same span directly in milliseconds. `--durations` spells
the whole sequence out:

```
100x3,500,100x2     ->  100 100 100 500 100 100
```

The three are mutually exclusive — they all answer the same question, so asking
twice is an error rather than a silent winner. A `--durations` list either
matches the frame count or divides evenly into it, tiling a whole number of
times: `--durations 80,200` alternates across eight frames, and is refused
across seven. A pattern that does not fit is a miscount far more often than it
is a deliberate partial cycle.

`--hold` overrides individual frames afterwards and repeats:

```powershell
uv run build-animation cutouts/run --hold 3=200 --hold 4-7=500 --hold last=1000
```

The target is a frame index counting from zero, an inclusive range, or the
words `first` and `last`. Later holds win, so a range can be set and then one
frame inside it overridden. Prefer `last` to a negative index: argparse reads
`--hold -1=500` as an unknown flag, and it only works spelled `--hold=-1=500`.

Indices are positions in the sorted folder. Holds are applied before
`--reverse` and `--boomerang` and travel with the frames they name, so on a
boomerang `last` is the turn itself.

`--repeat` puts a frame in the sequence more than once, and repeats:

```powershell
uv run build-animation cutouts/run --repeat 3=2 --repeat 4-7=2
```

The count is total plays: `3=2` puts frame 3 in the sequence twice, each copy
at the duration the timing knobs gave it — a hold stretches one frame's time,
a repeat plays the frame again. Indices follow the same rules as holds. GIF
and WebP merge a copy identical to its twin back into one longer frame, and
the summary says they did; APNG stores every copy.

In order: the base rate, then the holds, then a floor of 10ms that nothing
gets under, then the repeats expanding the timed sequence, then whatever the
format can actually store.

## Formats

|        | alpha     | delays                 | chosen by         |
| ------ | --------- | ---------------------- | ----------------- |
| `gif`  | on or off | hundredths of a second | `.gif`            |
| `apng` | full      | exact milliseconds     | `.png` or `.apng` |
| `webp` | full      | exact milliseconds     | `.webp`           |

The suffix on `-o` decides. `--format` fills in when there is no suffix to read,
and contradicting one is an error rather than an override: a `.gif` asked to
hold WebP is a typo in one place or the other.

**GIF is the awkward one.** It stores a delay in hundredths of a second, so
83ms becomes 80ms and the summary says by how much. It carries 256 colours and
one bit of transparency, so a soft edge is cut hard at 50% alpha. And it is
large: the seven frames above are 912 KB as a GIF and 473 KB as a lossy WebP,
with twice as many frames.

Quantising each GIF frame on its own would give every frame its own idea of the
colours and the animation would visibly shimmer, so one palette is worked out
across the whole sequence and every frame answers to it. `--colors` sets how
many entries it gets, and `--no-dither` trades gradients for flat bands.

**APNG and WebP keep full alpha and exact timing.** WebP is lossless by default,
which suits sprites and is enormous for anything photographic; `--lossy` with
`--quality` is the other end.

## Frame order

Frames play in **natural** order by default: `frame_2` comes before `frame_10`,
where plain lexicographic sorting would not. `--sort name` gives that plain
order, `--sort mtime` uses modification time, and `--sort none` takes the
directory as it comes.

`--reverse` plays the sequence backwards, durations and all. `--boomerang`
appends the return leg and leaves out both endpoints, so four frames become
`0 1 2 3 2 1`. Repeating them would make the loop sit still for two frame-times
at each turn, which reads as a stutter rather than a bounce — and if that pause
is what you want, `--hold first=` and `--hold last=` ask for it directly.

### The loop seam

A looping animation plays its last frame and then its first. When those two
are much further apart than its frames are from each other everywhere else,
the loop visibly jumps there: a frame too many, or a cycle that only goes one
way. Every step is measured on small copies of the frames (the mean colour
difference, transparency counted), steps between copies of one repeated frame
are left out, and the seam counts as a jump when it is at least twice the
typical step and not trivially small. Then a note names the two frames and
the fix that closes it, playing it there and back:

```
note: the loop jumps from f_7 back to f_0 (0.03 against
      0.01 for a typical step). Leave the last frame out of the folder if it is
      a step too many, or play it there and back so it closes:
        build-animation <folder> --boomerang
```

## From a packed sheet

The input may be a sheet with its atlas beside it (`fox.png` and `fox.json`, as
`sprite-packer` writes them). Each frame is cut at its box and put back at its
offset on a canvas of its original size, so a trimmed sheet plays without
jumping. Without more, every frame plays in atlas order, timed by the flags as
for a folder.

An atlas may name animations: which of its frames play (repeats allowed), for
how many milliseconds each, and how many times it loops. `--animation NAME`
plays one of them as it is timed there. The timing flags are refused beside it
(the atlas is where its timing lives); `--reverse`, `--boomerang` and the size
and encoding flags still apply. The default output is `anims/<sheet>.<name>.gif`,
and the manifest says which sheet and animation it came from under `sheet`.

```powershell
uv run build-animation sheets/fox.png --animation run --format webp
```

## Options

| flag             | default              |                                                      |
| ---------------- | -------------------- | ---------------------------------------------------- |
| `input`          | —                    | folder of frames, or a packed sheet                  |
| `--animation`    | —                    | play one of the sheet's named animations             |
| `-o, --output`   | `anims/<folder>.gif` | output animation                                     |
| `--format`       | from the suffix      | `gif`, `apng` or `webp`                              |
| `--fps`          | `12`                 | frames per second                                    |
| `-d, --duration` | —                    | milliseconds per frame                               |
| `--durations`    | —                    | milliseconds per frame, as `100x3,500,100x2`         |
| `--hold`         | —                    | `3=200`, `4-7=200`, `first=200`, `last=200`; repeats |
| `--repeat`       | —                    | `3=2`, `4-7=2`, `first=2`, `last=3`; repeats         |
| `--loop`         | `0`                  | times to play, 0 for forever                         |
| `--reverse`      | off                  | play the frames backwards                            |
| `--boomerang`    | off                  | append the return leg                                |
| `--scale`        | —                    | resize by a factor                                   |
| `--resize`       | —                    | resize to an exact `WxH`                             |
| `--resample`     | `nearest`            | `nearest`, `bilinear`, `bicubic`, `lanczos`          |
| `--background`   | transparent          | `none`, `#rrggbb[aa]`, a colour name, or `r,g,b[,a]` |
| `--colors`       | `256`                | gif palette size, 2 to 256                           |
| `--no-dither`    | off                  | gif: flat bands instead of dithering                 |
| `--lossy`        | off                  | webp: compress lossily                               |
| `--quality`      | `80`                 | webp quality when `--lossy`                          |
| `--sort`         | `natural`            | `natural`, `name`, `mtime`, `none`                   |
| `--recursive`    | off                  | include subfolders                                   |
| `--dry-run`      | off                  | report the animation, write nothing                  |
| `--force`        | off                  | overwrite an existing animation                      |
| `-q, --quiet`    | off                  | no progress or summary output                        |

## Output

An animation that is one of the frames it is built from (written into their folder, then built again)
is refused, `--force` or not.

```
anims/
  run.gif
  run.json
```

```json
{
  "animation": {
    "file": "run.gif",
    "format": "gif",
    "width": 640, "height": 640,
    "frames": 7,
    "stored_frames": 7,
    "duration_ms": 1180,
    "loop": 0
  },
  "source": { "dir": "../cutouts/run", "count": 7 },
  "frames": [
    {
      "name": "frame_000004_t0.167s", "file": "frame_000004_t0.167s.png",
      "index": 0, "source_index": 0,
      "duration_ms": 125, "effective_ms": 130, "start_ms": 0
    }
  ]
}
```

`source.dir` is the folder (or sheet) the frames came from, as a path from the
animation's own folder: absolute only when the two are on different drives.

`duration_ms` is what was asked for and `effective_ms` is what the file holds;
on APNG and WebP they are always the same, and on GIF they are the rounding.
The animation's own `duration_ms` is the sum of the effective values, so it is
the length the thing actually plays for.

`index` is the position in the animation and `source_index` the position in the
sorted folder. They differ under `--reverse` and `--boomerang`, which is the
point: a frame that plays twice in a ping-pong still traces back to the one file
it came from.

`loop_seam` measures the step from the last played frame back to the first
(`from` and `to` are source indices): its `difference`, the `typical` step, and
whether it `jumps`. It is null when there are too few frames to judge.

`stored_frames` is how many frames reached the file, read back after writing.
It is normally the same as `frames`, and lower when the encoder merged frames
identical to the one before them.

## As a library

```python
from animation_builder import find_images, frame_durations, load, parse_hold, write_animation

write_animation("cutouts/run", "out/run.webp", fps=8, holds=[parse_hold("last=400")])
```

```python
frames = [load(p, i) for i, p in enumerate(find_images("cutouts/run"))]
durations = frame_durations(len(frames), fps=8, holds=[parse_hold("last=400")])
```

`write_animation("sheets/fox.png", "out/run.webp", animation="run")` plays one
of a sheet's animations; `cut_frames(sheet)` returns its frames, put back at
their source size, and `read_atlas` and `find_animation` read what it names.

`loop_seam(images, sources)` measures any list of frames in played order the
same way, without writing anything.

`frame_durations`, `quantize_gif` and `timeline` are plain arithmetic over a
frame count, so working out a schedule needs none of the file handling. `encode`
takes a list of RGBA images and writes any of the three formats.

`animation_builder.parsing` reads `--resize` for a caller of its own: `parse_size("128x128")`,
refusing with a `ParseError`, a `ValueError` with a `code`, `template` and `params`, as holds,
repeats and durations that do not read or do not fit the frames are.

## Tests

```powershell
uv run pytest
```

The suite covers the duration maths directly — patterns, holds, repeats,
precedence, and what GIF rounds them to — then builds all three formats over
folders of generated PNGs and reads the delays, the frame count and the
palettes back off disk.
