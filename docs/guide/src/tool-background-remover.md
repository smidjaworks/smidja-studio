# background-remover

background-remover erases a flat background colour from a picture and gives you a *cutout*: the subject alone, with real transparency around it. Removing a background by its colour is often called a *chroma key*, or keying, and the colour removed is the *key*. The tool works on one picture or a whole folder.

In the sprite chain it comes after [`frame-picker`](tool-frame-picker.md): the frames you kept still stand on the white or green they were drawn on, and a game needs them without it. The cutouts it writes go on to [`sprite-packer`](tool-sprite-packer.md) for a sprite sheet or to [`animation-builder`](tool-animation-builder.md) for an animation, through [`sprite-cleaner`](tool-sprite-cleaner.md) first when stray pixels are left behind, and [`frame-sizer`](tool-frame-sizer.md) when the character's size drifts from frame to frame.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/background-remover
uv sync
```

Then run the commands below from that folder.

## A first run

Give it a picture and the colour to remove:

```
uv run remove-background hero.png white
```

This writes `cutouts/hero.png`. The colour can be a name, a hex code or three numbers:

```
uv run remove-background hero.png "#2b8a3e"
uv run remove-background hero.png 43,138,62
```

You can also leave the colour out. The tool then uses the most common colour around the edge of the picture, and the summary always says which colour that was. Here it is on one of the sample frames:

```
uv run remove-background examples/input/frame_000018_t0.750s.png -o examples/out/sampled.png
```

```
128x128, #ffffff: 53% cleared (8142 pixels, 540 faded)
written to examples\out\sampled.png
```

The summary is worth reading. About half the picture cleared is the usual shape for a character on a plain background. Close to 100% means the key took the subject too, and a few percent means it missed.

Guessing the colour works only when the edge of the picture is one flat colour. When scenery runs off the edge (grass along the bottom, a sky that shades), a note says so, names the colour to give and suggests a wider `--tolerance`. For a hill or a road that stands on the lower edge with a flat sky over it, `--sample-from top` is enough: the colour is then read off the upper edge alone.

## What counts as background

A pixel is removed when it matches the colour and can be reached from the edge of the picture without crossing anything that does not match.

The second half matters. Take a character drawn on white whose eyes have white in them. The whites of the eyes are the same colour as the background, but the character's outline walls them off from the edge, so they stay. Simply replacing every white pixel would punch holes through the character.

Sometimes you do want every matching pixel gone, for example when the background shows through a window in the subject. `--everywhere` does that.

Pixels that are already transparent count as background, so running the tool a second time, or on a picture that was cut out badly once, behaves sensibly.

## Soft edges

> help: Smooth is for video frames and soft-edged art: the outline fades out and the backdrop's tint is taken out of it. For pixel art try pixel, since smooth smears its blocks.

Most drawn and rendered pictures have smooth edges: the pixels along the outline are a blend of the subject and the background. Four settings deal with them.

- `--tolerance` (default 12) is how far a pixel's colour may be from the key and still be erased outright. It is measured on each of the red, green and blue values separately. The default absorbs compression noise and a background that is almost flat.
- `--soft` adds a further band in which pixels fade in proportion to how close they are to the key. This keeps a smooth outline smooth. Without it those pixels either all stay, leaving a rim of background, or all go, leaving a jagged staircase.
- `--despill` removes the background's tint from the faded pixels. A half-transparent edge pixel still carries some of the colour that was behind it, which shows as the green rim of a poor key. This recovers the subject's own colour.
- `--defringe` (default 2) cleans the pale ring the key leaves on pixels it kept, for that many rows of pixels along the cut. `--defringe 0` turns it off.

A good start for a smooth picture on a strong colour:

```
uv run remove-background picked/run "#00ff00" --soft 40 --despill -o clean/
```

## Pixel art and other methods

> help: How the background is told from the sprite. Smooth fades the edge, pixel and halo keep it hard, checker clears a painted checkerboard, and outline keeps whatever a dark outline closes in.

Everything above describes the `smooth` method, the default. It suits pictures with soft edges. Pixel art has no soft edges, yet an image generator asked for pixel art still paints slightly blurred blocks, and `smooth` fades every one of them into a smeared rim. When a picture looks like enlarged pixel art, the tool says so in a note and suggests the command to use.

`-m` (or `--method`) picks another way to tell background from sprite. Every method but `smooth` either keeps a pixel as it was or clears it, with nothing in between.

| Method    | What it removes                                                       |
| --------- | --------------------------------------------------------------------- |
| `smooth`  | matching pixels reachable from the edge, faded at the cut (default)   |
| `pixel`   | the same match, with hard edges                                       |
| `checker` | a painted transparency checkerboard, both colours of it               |
| `outline` | everything outside the sprite's dark outline, whatever the background |
| `halo`    | as `pixel`, then repaints the pale rim in the sprite's own colours    |

### Pixel

> help: Pixel is for pixel art on a flat colour: the same match as smooth, but every pixel stays or goes, so the blocks keep hard edges. If a pale ring is left around the sprite, try halo.

`pixel` is the plain choice for pixel art on a flat colour:

```
uv run remove-background render.png --method pixel --grid auto
```

`--grid` goes with every method except `smooth`. Pixel art from a generator is drawn large, each art pixel a block of several screen pixels. `--grid auto` finds the block size and makes each block one flat colour before keying, so the blur between blocks is gone and the cut follows the blocks. The picture keeps its size. When no grid is found a note says so, and `--grid 8` gives the size yourself.

### Halo

> help: Halo is pixel with a clean-up: the pale ring a hard cut leaves is repainted in the sprite's own colours. Try it when pixel leaves a rim; if the ring is wider, raise its width.

`halo` is for the ring a hard key can leave: blurred outline pixels too far from the background to be removed and too pale to belong to the sprite. Along the cut, for `--halo-width` rows (default 2), a pixel within `--halo-tolerance` of the key (default 128) takes the colour of its neighbour further inside. That is usually the outline, so the ring becomes a clean outline, and no colour appears that the sprite did not already have.

### Checker

> help: Checker is for a picture whose backdrop is the grey and white squares a generator paints for "transparent": both colours go. If the edge is a single colour, use pixel or smooth instead.

`checker` is for the grey and white squares an image generator paints when asked for a transparent background. It reads the two colours from the edge and removes both. A picture whose edge is a single colour is refused, since that is not a checkerboard.

### Outline

> help: Outline is for a sprite with a closed dark outline on a busy or graded backdrop: everything outside the outline goes, whatever its colour. If the outline has gaps the backdrop leaks in; on a flat colour, pixel or smooth is simpler.

`outline` ignores colour altogether. Dark pixels (darker than `--outline-dark`, default 60) are the wall, and everything outside the wall goes, so a gradient or a busy backdrop clears as easily as a flat one. Small breaks in the outline, up to twice `--outline-gap` wide (default 1), are bridged. It needs a closed dark outline around the sprite, and it keeps any background the outline encloses, such as the gap between two legs.

### A flag the method does not use

A flag the chosen method does not use is refused, not quietly ignored. `--soft`, `--despill` and `--defringe` work only with `smooth`, and `--grid` only with the others. `--halo-width` and `--halo-tolerance` need `halo`; `--outline-dark` and `--outline-gap` need `outline`. `checker` and `outline` take no colour, and `outline` refuses `--everywhere`.

## A whole folder

Point it at a folder to cut out every picture in it. Unless you name a colour, each picture is keyed on its own edge colour, so a mixed batch still comes out right. `--dry-run` shows what would happen to each picture without writing anything:

```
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

