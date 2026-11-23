# frame-picker examples

`input/` holds 16 consecutive frames — source frames 16 to 31, the stretch from
0.667s to 1.292s of `samples/fox-girl.mp4`, downscaled to 128x128. The
character moves twice in that stretch and stands still for the rest of it, which
is exactly the shape the picker exists for.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. How many would survive?

```powershell
uv run pick-frames examples/input --unique --dry-run
```

```
4 of 16 frames
dry run: nothing written
```

Nothing is copied, so this is the cheap way to find a threshold that suits the
footage before committing to it.

## 2. One frame per run, the crispest of each

```powershell
uv run pick-frames examples/input --unique --pick sharpest -o examples/out/picked
```

```
4 of 16 frames
written to examples\out\picked
```

```
frame_000016_t0.667s.png
frame_000018_t0.750s.png
frame_000019_t0.792s.png
frame_000030_t1.250s.png
```

Twelve of the sixteen frames were the frame before them again. The manifest says
which stood in for what:

| pick     | group | group_size | sharpness |
| -------- | ----- | ---------- | --------- |
| `000016` | 0     | 2          | 6741.4    |
| `000018` | 1     | 1          | 4981.4    |
| `000019` | 2     | 1          | 4162.1    |
| `000030` | 3     | 12         | 6694.9    |

Frames 18 and 19 each stand alone, because the character is mid-move and every
frame differs from its neighbour. Frame 30 speaks for twelve: the pose has
settled and nothing changes again before the window ends. That spread is the
quickest way to tell whether a threshold is doing anything — all ones means it
is too tight, one enormous group means it is too loose.

`--pick sharpest` is what makes a group of twelve worth having. The twelve are
the same picture, but some of them caught motion blur, and 6694.9 is the
crispest of them rather than whichever happened to come first.

## 3. Group harder

```powershell
uv run pick-frames examples/input -t 10 --pick sharpest -o examples/out/loose
```

```
2 of 16 frames
written to examples\out\loose
```

```
frame_000016_t0.667s.png
frame_000030_t1.250s.png
```

`-t` is a distance between two 64-bit perceptual hashes. At the default of 5 the
move from 16 to 19 was three separate moments; at 10 the whole move is one, and
the window collapses to before and after. Passing `-t` on its own turns
`--unique` on, so there is no need to write both.

## 4. No grouping at all

```powershell
uv run pick-frames examples/input --every 5 -o examples/out/every
```

```
4 of 16 frames
written to examples\out\every
```

```
frame_000016_t0.667s.png
frame_000021_t0.875s.png
frame_000026_t1.083s.png
frame_000031_t1.292s.png
```

The same count as example 2 and a worse set. Every fifth frame is arithmetic, so
it lands wherever it lands: the move at 18 and 19 is missed entirely, and three
of the four picks are the same still pose. Thinning by content beats thinning by
count on anything that does not move at a constant rate.

## 5. Skip the blurred frames of a move

```powershell
uv run pick-frames examples/input --unique --blur-margin 0.01 -o examples/out/sharp
```

```
2 of 16 frames
written to examples\out\sharp
```

```
frame_000016_t0.667s.png
frame_000022_t0.917s.png
```

Example 1 kept four, and three of them are the move: frames 18 and 19 stand
alone because each differs most from the frame before it, and frame 20 opens
the still stretch while the character is still settling. Those are the frames
the move smeared, which is why they differ most. `--skip-blur` gives each frame
a blur score (0 crisp, 1 smeared) and never keeps one more than the margin above
the crispest frame of its run; a frame alone in its run is measured against the
nearest run of two or more on each side too, the held poses:

| frame    | run | blur   | crispest nearby | above  |             |
| -------- | --- | ------ | --------------- | ------ | ----------- |
| `000018` | 1   | 0.2459 | 0.2309          | 0.0150 | blurred     |
| `000019` | 2   | 0.2597 | 0.2309          | 0.0288 | blurred     |
| `000020` | 3   | 0.2484 | 0.2332          | 0.0152 | blurred     |
| `000021` | 3   | 0.2460 | 0.2332          | 0.0128 | blurred     |
| `000022` | 3   | 0.2428 | 0.2332          | 0.0096 | kept, first |

Runs 1 and 2 are nothing but blur, so they give up no frame; run 3 gives up its
first frame close enough to its crispest. Even with `--pick first`, the
default, the smear is gone and the two poses either side of the move stay.

The margin here is 0.01, not the default 0.03. These frames are 128 pixels
wide, and at that size a smear covers less than a pixel, so the scores sit
close together: `--skip-blur` at its default keeps all four of example 1. On
the full 640-pixel clip the move's frames score 0.04 to 0.09 above the held
poses, and the default skips them. Passing `--blur-margin` on its own turns
`--skip-blur` on.

## 6. Picking by hand

Picking by hand is a page rather than a command: import this folder into
[asset-workbench](../../../apps/asset-workbench/README.md) as a frame set and its pick
step (sprite-workbench's pick page) shows the same thumbnails, the same runs
and the same suggestions. Keeping frames 0, 2, 3 and 15 there takes the two
mid-move moments and the last of the still stretch where example 2 took the
first. The manifest it writes is the one this tool reads: `"mode": "manual"`,
the grouping recorded under `suggestions`, honest that the grouping advised
and the clicks decided.

## Next

`background-remover` keys the white background off frames like these. Its
examples folder carries the seven frames this picker kept from the whole clip,
rather than the four from this 16-frame window.
