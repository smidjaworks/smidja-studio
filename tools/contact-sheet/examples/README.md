# contact-sheet examples

`input/` holds the seven cutouts `remove-background` produced from
a short clip of a character: 128x128 RGBA, each on its full canvas. `exported/` holds
four of them laid out the way asset-workbench's export writes a folder: numbered
files and a `manifest.json` giving each one's prompt, seed, star and tags.

`result/exported.png` and `result/exported.json` are example 3's output,
committed so the sheet can be looked at without running anything.

Run every example:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

Output goes to `examples/out/`, which is not tracked.

## 1. How big would the sheet be?

```powershell
uv run contact-sheet examples/input --dry-run
```

```
7 images on a 1104x608 sheet (4 across, 2 down, captioned by name)
dry run: nothing written

note: there is no manifest beside the images, so each is captioned with its file
      name. If the prompts and seeds are written down elsewhere, point at them:
        contact-sheet <folder> --manifest path/to/manifest.json
```

The size comes from the count alone: four 256 px tiles across with 16 px between
and around them, and two rows of a tile and its one caption line. The folder has
no manifest, so `auto` falls back to file names, and the note says how to give
it prompts.

## 2. A folder of frames, captioned by name

```powershell
uv run contact-sheet examples/input -o examples/out/frames.png
```

```
7 images on a 1104x608 sheet (4 across, 2 down, captioned by name)
written to examples\out\frames.png and examples\out\frames.json

note: there is no manifest beside the images, so each is captioned with its file
      name. If the prompts and seeds are written down elsewhere, point at them:
        contact-sheet <folder> --manifest path/to/manifest.json
```

## 3. An export from asset-workbench, captioned by prompt and seed

```powershell
uv run contact-sheet examples/exported -c 2 -o examples/out/exported.png
```

```
4 images on a 560x704 sheet (2 across, 2 down, captioned by prompt)
captions from examples\exported\manifest.json
written to examples\out\exported.png and examples\out\exported.json
```

This is `result/exported.png`. The `manifest.json` beside the images is found on
its own, so each tile carries its prompt (wrapped to the tile, three lines at
most) and its seed. The 128 px cutouts sit at their own size in the middle of
their 256 px tiles: a tile shrinks an image that is too big and never enlarges
one, so pixel art stays crisp.

## 4. Seeds only, smaller and wider

```powershell
uv run contact-sheet examples/exported -c 4 --tile 96 --caption seed -o examples/out/seeds.png
```

```
4 images on a 464x151 sheet (4 across, 1 down, captioned by seed)
captions from examples\exported\manifest.json
written to examples\out\seeds.png and examples\out\seeds.json
```

A strip for choosing a seed by eye: one row, one line under each.

## 5. Who is taller: figures at one scale

```powershell
uv run contact-sheet examples/input --layout one-scale --against frame_000005_t0.208s --heights examples/heights.json --tile 160 -o examples/out/line-up.png
```

```
7 images on a 751x488 sheet (4 across, 2 down, at one scale beside frame_000005_t0.208s.png)
written to examples\out\line-up.png and examples\out\line-up.json
```

This is `result/line-up.png`. The frame `--against` names stands first, 160 px
tall as `--tile` says, and the dashed line is its height in both rows. The
others are as large beside it as they were drawn, except the two `heights.json`
tells about: one is 75 % of the first, and one 125 % from row 20 of its picture
down, so its ears stand over what counts as its head.
