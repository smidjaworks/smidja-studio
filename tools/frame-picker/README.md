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

# Never keep a frame a quick move smeared
uv run pick-frames frames/capture --unique --skip-blur

# One frame per shot, sixteen at most, somewhere else
uv run pick-frames frames/capture --scenes --max 16 -o out/contact

# No grouping at all, just every fifth frame
uv run pick-frames frames/capture --every 5

# The eight frames that say a walk best, from one round of it
uv run pick-frames frames/walk --count 8 --loop
```

### Picking by hand

The pipeline decides by arithmetic; a person with eyes on the frames decides
better. asset-workbench's pick step (the page
[`sprite-workbench`](../../libs/sprite-workbench/README.md) provides) serves the same
grouping — every frame as a thumbnail, the run it falls into, and
the frame each run would give up — with the grouping knobs in the page,
regrouping while you look. Click frames to keep them, or start from the
suggestions with one button and take away from there. Save writes the picks
and their manifest exactly as the pipeline would, with the grouping recorded
as advice rather than the deciding hand:

```powershell
uv run --project ../../apps/asset-workbench asset-workbench
```

then **open and start from frames or video** with `frames/capture`.

## Examples

[`examples/`](examples/README.md) works through the flags above against
`examples/input`, sixteen consecutive frames of the sample clip in which the
character moves twice and stands still for the rest. `pwsh examples/run.ps1` or
`bash examples/run.sh` runs the lot.

## How it picks

Frames run through a fixed pipeline, and every stage is off by default:

```
collect -> --every -> --min-sharpness -> group -> --skip-blur -> --pick -> --max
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

