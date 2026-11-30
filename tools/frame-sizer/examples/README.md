# frame-sizer examples

`input/` holds the seven cutouts `remove-background` produced from `samples/fox-girl.mp4`
(the same seven sprite-packer's examples pack): 128x128 RGBA, the character keyed off its white
background, each frame still on its full canvas.

Run every example:

```powershell
powershell -File examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. Which frames are off?

```powershell
uv run size-frames examples/input
```

```
frame                     height   drift
frame_000005_t0.208s.png     123   +3.4%
frame_000018_t0.750s.png     119   +0.0%
frame_000019_t0.792s.png     113   -5.0%
frame_000030_t1.250s.png     120   +0.8%
frame_000040_t1.667s.png     114   -4.2%
frame_000041_t1.708s.png     115   -3.4%
frame_000067_t2.792s.png     120   +0.8%
median 119px, flag 10%: none off
```

The table goes to stdout and the last line to stderr. Nothing is written. This set was cut from
one steady shot, so the character is 113 to 123 pixels tall, and nothing is more than 10% off the
median of 119.

## 2. A tighter band

```powershell
uv run size-frames examples/input --flag 4
```

```
frame                     height   drift
frame_000005_t0.208s.png     123   +3.4%
frame_000018_t0.750s.png     119   +0.0%
frame_000019_t0.792s.png     113   -5.0%  off
frame_000030_t1.250s.png     120   +0.8%
frame_000040_t1.667s.png     114   -4.2%  off
frame_000041_t1.708s.png     115   -3.4%
frame_000067_t2.792s.png     120   +0.8%
median 119px, flag 4%: 2 of 7 frames off (3, 5)
note: to bring them to the set's height, keeping the feet on one line:
        size-frames <folder> --normalise --flag 4
```

At 4%, frames 3 and 5 are off. A frame that is short on purpose (a crouch, a landing) would be left
alone with `--keep`. The next example rescales them to show what a normalise does.

## 3. The off frames brought to the set's height

```powershell
uv run size-frames examples/input --normalise --flag 4 -o examples/out/even
```

```
2 of 7 frames rescaled to 119px tall, on a 128x128 cell (feet line)
written to examples\out\even
```

Frames 3 and 5 come out 119 pixels tall, standing on row 124 like the frames around them. The other
five are byte for byte what they were. `examples/out/even/manifest.json` says so frame by frame:

```json
{"source": "frame_000005_t0.208s.png", "file": "frame_000005_t0.208s.png", "from": [128, 128], "to": [128, 128], "scale": null}
{"source": "frame_000019_t0.792s.png", "file": "frame_000019_t0.792s.png", "from": [128, 128], "to": [128, 128], "scale": 1.0530973451327434}
```

## 4. The first frame's height as the target

```powershell
uv run size-frames examples/input --normalise --reference 1 --flag 4 -o examples/out/first
```

```
3 of 7 frames rescaled to 123px tall, on a 128x128 cell (feet line)
written to examples\out\first
```

`--reference 1` makes frame 1's own height, 123, the target in place of the median. This is what
brings back a clip a camera zoomed out of: the frames that shrank are scaled up to the first
frame's size.

## 5. The whole set at one size

```powershell
uv run size-frames examples/input --to 64x64 --anchor feet --resample smooth -o examples/out/small
```

```
7 frames resized to 64x64
written to examples\out\small
```

The set is cropped to the one box that holds every frame's character, so the run stays registered,
then scaled to fit 64x64 with its feet on the bottom edge. `smooth` is right here because this is a
painted render, not pixel art.

## 6. The art's own size

```powershell
uv run size-frames examples/input --to art -o examples/out/art
```

```
7 frames resized to 120x124
note: no pixel grid found, so the frames keep their own size
written to examples\out\art
```

`art` snaps pixel art back to the grid it was painted on. This render has no grid, so the command
says so and only crops: 120x124 is the box the seven frames share.

## 7. Cut to the character

```powershell
uv run size-frames examples/input --crop character --room 0 -o examples/out/crop
```

```
7 of 7 frames cropped to 120x124 at 3,2
written to examples\out\crop
```

`--crop character` finds the box that holds the character on every frame, the same 120x124 the
art size found, and cuts each frame to it, so the run stays registered. With the default `--room
4` the box would keep four pixels around the character, as far as the frame allows.

## 8. A box of your own, centred in the frame

```powershell
uv run size-frames examples/input --crop 8,0,112,128 --after centre -o examples/out/framed
```

```
7 of 7 frames cropped to 112x128 at 8,0, centred in 128x128
written to examples\out\framed
```

A box given as `X,Y,W,H` is cut as it is. `--after centre` puts the cut back in the middle of a
frame of the set's size, so a sheet's cells stay 128x128; `--after fit` would scale it up to fill
the frame instead.