`--recursive` includes subfolders and keeps their structure in the output. Two pictures with the same name in one folder, such as `idle.png` and `idle.jpg`, would produce the same cutout file, so that folder is refused until one is renamed.

## Options

| Option             | Default              | Meaning                                            |
| ------------------ | -------------------- | -------------------------------------------------- |
| `input`            |                      | a picture, or a folder of pictures                 |
| `color`            | read from the edge   | the colour to remove: `#rrggbb`, a name or `r,g,b` |
| `-o, --output`     | `cutouts/<name>`     | the output file, or a folder (no file ending)      |
| `-t, --tolerance`  | 12                   | how far a colour may be from the key and be erased |
| `-s, --soft`       | 0                    | a further band where pixels fade                   |
| `--despill`        | off                  | remove the key's tint from faded pixels            |
| `--defringe`       | 2                    | rows of kept edge pixels to clean                  |
| `--everywhere`     | off                  | remove every matching pixel, reachable or not      |
| `--border`         | 1                    | how deep into the edge to read the colour from     |
| `--sample-from`    | `all`                | which edges to read it from: `all`, or the `top`   |
| `-m, --method`     | `smooth`             | `smooth`, `pixel`, `checker`, `outline`, `halo`    |
| `--grid`           | off                  | `auto` or a block size; not with `smooth`          |
| `--halo-width`     | 2                    | `halo`: rows of kept pixels to repaint             |
| `--halo-tolerance` | 128                  | `halo`: how close to the key a kept pixel is rim   |
| `--outline-dark`   | 60                   | `outline`: how dark the outline is                 |
| `--outline-gap`    | 1                    | `outline`: bridge breaks up to twice this wide     |
| `--recursive`      | off                  | include subfolders                                 |
| `--dry-run`        | off                  | report what would be removed, write nothing        |
| `--force`          | off                  | overwrite the output, replacing the last run       |
| `-q, --quiet`      | off                  | no progress or summary; errors still print         |

## What it writes

A single picture becomes `cutouts/<name>.png`. A folder's cutouts land in `cutouts/<folder>/`, one PNG per picture under its own name, and with `--recursive` in the same subfolders. So two clips keep apart: `picked/walk` goes to `cutouts/walk/` and `picked/jump` to `cutouts/jump/`. A `manifest.json` beside them records the folder that was read, the settings, and what was removed from each picture.

A folder that already has files in it is refused unless you add `--force`. With `--force`, the cutouts the last run put there are replaced by the new ones, so a run over fewer frames leaves none of the old ones behind. Your own files in the folder are left alone. The command tells you how many old files it took out, and `--dry-run` tells you how many it would, so you notice when you named the wrong folder. If a run was stopped halfway, or an older version of the tool made the folder, what is there stays, and a note tells you how many other pictures are there so you can clear them out yourself. Two folders are always refused, even with `--force`: the one your pictures are read from (or one inside it, with `--recursive`), and one that holds the `manifest.json` of another tool.

Every cutout is a PNG with transparency, the same size as the picture it came from. Nothing is cropped, so the frames of an animation stay lined up with each other. Cropping the empty space is left to [`pack-sprites --trim`](tool-sprite-packer.md), which remembers where each frame sat.

The examples page runs every method on sample frames and shows each result's summary.
