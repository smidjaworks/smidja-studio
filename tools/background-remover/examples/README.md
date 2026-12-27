# background-remover examples

`input/` holds the seven frames `pick-frames` kept from
a short clip of a character, downscaled to 128x128. The character is drawn
on flat white, and the whites of the eyes are the same flat white, which is the
case a plain colour replacement gets wrong.

`pixel-art/` holds one of those frames turned into pixel art the way an image
model paints it: 32x32 art pixels, each a soft-edged block of eight, with a
little grain and the background blended into the rim. It is there three times,
on flat white, on a painted transparency checkerboard and on a gradient.
`make_pixel_art.py` made them, and makes the same files again if run.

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
128x128, #ffffff: 53% cleared (8142 pixels, 540 faded)
written to examples\out\sampled.png
```

No colour was given, so it was read off the border of the image — the commonest
colour around the edge. That is a guess, which is why the summary always says
which colour it settled on. `#ffffff` here, and half the image went. The faded
pixels are `--defringe` at work: the pale rim the key kept along the cut, given
back its coverage and colour.

## 2. Name it, and soften the edge

```powershell
uv run remove-background examples/input/frame_000018_t0.750s.png white --soft 40 --despill -o examples/out/soft.png
```

```
128x128, #ffffff: 54% cleared (8159 pixels, 610 faded)
written to examples\out\soft.png
```

The second number is the point. 610 pixels **faded** rather than vanished: the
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
128x128, #ffffff: 54% cleared (8224 pixels, 693 faded)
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
frame_000005_t0.208s.png: 128x128, #ffffff: 54% cleared (8170 pixels, 621 faded)
frame_000018_t0.750s.png: 128x128, #ffffff: 54% cleared (8159 pixels, 610 faded)
frame_000019_t0.792s.png: 128x128, #ffffff: 54% cleared (8273 pixels, 560 faded)
frame_000030_t1.250s.png: 128x128, #ffffff: 53% cleared (8056 pixels, 603 faded)
frame_000040_t1.667s.png: 128x128, #ffffff: 52% cleared (8027 pixels, 539 faded)
frame_000041_t1.708s.png: 128x128, #ffffff: 52% cleared (7879 pixels, 643 faded)
frame_000067_t2.792s.png: 128x128, #ffffff: 53% cleared (8043 pixels, 608 faded)
7 images, 53% cleared overall
dry run: nothing written
```

Each image is keyed on its own sampled colour, so a batch of mismatched captures
still comes out right. Here they agree on `#ffffff`, which is the boring and
correct answer.

Around half of every frame is the reassuring shape. A frame at 99% would mean the
key took the subject with it, and one at 2% would mean it missed.

## 5. The whole folder

```powershell
uv run remove-background examples/input --soft 40 --despill -o examples/out/cutouts
```

Same report, then:

```
written to examples\out\cutouts
```

Seven RGBA PNGs, each still 128x128, and a `manifest.json` of what was done. Nothing is cropped, so the frames stay
registered against each other and `pack-sprites --trim` can decide what to do
about the empty space later.

## 6. Pixel art through the smooth key

```powershell
uv run remove-background examples/pixel-art/fox-on-white.png -o examples/out/pixel-smooth.png
```

```
256x256, #ffffff: 51% cleared (31225 pixels, 2208 faded)
written to examples\out\pixel-smooth.png

note: this looks like upscaled pixel art (8px blocks), which the smooth key
      fades at every block edge. Key it hard on its grid:
        remove-background <input> --method pixel --grid auto
```

2208 faded pixels on a picture that should have none. Every block edge on the
cut is a blur between the sprite and the white, and the smooth key does what it
does with a blur: fades it. On pixel art that reads as a soft, smeary edge. The
note has noticed the 8px blocks and says what to do instead.

## 7. A hard key

```powershell
uv run remove-background examples/pixel-art/fox-on-white.png -m pixel -t 24 -o examples/out/pixel-hard.png
```

```
256x256, #ffffff, pixel: 48% cleared (31490 pixels)
written to examples\out\pixel-hard.png
```

No faded pixels: every pixel is kept as it was or cleared. But fewer go than in
example 6. The blur at the cut is too far from white for the key, and too pale
to be the sprite, so the sprite now wears a thin white ring.

## 8. A hard key on the art's own grid

```powershell
uv run remove-background examples/pixel-art/fox-on-white.png -m pixel -t 24 --grid auto -o examples/out/pixel-grid.png
```

```
256x256, #ffffff, pixel, 8px grid: 51% cleared (33600 pixels)
written to examples\out\pixel-grid.png
```

`--grid auto` found the 8px blocks and snapped the picture to them before the
key: one flat colour per block, the one most of the block's middle is. The blur
between blocks is gone, so there is no ring left to key, and the cut follows
the blocks. 33600 is 525 blocks of 64 pixels exactly.

## 9. Repaint the rim

```powershell
uv run remove-background examples/pixel-art/fox-on-white.png -m halo -t 24 -o examples/out/pixel-halo.png
```

```
256x256, #ffffff, halo: 48% cleared (31490 pixels, 2018 repainted)
written to examples\out\pixel-halo.png
```

The same cut as example 7, then the ring is dealt with in place. 2018 kept
pixels along the cut were near the white, and each took the colour of the
neighbour inside it that is furthest from white: here, mostly the dark outline.
They stay opaque, so the silhouette is example 7's, now drawn with a clean
outline. Nothing is blended, so no colour appears that the sprite did not
already have.

## 10. A painted checkerboard

```powershell
uv run remove-background examples/pixel-art/fox-on-checker.png -m checker -t 24 --grid auto -o examples/out/pixel-checker.png
```

```
256x256, #fdfdfd/#cbcccb, checker, 8px grid: 51% cleared (33600 pixels)
written to examples\out\pixel-checker.png
```

Asked for a transparent background, image models often paint the editor's grey
and white squares instead. `checker` samples both colours off the border and
keys either, still only where the fill can reach from the edge. The same 33600
pixels as on white.

## 11. Any background, by the outline

```powershell
uv run remove-background examples/pixel-art/fox-on-gradient.png -m outline --grid auto -o examples/out/pixel-outline.png
```

```
256x256, outline, 8px grid: 50% cleared (33024 pixels)
written to examples\out\pixel-outline.png
```

No colour can key a gradient. `outline` does not try: the sprite's dark outline
is the wall, and everything outside it goes. The 576 pixels fewer than on white
are nine blocks of gradient in the gaps between legs, arms and tail, closed off
by the outline (or by the outline and the picture's edge). Like the eyes in
example 3 they are walled off from the border, so they are kept; paint them out
on edit, or key that render another way.

## Next

`sprite-packer` lays cutouts like these onto one sheet, and
`animation-builder` plays them back. Both carry this folder's output as their
own example input.