Either way the test that ends a run is an interface, and a library caller can
hand in one of their own: see [grouping by your own rule](#grouping-by-your-own-rule).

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

### Skipping blur

Grouping keeps whatever differs, and nothing differs more from its neighbour
than a frame a quick move smeared. With `--compare last` every frame of the move
starts a run of its own, and the frame that opens the still stretch after it is
the one still settling, so `--pick first` keeps exactly the blurred frames and
`--pick sharpest` cannot help a run of one.

`--skip-blur` works after grouping, on the runs, with a score of its own. Every
frame is measured once for blur as well as sharpness, after Crete-Roffet et al.
(2007): blur the picture again and see how little of the difference between
neighbouring pixels that takes away, against the differences there were. A
crisp edge loses most of it; a smeared one has little left to lose. The score
runs from 0 crisp to 1 smeared and, unlike the variance of the Laplacian, does
not grow with how many edges the picture holds: a small figure and a busy one,
both in focus, score alike. Sharpness alone takes a plainer picture for a
blurrier one.

A frame scoring more than `--blur-margin` (default `0.03`) above the crispest
frame of its own run is never the one kept: that catches the frames opening a
run while the subject settles. A frame alone in its run is a moment that did
not hold, and it is measured against the nearest run of two or more frames on
each side too, the held poses it came from and went to: that catches the move
itself, and such a run, nothing but blur, gives up nothing. Footage where every
frame is a run of its own has no held pose and keeps everything. On
a 124-frame clip of a character the default `--unique` keeps frames 0, 18, 19, 20, 40, 41
and 42, six of them mid-move (blur 0.40 to 0.44, against 0.35 to 0.38 for the
held poses); with `--skip-blur` it keeps 0, 22 and 45, the three poses.

Within one shot a blink or a new prop moves the score by about 0.01; a smear
adds 0.04 to 0.09 on 640-pixel frames, and 0.03 sits between. Small frames
score closer together, since a smear there covers less than a pixel: the
128-pixel example frames want `--blur-margin 0.01`. A move that is the
animation (a jump, a swing) is worth a look with it off. Passing
`--blur-margin` on its own turns `--skip-blur` on.

### Picking a set number

Grouping keeps whatever differs, so how many frames it leaves depends on the footage. An
animation is planned the other way round: a walk is eight frames, and the question is which
eight. `--count N` answers that, in place of everything from grouping on:

```
collect -> --every -> --min-sharpness -> --range -> one round (--loop) -> --count
```

- Poses are compared on 64-pixel copies, over the pixels that move somewhere in the clip, so a
  small figure on a large plain ground counts as much as a big one. Unlike the hash, this sees
  a walk's legs.
- With `--loop` the movement repeats, and the frames come from one round of it: the shortest
  stretch after which the frames match the ones before. The step from the last frame back to the
  first counts like any other. When no round is found the whole folder is taken as one, and the
  command says so.
- The stretch is cut into N neighbouring parts, wherever that leaves the least unsaid, and each
  part gives up the frame that tells it best. A held pose is one part however long it lasts, and
  an extreme keeps a part of its own. Without `--loop` the first and last poses are always kept.
- Quality only chooses between frames of the same pose: a clearly crisper one wins. A blurred
  frame that is the only one of its pose, the middle of a swing, stays.
- When two frames in a row would show the same pose, fewer than N come back, never a repeat.

`--range A-B` picks from those frames only, counted from 0 with both ends in it: for one jump of
two, or a round the search missed. `--count` does not go with `--unique`, `--scenes`, `--pick`,
`--skip-blur` or `--max`.

A stretch longer than 240 frames is thinned evenly first. Scenery that moves with the camera
counts as movement, so this wants footage of a figure on a still ground.

## Options

| flag                | default                 |                                                                  |
| ------------------- | ----------------------- | ---------------------------------------------------------------- |
| `input`             | —                       | the folder of frames                                             |
| `-o, --output`      | `picked/<folder name>/` | output directory                                                 |
| `--recursive`       | off                     | also pick from subfolders                                        |
| `--sort`            | `natural`               | `natural`, `name`, `mtime` or `none`                             |
| `--every`           | —                       | consider only every Nth frame                                    |
| `--unique`          | off                     | group near-duplicates and keep one of each                       |
| `-t, --threshold`   | `5`                     | hash distance that ends a run, 0-64; implies `--unique`          |
| `--compare`         | `last`                  | `last`, `first` or `all`                                         |
| `--scenes`          | off                     | end a run on a scene cut                                         |
| `--scene-threshold` | `0.25`                  | histogram distance that counts as a cut, 0-1; implies `--scenes` |
| `--pick`            | `first`                 | `first`, `middle` or `sharpest` frame of each run                |
| `--min-sharpness`   | —                       | drop frames blurrier than this outright                          |
| `--skip-blur`       | off                     | never keep a frame blurrier than the frames near it              |
| `--blur-margin`     | `0.03`                  | blur above the crispest nearby frame, 0-1; implies `--skip-blur` |
| `--max`             | —                       | keep at most this many, spread evenly                            |
| `--count`           | —                       | the N frames that say the movement best, instead of grouping     |
| `--loop`            | off                     | with `--count`: pick from one round of a repeating movement      |
| `--range`           | the whole folder        | with `--count`: pick from frames `A-B` only, counted from 0      |
| `--dry-run`         | off                     | report the pick, write nothing                                   |
| `--force`           | off                     | write into a non-empty output directory, replacing the last pick |
| `-q, --quiet`       | off                     | no progress or summary output                                    |

## Output

```
picked/capture/
  frame_000000_t0.000s.png
  frame_000024_t1.000s.png
  manifest.json
```

A folder that is not empty is refused without `--force`. With it, the picks an earlier run left
there (those its `manifest.json` lists) are replaced by the new ones, so tightening a setting
does not leave the last pick's frames between them. Any other file stays, and a
note counts the pictures no manifest says this command wrote, as a run that was stopped leaves them.
The summary, and `--dry-run`, say how many files of the last run go. Refused with `--force` too: the
folder the frames are read from, or one inside it with `--recursive`, and a folder whose
`manifest.json` is another command's.

Picks keep their source filename, so a frame extracted by `frame-extractor`
still carries its frame number and timestamp all the way through.
`manifest.json` records the source folder, the settings used, and one entry per
pick:

```json
{
  "source": { "folder": "../../frames/capture", "frames_found": 124, "recursive": false, "sort": "natural" },
  "settings": {
    "every": null,
    "unique": { "kind": "hash-distance", "threshold": 5, "compare": "last" },
    "pick": "sharpest", "min_sharpness": null, "skip_blur": null, "max": null
  },
  "frames_scanned": 124,
  "frames_picked": 13,
  "frames": [
    { "file": "frame_000024_t1.000s.png", "source": "../../frames/capture/frame_000024_t1.000s.png",
      "index": 24, "hash": "9f3c1d0e5a2b7c40", "sharpness": 182.4, "group": 3, "group_size": 5 }
  ]
}
```

`source.folder` and each frame's `source` are `/`-separated and seen from the manifest's own
folder (here `picked/capture`), absolute only when no relative path reaches them (another
drive), so a manifest names no drive or home folder and reads the same on any system.

`settings.unique` is the grouping test as it was configured, so a manifest says
exactly how its picks were reached. It is `null` when nothing grouped.

A `--count` run records what was asked and where it picked from; each pick's `group_size` is
how many frames of that stretch it stands for, so also how long its pose lasted:

```json
{ "every": null, "min_sharpness": null, "count": 8, "loop": true, "range": [38, 61], "range_from": "cycle" }
```

`range_from` is `cycle` (a round found), `given` (`--range`) or `whole`.

A hand-picked run records its settings differently, because the grouping was
advice rather than the deciding hand. It comes out of
the pick page ([sprite-workbench](../../libs/sprite-workbench/README.md)'s, run by
asset-workbench):

```json
{
  "mode": "manual",
  "suggestions": {
    "unique": { "kind": "hash-distance", "threshold": 5, "compare": "last" },
    "pick": "first", "every": null, "min_sharpness": null, "skip_blur": 0.03, "max": null
  }
}
```

`suggestions` says what the page was suggesting when Save was pressed, and
each frame entry still carries the `group` and `group_size` it had under
that grouping.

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

`group_frames`, `picks_from_runs`, `blurred_frames`, `representative` and
`write_selected` are the pipeline in pieces — `write_selected` takes an explicit list of picks,
which is what anything with its own idea of a selection wants. The pieces are
what sprite-workbench's pick page runs on: it measures the folder once,
regroups under knobs turned in the browser, and hands the clicked frames to
`write_selected`.

`pick_count` and `write_count` are the same pair for a set number of frames. On frames already
measured, `pick_poses` does the choosing and reads nothing, and `find_cycle` finds the round.

### Grouping by your own rule

What ends a run is the only judgement in the pipeline, and it is an interface.
`--unique` builds a `HashDistance`, `--scenes` builds a `SceneCut`, both
together build an `AnyOf` of the two, and `uniqueness=` takes one of your own
instead:

```python
from frame_picker import Uniqueness, pick_frames


class BottomHalf(Uniqueness):
    """Only the ground matters; ignore whatever the sky is doing."""

    def breaks_run(self, frame, run):
        return crop_hash(frame.path) != crop_hash(run[-1].path)


picks = pick_frames("frames/capture", uniqueness=BottomHalf(), pick="sharpest")
```

`breaks_run` is the only method that has to be written. `run` is the run being
built, never empty and in frame order, so `run[-1]` is the frame immediately
before this one and `run[0]` is the one that opened the run.

Two more methods carry defaults. `repeats(frame, kept)` sees the representative
of each run once the grouping is done and drops the ones that have been kept
before, which is how `--compare all` catches footage that pans away and pans
back; by default nothing is a repeat. `describe()` is what the manifest records
under `settings.unique`, and defaults to the class name.

Every frame is measured before any of this is called, so a test works on
`FrameStats` — a 64-bit perceptual hash, a sharpness score, a blur score and a
colour histogram — and pays nothing for the frames it compares. One that needs
something else, as the sketch above does, opens the file itself and pays for it
on every frame. `uniqueness=` cannot be combined with `unique=` or `scenes=`;
pass `AnyOf(BottomHalf(), SceneCut())` to run yours alongside a stock one.

## Tests

```powershell
uv run pytest
```

The suite builds its own folder of five shots with six near-identical frames
each, one of them planted in focus, and checks that the pick finds them; and a
pose, a smeared move and the next pose, and checks that skipping blur keeps the
two poses and never the smear. The
command runs as a subprocess in the tests, asserting on the exit code and
stderr.
