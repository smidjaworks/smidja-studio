# frame-picker

frame-picker thins a folder of frames down to the ones worth keeping. A video gives hundreds of stills, and most of them are the frame before again. This tool finds the few that really differ: it gathers neighbouring frames that look alike into a group and keeps one frame from each group, the sharpest one if you ask.

It sits in the middle of the sprite chain. [`frame-extractor`](tool-frame-extractor.md) fills a folder with frames, frame-picker thins it, and [`background-remover`](tool-background-remover.md) or [`sprite-packer`](tool-sprite-packer.md) takes the smaller folder from there. It writes the kept frames to a new folder with a `manifest.json` that says which frame each pick stands for and why.

If you already know which frames you want, and in which order, [`frame-sequencer`](tool-frame-sequencer.md) takes exactly those. If you would sooner choose with your own eyes, Smidja Studio's [pick](app-pick.md) shows the same groups as thumbnails and lets you click the frames to keep.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/frame-picker
uv sync
```

Then run the commands below from that folder.

## A first run

Ask first how many frames would be kept. `--dry-run` copies nothing, so it is a cheap way to try settings. Here it is on the sixteen sample frames that come with the tool:

```
uv run pick-frames examples/input --unique --dry-run
```

```
4 of 16 frames
dry run: nothing written
```

Then pick for real, on your own folder:

```
uv run pick-frames frames/capture --unique
```

The kept frames are copied to `picked/capture/`, a folder named after the one you gave. `-o` names another folder. Your original frames are not touched.

To try other settings into the same folder, add `--force`. The frames the last pick put there are then replaced by the new ones, and your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, the frames it had written stay too, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your frames are read from (or one inside it, with `--recursive`), and one that holds the `manifest.json` of another tool.

## How frames are grouped

Nothing is grouped until you ask. There are two ways to group, and you can use both at once.

`--unique` groups near-duplicates. The tool reduces each frame to a tiny fingerprint of how it looks, which ignores compression noise and a one-pixel wobble but notices the subject moving. A frame starts a new group when its fingerprint differs from the one before by more than the threshold, `-t`. A threshold of 0 groups only frames that are identical in miniature, 2 is strict, 5 is the default and a good start, and 10 is loose. Giving `-t` alone turns `--unique` on, so you need not write both.

`--scenes` starts a new group at a hard cut, where the colours of the picture change all at once. `--scene-threshold` (0 to 1, default 0.25) says how big a change counts as a cut, and giving it alone turns `--scenes` on. Use it for footage with several shots, when you want one frame per shot.

With both, a group ends on whichever notices a change first.

To find out whether the threshold suits your footage, look at `group_size` in the manifest, which says how many frames each pick stands for. If every group has one frame, the threshold is too tight. One enormous group means it is too loose.

`--compare` decides what each frame is measured against:

| `--compare` | Measured against                                                                                                 |
| ----------- | ---------------------------------------------------------------------------------------------------------------- |
| `last`      | the frame just before it, so a group ends when something moves between neighbours (the default)                  |
| `first`     | the frame that opened the group, so a slow drift ends the group once it has moved far enough from where it began |
| `all`       | as `first`, and a group that repeats one already kept is dropped, for footage that moves away and comes back     |

## Which frame of a group is kept

`--pick` chooses the one frame each group gives: `first` (the default), `middle`, or `sharpest`. `sharpest` is usually what you want from video. The frames of a group show the same thing, but some of them caught motion blur, and this takes the crispest:

```
uv run pick-frames examples/input --unique --pick sharpest -o examples/out/picked
```

```
4 of 16 frames
written to examples\out\picked
```

## Skipping blurred frames

Grouping keeps what differs, and nothing differs more from the frame before it than a frame a quick move smeared. Each frame of a fast move starts a group of its own, so it is kept whatever `--pick` says, and the frame that opens the still pose after the move is often still settling, which is the one `first` keeps. `--skip-blur` stops that (here `--blur-margin`, explained below, turns it on):

```
uv run pick-frames examples/input --unique --blur-margin 0.01 -o examples/out/sharp
```

```
2 of 16 frames
written to examples\out\sharp
```

It gives every frame a blur score, from 0 for crisp to 1 for smeared: how little blurring the frame a second time softens its edges. Unlike sharpness, the score does not grow with how much the picture holds. A frame scoring more than `--blur-margin` (0.03 unless you say) above the crispest frame of its own group is never the one kept. A frame alone in its group is also compared with the nearest group of two or more frames on each side, the poses it came from and went to; when it is that much blurrier, its group gives up nothing: it is a move passing through, and the groups either side hold its two ends. Giving `--blur-margin` alone turns `--skip-blur` on.

The sample frames are only 128 pixels wide, where a smear covers less than a pixel and scores less, so the command above lowers the margin to 0.01. `--unique` alone keeps four frames there, three of them mid-move; with the lower margin it keeps the two poses. On full-size video frames the default is the one to start from.

The comparison is with the frames nearby, so footage that is soft all the way through keeps its frames, and so does footage where every frame is a group of its own: there is no held pose to be blurrier than. Unlike `--min-sharpness`, which needs a number that suits each clip, the margin only changes with the size of the frames. Leave it off when the move is what you want, such as a fast swing whose every frame is smeared.

## A set number of frames

Sometimes you know the number you want: a walk of eight frames, say. `--count` picks that many, the ones that say the movement best, instead of grouping:

```
uv run pick-frames frames/walk --count 8 --loop
```

`--loop` says the movement repeats, as a walk, a run or an idle does. The frames then come from one round of it, and the last leads back to the first. Leave it off for a movement that happens once, such as a jump: the first and the last pose are then always kept.

`--range 10-40` picks from those frames only, counted from 0 with both ends in it. Use it when the clip holds two jumps and you want one, or when `--loop` missed the round you see.

`--count` does not go with `--unique`, `--scenes`, `--pick`, `--skip-blur` or `--max`; the tool says so and stops. You may get fewer frames than you asked for when the movement does not hold that many different poses. It works best on a figure moving over a still background, since scenery that moves counts as movement too.

## Other ways to thin

- `--every N` looks at only every Nth frame. It works without any grouping (`--every 5` alone keeps every fifth frame), but it picks by counting and not by looking, so it can miss a quick movement and keep several copies of a still pose.
- `--min-sharpness` drops frames blurrier than a value, whatever group they are in.
- `--max N` keeps at most N frames, spread evenly over what the other steps kept.

These run in a fixed order: every Nth frame, then the sharpness floor, then grouping, then skipping blur, then the pick from each group, then the maximum. With `--count`, the frames are picked right after the sharpness floor, and the rest is left out.

```
uv run pick-frames frames/capture --scenes --max 16 -o out/contact
```

## Options

| Option              | Default            | Meaning                                                        |
| ------------------- | ------------------ | -------------------------------------------------------------- |
| `input`             |                    | the folder of frames                                           |
| `-o, --output`      | `picked/<folder>/` | the output folder                                              |
| `--recursive`       | off                | include subfolders                                             |
| `--sort`            | `natural`          | frame order: `natural`, `name`, `mtime`, `none`                |
| `--count`           |                    | pick this many frames that say the movement best               |
| `--loop`            | off                | with `--count`: the movement repeats, pick one round           |
| `--range`           |                    | with `--count`: only these frames, such as `10-40`             |
| `--every`           |                    | consider only every Nth frame                                  |
| `--unique`          | off                | group near-duplicates and keep one of each                     |
| `-t, --threshold`   | 5                  | how different a frame must be to end a group, 0 to 64          |
| `--compare`         | `last`             | `last`, `first`, `all`                                         |
| `--scenes`          | off                | end a group at a scene cut                                     |
| `--scene-threshold` | 0.25               | how big a change counts as a cut, 0 to 1                       |
| `--pick`            | `first`            | `first`, `middle` or `sharpest` frame of each group            |
| `--min-sharpness`   |                    | drop frames blurrier than this                                 |
| `--skip-blur`       | off                | never keep a frame blurrier than the frames near it            |
| `--blur-margin`     | 0.03               | how much blurrier than the frames near it is blurred           |
| `--max`             |                    | keep at most this many, evenly spread                          |
| `--dry-run`         | off                | report the picks, write nothing                                |
| `--force`           | off                | write into a folder that is not empty, replacing the last pick |
| `-q, --quiet`       | off                | no progress or summary; errors still print                     |

## What it writes

```
picked/capture/
  frame_000000_t0.000s.png
  frame_000024_t1.000s.png
  manifest.json
```

Picked frames keep their file names, so a frame that came from `extract-frames` still carries its frame number and time.

`manifest.json` records the folder the frames came from, the settings used, how many frames were looked at and how many kept, and one entry per pick: its file, its sharpness, which group it belongs to and how many frames that group had.

The examples page walks through these settings on the sixteen sample frames, with the frames each one kept.
