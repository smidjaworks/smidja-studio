# frame-sequencer examples

`input/` holds sixteen frames of a short clip, the same ones frame-picker's examples thin. They are
numbered 0 to 15 here: a frame's number is its place in the folder, and these frames were already
picked out of a longer clip, so the number in the file name is another one.

Run every example:

```powershell
powershell -File examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. Every second frame

```powershell
uv run sequence-frames examples/input --frames 0-15/2 -o examples/out/second
```

```
8 frames of 16: 0, 2, 4, 6, 8, 10, 12, 14
written to examples\out\second
```

The range ends at 15, which no step of two from 0 lands on, so the last frame is 14.

## 2. A frame shown twice

```powershell
uv run sequence-frames examples/input --frames 3,6,9,6 -o examples/out/back
```

```
4 frames of 16, 3 different ones: 3, 6, 9, 6
written to examples\out\back
```

The movement goes to frame 9 and back to 6, as a hit does. The copies carry their place in front of
their own names, so the next tool plays them in this order:

```
000_frame_000019_t0.792s.png
001_frame_000022_t0.917s.png
002_frame_000025_t1.042s.png
003_frame_000022_t0.917s.png
manifest.json
```

## 3. Forwards, a held frame, then backwards

```powershell
uv run sequence-frames examples/input --frames 0-8/4,8,8-0/4 -o examples/out/there-and-back
```

```
7 frames of 16, 3 different ones: 0, 4, 8, 8, 8, 4, 0
written to examples\out\there-and-back
```

A range that runs down plays backwards. Frame 8 ends the first part, is named once more and opens
the last part, so it shows for three frames.
