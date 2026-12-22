# sprite-cleaner examples

`input/` holds seven frames of a short clip, 128x128, as `remove-background`
cuts them off their flat white sheet with its default settings. The character
has white eyes and white streaks in her hair, and the cut left white dots along
her outline.

`pixel-art/fox-strays.png` is a render of pixel art, an art pixel a block of
eight, cut out on its grid and given three strays: a block floating beside it, a
see-through one in the dress and a green one in the hair. `make_pixel_art.py`
made it, and makes the same file again if run.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. Specks and pinholes

```powershell
uv run clean-sprites examples/input/frame_000005_t0.208s.png -o examples/out/plain.png
```

```
128x128: 4 pinholes filled (4 px)
written to examples\out\plain.png
```

Four pixels the key punched out of the dark hair and the legs are closed again.
Nothing floats loose in this frame, and the white dots stay: they touch the
character, so by shape alone they are part of her.

## 2. Name the background

```powershell
uv run clean-sprites examples/input/frame_000005_t0.208s.png --background white -o examples/out/background.png
```

```
128x128: 34 leftovers cleared (71 px), 1 speck cleared (1 px), 2 pinholes filled (4 px)
written to examples\out\background.png

note: 16 background-coloured patches inside the sprite stayed, since eyes and teeth
      look the same. To clear them too: --enclosed
```

Told what the sheet's colour was, it knows the dots for what they are, the grey
ones too, where the sheet is mixed into the outline. The eyes
are as white, and stay, because the face closes them in on every side.

## 3. A tighter match

```powershell
uv run clean-sprites examples/input/frame_000005_t0.208s.png --background white --tolerance 24 -o examples/out/tight.png
```

```
128x128: 33 leftovers cleared (85 px), 1 speck cleared (3 px), 3 pinholes filled (5 px)
written to examples\out\tight.png

note: 20 background-coloured patches inside the sprite stayed, since eyes and teeth
      look the same. To clear them too: --enclosed
```

Half the tolerance finds one patch fewer and clears more pixels. A tighter match
draws each patch smaller, and two gaps between strands of hair now come under
the 16 pixels of `--leftover-size`. The grey dots go at either setting: they are
known by lying between white and the outline, not by being near white.

## 4. What would the whole folder do?

```powershell
uv run clean-sprites examples/input --background white --dry-run
```

```
frame_000005_t0.208s.png: 128x128: 34 leftovers cleared (71 px), 1 speck cleared (1 px), 2 pinholes filled (4 px)
frame_000018_t0.750s.png: 128x128: 34 leftovers cleared (53 px)
frame_000019_t0.792s.png: 128x128: 20 leftovers cleared (22 px), 2 pinholes filled (5 px)
frame_000030_t1.250s.png: 128x128: 41 leftovers cleared (64 px)
frame_000040_t1.667s.png: 128x128: 30 leftovers cleared (30 px), 2 pinholes filled (2 px)
frame_000041_t1.708s.png: 128x128: 37 leftovers cleared (43 px)
frame_000067_t2.792s.png: 128x128: 45 leftovers cleared (71 px)
7 images: 241 leftovers cleared (354 px), 1 speck cleared (1 px), 6 pinholes filled (11 px)
dry run: nothing written

note: 96 background-coloured patches inside the sprite stayed, since eyes and teeth
      look the same. To clear them too: --enclosed
```

The last frame has pale sweat drops floating beside the character, and some of
their pixels are near enough to white to count. A lower `--tolerance` spares
them.

## 5. The whole folder

```powershell
uv run clean-sprites examples/input --background white -o examples/out/run
```

```
frame_000005_t0.208s.png: 128x128: 34 leftovers cleared (71 px), 1 speck cleared (1 px), 2 pinholes filled (4 px)
frame_000018_t0.750s.png: 128x128: 34 leftovers cleared (53 px)
frame_000019_t0.792s.png: 128x128: 20 leftovers cleared (22 px), 2 pinholes filled (5 px)
frame_000030_t1.250s.png: 128x128: 41 leftovers cleared (64 px)
frame_000040_t1.667s.png: 128x128: 30 leftovers cleared (30 px), 2 pinholes filled (2 px)
frame_000041_t1.708s.png: 128x128: 37 leftovers cleared (43 px)
frame_000067_t2.792s.png: 128x128: 45 leftovers cleared (71 px)
7 images: 241 leftovers cleared (354 px), 1 speck cleared (1 px), 6 pinholes filled (11 px)
written to examples\out\run

note: 96 background-coloured patches inside the sprite stayed, since eyes and teeth
      look the same. To clear them too: --enclosed
```

`manifest.json` beside the frames lists every find with its box.

## 6. Pixel art, pixel by pixel

```powershell
uv run clean-sprites examples/pixel-art/fox-strays.png --dry-run
```

```
256x256: nothing stray
dry run: nothing written
```

The block beside the fox is 64 screen pixels, far over the limit of 4.

## 7. Pixel art on its grid

```powershell
uv run clean-sprites examples/pixel-art/fox-strays.png --grid auto -o examples/out/fox.png
```

```
256x256, 8px grid: 1 speck cleared (1 px), 1 pinhole filled (1 px)
written to examples\out\fox.png
```

On the grid it is one art pixel, and so is the gap in the dress.

## 8. Odd colours too

```powershell
uv run clean-sprites examples/pixel-art/fox-strays.png --grid auto --odd --dry-run
```

```
256x256, 8px grid: 1 speck cleared (1 px), 1 pinhole filled (1 px), 1 odd pixel repainted (1 px)
dry run: nothing written
```

The green pixel is unlike the eight around it, which are all dark hair.
