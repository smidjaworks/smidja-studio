# animation-builder examples

`input/` holds the seven cutouts `remove-background` produced from
a short clip of a character: 128x128 RGBA, the character keyed off its white
background with `-m halo -t 24`, which repaints the pale rim a plain key leaves along
the outline. GIF's one-bit alpha keeps every edge pixel or none, so a rim left there
would show as a white dotted line round her on a dark page.
`packed/` is the same seven packed by `sprite-packer` (example 8).

`result/fox.gif` and `result/fox.json` are example 2's output, committed so the
animation can be played without running anything.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. What would it build?

```powershell
uv run build-animation examples/input --dry-run
```

```
7 frames, 560ms, gif 128x128, loops forever
dry run: nothing written

note: gif stores delays in hundredths of a second, so 7 of 7 frames moved and the
      animation runs 560ms rather than 581ms. For exact timing:
        build-animation <folder> --format webp
```

A dry run does all the reading and all the arithmetic and stops just short of the
encoder, so the advice arrives before the file does. What the note is about is
example 2.

## 2. The default

```powershell
uv run build-animation examples/input -o examples/out/fox.gif
```

```
7 frames, 560ms, gif 128x128, loops forever
written to examples\out\fox.gif and examples\out\fox.json

note: gif stores delays in hundredths of a second, so 7 of 7 frames moved and the
      animation runs 560ms rather than 581ms. For exact timing:
        build-animation <folder> --format webp
```

This is `result/fox.gif`. Twelve frames per second is 83.3ms each, GIF can only
store whole hundredths, and 83 rounds to 80 — so every frame lost 3ms and the
animation is 21ms short. The tool says so rather than let you find out later.
Nothing here is wrong; it is simply what GIF can hold.

The seven frames are not evenly spaced moments of the clip, because `pick-frames`
chose them by content. Played back at a flat 12 fps the result is a rough
flip-through rather than the original motion, which is the usual trade for a
seven-frame sprite animation.

## 3. Slower, holding the last frame

```powershell
uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/held.gif
```

```
7 frames, 1180ms, gif 128x128, loops forever
written to examples\out\held.gif and examples\out\held.json

note: gif stores delays in hundredths of a second, so 6 of 7 frames moved and the
      animation runs 1180ms rather than 1150ms. For exact timing:
        build-animation <folder> --format webp
```

`--fps 8` sets every frame to 125ms, then `--hold` overrides single frames
afterwards — so six frames at 125ms and a last one at 400ms, which reads as a
beat at the end of the loop rather than a hard cut back to the start. Use `last`
rather than `-1`, which argparse reads as a flag.

## 4. The same timing, exactly

```powershell
uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/exact.webp
```

```
7 frames, 1150ms, webp 128x128, loops forever
written to examples\out\exact.webp and examples\out\exact.json
```

1150ms, which is 6x125 + 400 with nothing rounded, and no note. WebP stores
millisecond delays and full alpha, so nothing has to be approximated.

That costs something. The same seven frames, at the same timing, in each format
this tool writes:

| command                 | file          | bytes   |                                       |
| ----------------------- | ------------- | ------- | ------------------------------------- |
| `-o lossy.webp --lossy` | webp, lossy   | 30,994  | smallest, and softens the flat colour |
| `-o held.gif`           | gif           | 63,692  | 256 colours, 1-bit alpha, 10ms steps  |
| `-o exact.webp`         | webp lossless | 123,462 | exact timing, full alpha, every pixel |
| `-o apng.png`           | apng          | 167,541 | the same, and always the largest      |

WebP is only the small one when `--lossy` is in play. Lossless, it is twice the
GIF, because the GIF is throwing away colour to get there. Pick GIF for reach,
lossless WebP when the alpha edge matters, and `--lossy` when neither does.

The format comes from the suffix. `--format webp` on a file called `.gif` is an
error rather than an override, on the grounds that one of the two is a typo and
guessing which would be rude.

## 5. A rhythm spelled out

```powershell
uv run build-animation examples/input --durations 80x3,400,80x3 -o examples/out/rhythm.gif
```

