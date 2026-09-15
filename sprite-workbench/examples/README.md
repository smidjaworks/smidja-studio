# sprite-workbench examples

`input/` holds the same sixteen consecutive frames as frame-picker's
examples — source frames 16 to 31 of `samples/fox-girl.mp4`, downscaled to
128x128, two moves and a still stretch — so the two examples folders tell one
story about one piece of footage.

The workbench is a click-through, so the runner drives the HTTP endpoints the
pages use, over one session. Run it:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. One session, three stages

```powershell
uv run sprite-workbench examples/input --no-browser --port 31290 -o examples/out --force
```

serves the three pages and reports each save in the words its own tool would
use. With nobody clicking, the runner does what a person would:

```
serving 16 frames from examples\input at http://127.0.0.1:31290/?stage=pick (Ctrl+C to stop)

4 of 16 frames
written to examples\out\picked\input

4 sprites packed into 258x258 (grid, 2x2 of 128x128 cells, 98% used)
written to examples\out\sheets\input.png and examples\out\sheets\input.json

4 frames, 790ms, gif 128x128, loops forever
written to examples\out\anims\input.gif and examples\out\anims\input.json

note: gif stores delays in hundredths of a second, so 3 of 4 frames moved and
      the animation runs 790ms rather than 775ms. For exact timing:
        build-animation <folder> --format webp
```

## 2. The chain, as the page first sees it

`GET /state.json` is what the tabs read: which folder each stage is on, and
how many frames it holds.

```
pick      16 frames  examples\input
pack      16 frames  examples\input
animate   16 frames  examples\input
```

## 3. The pick page

Regrouped at `-t 10` — the loose grouping from frame-picker's example 3 —
the sixteen frames fall into two runs: before the first move, and everything
after. The runner then keeps frames 0, 2, 3 and 15 by hand: the two mid-move
moments, and the last of the still stretch where the pipeline took the first.
frame-picker's example 5 tells the same story from its side.

```
the 16 frames fall into 2 runs
saved 4 picks
```

Saving re-aims the later stages at `examples\out\picked\input` on the spot,
which is why the pack and animate steps that follow read four frames, not
sixteen.

## 4. The pack page

Grid of two columns, 2px padding, transparent borders trimmed:

```
4 sprites, 258x258, 98% used
```

Four 128x128 cells plus padding make 258x258, and trimming pulled the frames'
transparent edges in until nearly the whole sheet is sprite. Save writes the
sheet and the atlas — `pack-sprites examples/out/picked/input -c 2 --padding
2 --trim` would have written the same pair.

## 5. The animate page

At 8 fps with the last frame held 400ms, the plan is computed before
anything is encoded:

```
4 frames, 790ms
gif stores delays in hundredths of a second, so 3 of 4 frames will move and the animation runs 790ms rather than 775ms. webp keeps exact timing.
```

Save is the only step that encodes, and the note survives into the command's
own report: the file runs 790ms, not the 775ms asked for, because GIF counts
in hundredths of a second. `--format webp` keeps exact timing.

## What landed

```
examples/out/
  picked/input/       frame_000016_t0.667s.png, frame_000018_t0.750s.png,
                      frame_000019_t0.792s.png, frame_000031_t1.292s.png,
                      manifest.json
  sheets/input.png    the sheet, 258x258
  sheets/input.json   the atlas
  anims/input.gif     the animation, 790ms
  anims/input.json    its manifest
```

Every manifest is the one its own tool writes — a hand-picked manifest calls
itself `"mode": "manual"` — so the chain can be resumed from any of these
folders by the command line tools, or by another workbench session.
