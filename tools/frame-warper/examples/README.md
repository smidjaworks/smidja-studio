# frame-warper examples

`input/` holds two drawings made for these examples, each in a folder of its own: a rug seen from
straight above (256x256) and a sign seen from straight in front (256x128), both drawn in large
square pixels.

Run every example:

```powershell
powershell -File examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. A rug on the floor

```powershell
uv run warp-frames examples/input/rug --floor 3x3 --tile 120x60 -o examples/out/floor
```

```
1 picture laid on the floor over 3x3 tiles: 360x180
written to examples\out\floor
```

The square became a diamond twice as wide as it is high, three tiles along each wall. It holds the
rug's own five colours and no others.

## 2. A sign on the left wall

```powershell
uv run warp-frames examples/input/sign --wall left --wide 1.5 --tile 120x60 -o examples/out/left
```

```
1 picture hung on the left wall, 1.5 tiles wide: 90x100
written to examples\out\left
```

Its upright edges are still upright; its top and bottom edge rise with the wall, 45 pixels over its
90. The height, 55 pixels, follows from the drawing's shape.

## 3. The same sign on the right wall

```powershell
uv run warp-frames examples/input/sign --wall right --wide 1.5 --tile 120x60 -o examples/out/right
```

```
1 picture hung on the right wall, 1.5 tiles wide: 90x100
written to examples\out\right
```

The word on it reads the right way here too. A mirrored copy of the left one would not.

## 4. Four corners of your own

```powershell
uv run warp-frames examples/input/sign --corners 0,20 90,0 90,60 0,88 -o examples/out/corners
```

```
1 picture pulled to four corners, from 0,0 on: 90x88
written to examples\out\corners
```

The left edge is 68 pixels high and the right one 60, so the sign goes off into the distance and
its letters get smaller to the right.

## 5. The rug made straight again

```powershell
uv run warp-frames examples/out/floor --from 180,0 360,90 180,180 0,90 --to 256x256 -o examples/out/flat
```

```
1 picture made flat: 256x256
written to examples\out\flat
```

The four corners are the ones the first example wrote into its `manifest.json`. The rug is square
again, with steps in its lines: what the tilt left out does not come back.
