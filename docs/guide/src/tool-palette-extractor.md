# palette-extractor

palette-extractor reads the colours out of a picture and writes them down as a *palette*: a short list of the colours the picture is made of. Give it one picture, or a folder of pictures to get one palette shared by all of them, as the frames of one sprite need.

For each colour the palette file records its hex code and RGB values, how much of the picture it covers, whether it is one of the main colours or a small accent that still matters (the eyes, a gem), and its value at a chosen colour depth. Use it to keep a character's colours in one place, to see what a render would lose on an old console, or to hand a palette to a game engine or to a prompt.

It stands beside the two chains, not in them: any picture will do, whether a render, a cutout from [`background-remover`](tool-background-remover.md) or a folder of frames. A palette file it writes can be imported into Smidja Studio as a saved palette, from generate's palette menu or from settings › palettes.

## Setting it up

The tools run from the project's repository. You need it cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/palette-extractor
uv sync
```

Then run the commands below from that folder.

## A first run

`--dry-run` prints the palette and writes nothing. Here it is on the seven sample cutouts that come with the tool:

```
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

The first line says how many colours were chosen, from how many pictures and pixels, and how many different colours the pictures held to begin with. Below it the colours are listed by their role, each with the share of the picture it covers.

To write the palette, give your folder or picture:

```
uv run extract-palette cutouts/fox-girl
```

This writes `palettes/fox-girl.json`: up to 16 colours shared by every picture in the folder, most used first. The file is named after the picture or the folder; `-o` names another, which must end in `.json`. For a palette per picture, run the command once per picture.

## How it chooses the colours

Transparent pixels are not counted, so the empty background of a cutout adds nothing. More exactly, a pixel less than half opaque is skipped; `--alpha-threshold` moves that line, and 0 counts every pixel.

The remaining colours are reduced to at most `--colors` (`-n`, 16 by default). `--method` says how:

| Method       | How it works                                                                  |
| ------------ | ----------------------------------------------------------------------------- |
| `median-cut` | splits the colours into groups and takes each group's average (the default)   |
| `octree`     | quicker on big pictures, a little coarser                                     |
| `kmeans`     | starts as `median-cut`, then moves each colour to the average of its pixels   |
| `exact`      | every colour exactly as drawn; refuses when there are more than you asked for |

The first three give averaged colours, which suits renders and paintings with thousands of shades. `exact` is for pixel art, where the picture already has a small set of colours and you want precisely those. A picture that holds fewer colours than you asked for gives fewer, and a note says so. The same pictures always give the same palette.

## Colour depth

`--depth` is how many bits a colour is stored in. Modern screens use 24, which is the default. Old consoles had fewer, so they could show fewer different colours. Give a lower depth and every colour is rounded to one that hardware could show, which tells you what a picture would lose there. The file then also records each colour as that hardware's own number.

| Depth | Name     | Known from                |
| ----- | -------- | ------------------------- |
| `24`  | `rgb888` | full colour (the default) |
| `16`  | `rgb565` | 16-bit high colour        |
| `15`  | `rgb555` | SNES, GBA                 |
| `12`  | `rgb444` | Amiga OCS                 |
| `9`   | `rgb333` | Mega Drive                |
| `8`   | `rgb332` | one byte a colour         |
| `6`   | `rgb222` | Master System             |

For example, eight colours a SNES could show, listed dark to light, with a picture of the palette beside the file:

```
uv run extract-palette hero.png -n 8 --depth 15 --order luminance --swatch
```

## Which colours matter

How much of a picture a colour covers does not say how much it matters. A character's eyes or a gem cover a few pixels and still make the character, while a large shadow tone covers many and says little. So every colour gets a role:

| Role        | Which colours                                                               |
| ----------- | --------------------------------------------------------------------------- |
| `dominant`  | the largest, together covering about half the picture; one to three colours |
| `secondary` | any other colour covering 5% or more                                        |
| `accent`    | smaller, but vivid and clearly different from every larger colour           |
| `detail`    | the rest: shading steps, outlines, specks                                   |

Each colour also gets an `importance` from 0 to 1, which weighs its size together with how vivid and how distinct it is. A small bright colour can so outrank a large dull one.

A short palette loses small accents: with five colours, the best cover of a character is its five big areas, and the orange of an ear melts into the reds. `--accents keep` turns that around. It reads a wider palette first, then keeps the most important colours of it, so the eyes or a gem are among the few:

```
uv run extract-palette fox-girl.png -n 5 --accents keep --order importance
```

`--order` sets how the colours are listed in the file and the swatch: `count` (most used first, the default), `importance` (most important first), `luminance` (dark to light) or `hue` (greys first, then around the colour wheel from red).

## Options

| Option              | Default                | Meaning                                           |
| ------------------- | ---------------------- | ------------------------------------------------- |
| `input`             |                        | a picture, or a folder of pictures                |
| `-o, --output`      | `palettes/<name>.json` | the palette file; must end in `.json`             |
| `-n, --colors`      | 16                     | most colours in the palette, 1 to 256             |
| `-m, --method`      | `median-cut`           | `median-cut`, `octree`, `kmeans`, `exact`         |
| `-d, --depth`       | 24                     | bits per colour: 24, 16, 15, 12, 9, 8, 6          |
| `--alpha-threshold` | 128                    | skip pixels with less alpha; 0 counts every one   |
| `--accents`         | `fold`                 | `fold` small bright colours away, or `keep` them  |
| `--order`           | `count`                | `count`, `importance`, `luminance`, `hue`         |
| `--swatch`          | off                    | also write the palette as squares, `<name>.png`   |
| `--sort`            | `natural`              | picture order: `natural`, `name`, `mtime`, `none` |
| `--recursive`       | off                    | include subfolders                                |
| `--dry-run`         | off                    | print the palette, write nothing                  |
| `--force`           | off                    | overwrite an existing palette or swatch           |
| `-q, --quiet`       | off                    | no progress or summary; errors still print        |

## What it writes

```
palettes/
  fox-girl.json
  fox-girl.png
```

The `.png` is written only with `--swatch`: the palette as a row of squares, in the palette's order. It has the same name as the `.json`, so a palette saved right beside its picture under the picture's name is refused: the squares would replace the picture.

The JSON file records the settings, the depth, how many pixels were counted and how many different colours they held, and then the colours. Each colour has:

| Key          | Meaning                                                                |
| ------------ | ---------------------------------------------------------------------- |
| `hex`, `rgb` | the colour as a screen shows it, already rounded to the depth          |
| `levels`     | each of red, green and blue as a step of the depth, 0 to 31 at 15 bits |
| `packed`     | the three steps as one number, the form a console's palette entry has  |
| `pixels`     | how many pixels count toward this colour                               |
| `share`      | that number as a part of all counted pixels                            |
| `role`       | `dominant`, `secondary`, `accent` or `detail`                          |
| `importance` | 0 to 1, as described above                                             |

The file also lists the pictures that were read, and any file in the folder that would not open as a picture.

The file follows a published format (a JSON Schema that comes with the tool), so other programs can rely on its shape. Smidja Studio reads colours the same way, so a palette taken from a picture in the app and this command choose the same colours.

The examples page shows six palettes read from the sample cutouts, with the swatch of one.
