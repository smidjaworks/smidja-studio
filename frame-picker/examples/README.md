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

## 5. Picking by hand

```powershell
uv run pick-frames examples/input --ui
```

opens the folder in the browser: every frame a thumbnail, the run it falls
into as a `#group x size` badge, the frame each run would give up marked
`auto`, and the grouping knobs live in the page. Clicking picks, `use
suggestions` starts from the pipeline's answer, and Save writes the picks
and their manifest.

A click-through cannot be scripted, so the runner drives the HTTP endpoints
the page uses and keeps frames 0, 2, 3 and 15 — the two mid-move moments
and the last of the still stretch, where the pipeline took the first:

```powershell
uv run pick-frames examples/input --ui --no-browser --port 31287 -o examples/out/by-hand --force
```

```
serving 16 frames at http://127.0.0.1:31287/ (Ctrl+C to stop)
4 of 16 frames
written to examples\out\by-hand
{"written":4,"output":"examples\\out\\by-hand"}
```

```
frame_000016_t0.667s.png
frame_000018_t0.750s.png
frame_000019_t0.792s.png
frame_000031_t1.292s.png
manifest.json
```

The manifest calls itself `"mode": "manual"` and records the grouping under
`suggestions`, honest that the grouping advised and the clicks decided. Note
the last pick: frame 31, the end of the twelve-frame still stretch, standing
in for all of it exactly as frame 30 did in example 2 — the runs agree, the
hand picked a different representative.

## Next

`background-remover` keys the white background off frames like these. Its
examples folder carries the seven frames this picker kept from the whole clip,
rather than the four from this 16-frame window.
