# background-remover examples

`input/` holds the seven frames `pick-frames` kept from
`samples/fox-girl.mp4`, downscaled to 128x128. The character is drawn
on flat white, and the whites of the eyes are the same flat white, which is the
case a plain colour replacement gets wrong.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. Don't name the colour

```powershell
uv run remove-background examples/input/frame_000018_t0.750s.png -o examples/out/sampled.png
```

```
128x128, #ffffff: 50% cleared (8142 pixels)
written to examples\out\sampled.png
```

No colour was given, so it was read off the border of the image — the commonest
colour around the edge. That is a guess, which is why the summary always says
which colour it settled on. `#ffffff` here, and half the image went.

## 2. Name it, and soften the edge

```powershell
uv run remove-background examples/input/frame_000018_t0.750s.png white --soft 40 --despill -o examples/out/soft.png
```

```
128x128, #ffffff: 51% cleared (8159 pixels, 182 faded)
written to examples\out\soft.png
```

The second number is the point. 182 pixels **faded** rather than vanished: the
anti-aliased outline of the character, where each pixel is part subject and part
background. Without `--soft` those pixels either survive whole, leaving a white
rim, or go whole, leaving a staircase. `--despill` then takes the white back out
of what is left of them, so the edge is not lit from behind.

Seventeen more pixels cleared than in example 1, and a smoother result, for a
band forty wide.

## 3. Every matching pixel, reachable or not

```powershell
uv run remove-background examples/input/frame_000018_t0.750s.png --everywhere -o examples/out/everywhere.png
```

```
128x128, #ffffff: 50% cleared (8224 pixels)
written to examples\out\everywhere.png
```

82 pixels more than example 1, and they are the wrong 82. By default a pixel has
to match the colour **and** be reachable from the edge of the image without
crossing anything that does not, so the white inside the eyes is walled off by
the outline and stays. `--everywhere` drops the reachability half and punches
those holes straight through the character.

It is the right flag when the background genuinely shows through a window in the
subject. It is the wrong one here.

## 4. What would the folder do?

```powershell
uv run remove-background examples/input --soft 40 --despill --dry-run
```

```
frame_000005_t0.208s.png: 128x128, #ffffff: 51% cleared (8170 pixels, 205 faded)
frame_000018_t0.750s.png: 128x128, #ffffff: 51% cleared (8159 pixels, 182 faded)
frame_000019_t0.792s.png: 128x128, #ffffff: 51% cleared (8273 pixels, 143 faded)
frame_000030_t1.250s.png: 128x128, #ffffff: 50% cleared (8056 pixels, 173 faded)
frame_000040_t1.667s.png: 128x128, #ffffff: 50% cleared (8027 pixels, 162 faded)
frame_000041_t1.708s.png: 128x128, #ffffff: 50% cleared (7879 pixels, 235 faded)
frame_000067_t2.792s.png: 128x128, #ffffff: 50% cleared (8043 pixels, 152 faded)
7 images, 50% cleared overall
```

Each image is keyed on its own sampled colour, so a batch of mismatched captures
still comes out right. Here they agree on `#ffffff`, which is the boring and
correct answer.

Around 50% on every frame is the reassuring shape. A frame at 99% would mean the
key took the subject with it, and one at 2% would mean it missed.

## 5. The whole folder

```powershell
uv run remove-background examples/input --soft 40 --despill -o examples/out/cutouts
```

Same report, then:

```
written to examples\out\cutouts
```

Seven RGBA PNGs, each still 128x128. Nothing is cropped, so the frames stay
registered against each other and `pack-sprites --trim` can decide what to do
about the empty space later.

## Next

`sprite-packer` lays cutouts like these onto one sheet, and
`animation-builder` plays them back. Both carry this folder's output as their
own example input.
