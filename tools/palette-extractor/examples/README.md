# palette-extractor examples

`input/` holds the seven cutouts `remove-background` produced from
a short clip of a character: 128x128 RGBA, each on its full canvas.

`result/fox-girl-15bit.png` is example 2's swatch, committed so the palette can
be looked at without running anything.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. The frames' palette, written nowhere

```powershell
uv run extract-palette examples/input --dry-run
```

```
16 colours from 7 images (57357 pixels, 34879 distinct at 24-bit rgb888, median-cut)
  dominant  #831113  10.1%   #371921   9.5%   #ecceb5   7.8%
  secondary #040101   7.6%   #dc402c   7.5%   #d4af93   6.1%   #2c151a   6.1%   #b08166   5.8%   #d02e23   5.7%
            #1b0f10   5.7%   #fae2c7   5.3%   #a51317   5.0%
  detail    #442e2c   4.9%   #130404   4.6%   #560e12   4.5%   #833e2e   3.8%
dry run: nothing written
```

One palette for all seven frames, listed by role and, within a role, most used
first. 57357 of the 114688 pixels count: the rest are the cutouts' clear
background, under the alpha threshold. The three dominant colours are the deep
red of the outfit, the dark of the hair and the light skin. Median cut has no
accent here: at 16 colours it merges the small bright ones into their
neighbours (example 3 keeps one).

## 2. Eight colours a SNES could show, dark to light, with a swatch

```powershell
uv run extract-palette examples/input -n 8 -d 15 --order luminance --swatch -o examples/out/fox-girl-15bit.json
```

```
8 colours from 7 images (57357 pixels, 3283 distinct at 15-bit rgb555, median-cut)
  dominant  #421019  14.9%   #941010  15.2%   #efd6bd  14.9%
  secondary #080000  11.2%   #211010  11.8%   #5a3129   7.8%   #d63a29  14.2%   #bd8c73   9.9%
written to examples\out\fox-girl-15bit.json and examples\out\fox-girl-15bit.png
```

![the eight colours, dark to light](result/fox-girl-15bit.png)

At 15 bits the 34879 colours fall to 3283 before the palette is chosen. Each
colour in the JSON carries its 5-bit `levels` and the `packed` 15-bit value a
SNES or GBA palette entry would hold. The swatch follows `--order`, dark to
light; the summary groups by role whatever the order.

## 3. One frame, k-means, round the colour wheel

```powershell
uv run extract-palette examples/input/frame_000005_t0.208s.png -m kmeans --order hue --swatch -o examples/out/frame-5.json
```

```
16 colours from 1 image (8117 pixels, 6090 distinct at 24-bit rgb888, kmeans)
  dominant  #da3526  10.1%   #321a21  10.5%   #841315  12.2%
  secondary #040101   7.7%   #472525   5.3%   #eecfb2   9.8%   #230f12   7.0%   #120708   5.3%   #b7181b   6.7%
  accent    #df9545   3.5%
  detail    #847672   3.2%   #5f473f   2.5%   #fce7db   4.3%   #c8a997   5.0%   #a75b2b   2.8%   #510709   4.1%
written to examples\out\frame-5.json and examples\out\frame-5.png
```

k-means keeps the orange of the ears and tail (`#df9545`) apart: it covers 3.5%, but it is saturated
and far from every larger colour, so it is an accent. The pale and muted tones
under 5% that sit close to a larger colour are detail.

## 4. Every colour left at 6 bits

```powershell
uv run extract-palette examples/input -d 6 -m exact -n 64 --dry-run
```

```
34 colours from 7 images (57357 pixels, 34 distinct at 6-bit rgb222, exact)
  dominant  #550000  21.2%   #000000  20.9%   #aa0000  14.3%
  secondary #ff5500   7.3%   #ffaaaa   6.0%   #ffffaa   5.6%
  accent    #aa5555   3.1%   #aa5500   2.7%   #ff5555   2.0%   #ffaa55   1.7%   #aaaa55   1.2%   #555500   1.0%
            #550055   0.3%   #ffff55   0.2%
  detail    #aaaaaa   4.9%   #555555   4.5%   #ffffff   2.6%   #aa0055   0.1%   #ffff00   0.1%   #ffaa00   0.1%
            #ff0000   0.1%   #aaaa00   0.1%   #aa55aa   0.1%   #aaaaff   0.0%   #55aa55   0.0%   #55aaaa   0.0%
            #005555   0.0%   #aaffaa   0.0%   #5555aa   0.0%   #ff0055   0.0%   #ffaaff   0.0%   #000055   0.0%
            #005500   0.0%   #aaffff   0.0%
dry run: nothing written

note: the images hold only 34 distinct colours at 6-bit, so the palette
      has 34, not the 64 asked for.
```

A Master System has 64 colours in all; these frames use 34 of them. `exact`
keeps every one as it is, and would refuse with an error if there were more
than `-n`. At 2 bits a channel every colour is far from its neighbours, so
more of them pass as accents; the specks under 0.1% stay detail.

## 5. Five colours, small bright ones folded away

```powershell
uv run extract-palette examples/input/frame_000005_t0.208s.png -n 5 -m kmeans --order importance --dry-run
```

```
5 colours from 1 image (8117 pixels, 6090 distinct at 24-bit rgb888, kmeans)
  dominant  #251013  37.1%   #7d1d1b  19.6%
  secondary #ce2e23  16.5%   #edd1ba  16.6%   #b58a64  10.2%
dry run: nothing written
```

The five colours that cover the frame best. At five, even k-means melts the orange
of the ears and tail and the yellow eyes into the reds and the skin.

## 6. The same five, accents kept

```powershell
uv run extract-palette examples/input/frame_000005_t0.208s.png -n 5 -m kmeans --order importance --accents keep --dry-run
```

```
5 colours from 1 image (8117 pixels, 6090 distinct at 24-bit rgb888, kmeans)
  dominant  #321a21  40.1%   #841315  18.6%
  secondary #da3526  15.4%   #df9545   8.0%   #eecfb2  18.0%
dry run: nothing written
```

`--accents keep` reads sixteen colours, keeps the five most important and shares
the pixels out among them again: the orange (`#df9545`) is one of the five, and the
tan of example 5 goes. It covers 8% here because the pixels it stood for among the
sixteen now count toward it.
