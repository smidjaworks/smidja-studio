# frame-placer examples

`input/` holds the seven cutouts frame-sizer's examples use: 128x128 RGBA, the character keyed off
its white background, each frame still on its full canvas.

Run every example:

```powershell
powershell -File examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. A place for each frame

```powershell
uv run place-frames examples/input --size 100x100 --at 8,0 8,2 8,6 8,8 8,10 8,14 8,20 -o examples/out/followed
```

```
7 frames cut to 100x100 at 7 places
written to examples\out\followed
```

The box is the same size in every frame and moves down from frame to frame, so what it follows
stays where it is on the sheet. `examples/out/followed/manifest.json` says where each one was:

```json
{"source": "frame_000005_t0.208s.png", "file": "frame_000005_t0.208s.png", "at": [8, 0], "from": [128, 128], "to": [100, 100]}
```

## 2. One place for every frame

```powershell
uv run place-frames examples/input --size 112x128 --at 8,0 -o examples/out/one
```

```
7 frames cut to 112x128 at 8,0
written to examples\out\one
```

## 3. Room on every side

```powershell
uv run place-frames examples/input --size 140x140 --at=-6,-6 -o examples/out/room
```

```
7 frames cut to 140x140 at -6,-6
note: 7 box(es) reach past their frame; what lies there is see-through
written to examples\out\room
```

The box starts six pixels outside the frame and is twelve larger, so every frame gets a see-through
edge of six. A place that starts with a minus is joined with `=`, or it would read as a flag.