```
7 frames, 880ms, gif 128x128, loops forever
written to examples\out\rhythm.gif and examples\out\rhythm.json
```

`80x3,400,80x3` is seven durations for seven frames, with the fourth held. No
note this time: 80 and 400 are already whole hundredths, so nothing moved. The
sidecar lays the timeline out:

| frame | duration_ms | effective_ms | start_ms |
| ----- | ----------- | ------------ | -------- |
| 0     | 80          | 80           | 0        |
| 1     | 80          | 80           | 80       |
| 2     | 80          | 80           | 160      |
| 3     | 400         | 400          | 240      |
| 4     | 80          | 80           | 640      |
| 5     | 80          | 80           | 720      |
| 6     | 80          | 80           | 800      |

`duration_ms` is what was asked for and `effective_ms` is what the file holds.
Where a GIF rounds, those two part company and the gap is the note's whole
argument.

## 6. There and back again

```powershell
uv run build-animation examples/input --boomerang --scale 2 --fps 10 -o examples/out/pingpong.gif
```

```
12 frames, 1200ms, gif 256x256, loops forever
written to examples\out\pingpong.gif and examples\out\pingpong.json
```

Twelve frames from seven: the return leg leaves out both ends, so neither the
first nor the last frame is shown twice in a row as the loop turns around. The
sidecar's `source_index` shows the path — 0 1 2 3 4 5 6 5 4 3 2 1 — and each
frame is loaded once however many times it plays.

`--scale 2` doubles it to 256x256 with nearest-neighbour resampling, which keeps
the pixel edges hard. Scaling **down** with nearest drops whole rows and columns
and looks ragged on anything but pixel art, so the tool suggests `--resample
lanczos` when it sees that combination.

## 7. A frame that plays twice

```powershell
uv run build-animation examples/input --fps 8 --repeat 3=2 -o examples/out/repeated.gif
```

```
8 frames, 1040ms, gif 128x128, loops forever
written to examples\out\repeated.gif and examples\out\repeated.json

note: gif stores delays in hundredths of a second, so 8 of 8 frames moved and the
      animation runs 1040ms rather than 1000ms. For exact timing:
        build-animation <folder> --format webp

note: only 7 of 8 frames reached the file. Frames identical to the one
      before them are merged by the encoder, and their time added to it.
```

`--repeat 3=2` puts frame 3 in the sequence twice, each copy at the 125ms the
`--fps 8` gave it: eight frames played, seven images in the folder. The count in
the first line is what was asked for; the second note says where the eighth went
— a repeated frame is identical to its twin, and GIF folds the copy back into
one 250ms frame. WebP merges it the same way, at exact timing. APNG is the one
format that keeps every copy:

```powershell
uv run build-animation examples/input --fps 8 --repeat 3=2 -o examples/out/repeated.png
```

```
8 frames, 1000ms, apng 128x128, loops forever
written to examples\out\repeated.png and examples\out\repeated.json
```

Eight stored frames and no note, so a sequence that needs its duplicates on disk
as duplicates is an APNG.

## 8. One of a packed sheet's animations

`packed/fox.png` is the seven frames packed by `sprite-packer` with three named animations in its
atlas (`packed/fox.json`): `idle` plays frames 0-2 at 125ms, `run` plays 3, 4, 5, 4 at 80, 80, 120 and
80ms, and `hurt` holds frame 6 once.

```powershell
uv run build-animation examples/packed/fox.png --animation run --format webp -o examples/out/fox.run.webp
```

```
4 frames, 360ms, webp 128x128, loops forever
written to examples\out\fox.run.webp and examples\out\fox.run.json

note: the whole animation lasts 360ms, which reads as a flicker.
      Slow 'run' down where it is timed, in the sheet's atlas.

note: the loop jumps from frame_000040_t1.667s back to frame_000030_t1.250s (0.14 against
      0.06 for a typical step). Leave the last frame out of the animation if it is
      a step too many, or play it there and back so it closes:
        build-animation <sheet> --animation run --boomerang
```

The four frames and their timing come from the atlas, so `--fps` and friends are refused beside
`--animation`. The notes point at the atlas too: that is where `run` is timed.

