# frame-extractor examples

Worked examples over `samples/fox-girl.mp4`, the clip in the root of the
repository: 640x640, 5.167 seconds, 24 fps, 124 frames of a chibi fox character
animating against white.

The image tools' examples start from frames of the same clip. It is not copied
into frame-extractor's own `examples/` folder; the commands below point back up at it.

Run them all:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Everything lands in `examples/out/`, which is not tracked. Each command below
also stands on its own from the project folder.

## 1. How many frames is that?

Ask before you fill a folder. A minute of 60 fps footage is 3600 PNGs, and this
writes one file per decoded frame with no way to take it back.

```powershell
uv run extract-frames ../../samples/fox-girl.mp4 --dry-run
```

```
124 of 124 decoded frames
dry run: nothing written
```

## 2. Every frame

```powershell
uv run extract-frames ../../samples/fox-girl.mp4 -o examples/out/frames
```

```
124 of 124 decoded frames
written to examples\out\frames
```

124 PNGs at 640x640, about 30MB. Without `-o` it would have gone to
`frames/fox-girl/`, named after the clip.

## 3. One stretch of it

The interesting half-second, and nothing else:

```powershell
uv run extract-frames ../../samples/fox-girl.mp4 --start 0.7 --end 1.3 -o examples/out/stretch
```

```
15 of 33 decoded frames
written to examples\out\stretch
```

Two numbers, because they mean different things. Decoding cannot start in the
middle of the file, so it seeks to the nearest keyframe before `--start` and
decodes forward from there: 33 frames went through the decoder, 15 of them fell
in range and were written.

```
frame_000017_t0.708s.png
frame_000018_t0.750s.png
...
frame_000031_t1.292s.png
manifest.json
```

The filenames carry the source frame number and its timestamp, so frame 17 is
still frame 17 no matter which stretch it came out of.

## 4. Just the opening

```powershell
uv run extract-frames ../../samples/fox-girl.mp4 --max-frames 8 -o examples/out/first
```

```
8 of 8 decoded frames
written to examples\out\first
```

Decoding stops at the eighth frame rather than running to the end and throwing
the rest away, so this is quick whatever the clip's length.

## The manifest

Every run writes a `manifest.json` beside the frames. From example 3:

```json
{
  "source": {
    "path": "J:\programming-projects\games\scripts\samples\fox-girl.mp4",
    "duration_s": 5.167,
    "fps": 24.0,
    "width": 640,
    "height": 640,
    "total_frames": 124
  },
  "settings": {
    "start": 0.7,
    "end": 1.3,
    "max_frames": null,
    "dry_run": false
  },
  "frames_decoded": 33,
  "frames_extracted": 15,
  "frames": [
    { "file": "frame_000017_t0.708s.png", "index": 17, "time_s": 0.7083 },
    { "file": "frame_000018_t0.750s.png", "index": 18, "time_s": 0.75 }
  ]
}
```

`time_s` is the frame's presentation timestamp, at full precision rather than
the three decimal places the filename has room for.

## Next

`frame-picker` thins a folder like `examples/out/frames` down to the frames that
are actually different. Its own examples folder carries a slice of this clip
ready to run on.
