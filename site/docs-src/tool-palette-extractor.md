# palette-extractor

Reads the colour palette out of an image, or one palette shared by a folder of images, and writes it as JSON: each colour's hex and RGB, how much of the image it covers, whether it is one of the dominant colours or a small accent that still matters (the eyes, a gem), and its value at a chosen bit depth. Use it to keep a character's colours in one place, to see what a render loses on a retro target, or to hand a palette to an engine or a prompt.

## Usage

Run these from the tool's folder, `tools/palette-extractor/`.

```
uv sync
uv run extract-palette cutouts/fox-girl
uv run extract-palette hero.png -n 8 --depth 15 --order luminance --swatch
uv run extract-palette fox-girl.png -n 5 --accents keep --order importance
uv run extract-palette tiles/ --method exact -n 32 --dry-run
```

The first command writes `palettes/fox-girl.json`: up to 16 colours shared by every image in the folder, most used first. A folder gives one palette for all its images together, as the frames of one sprite need; for a palette per image, run it per image.

## How it chooses the colours

Pixels fainter than `--alpha-threshold` are not counted, so a cutout's background adds nothing. The rest are snapped to `--depth` and reduced to at most `--colors` by `--method`: `median-cut` (the default), `octree` (quicker on big images, a little coarser), `kmeans` (median cut, then each colour moved to the mean of its pixels) or `exact` (every colour as drawn, refusing when there are more than asked). The same images always give the same palette.

| Depth | Name     | Known from                |
| ----- | -------- | ------------------------- |
| `24`  | `rgb888` | full colour (the default) |
| `16`  | `rgb565` | 16-bit high colour        |
| `15`  | `rgb555` | SNES, GBA                 |
| `12`  | `rgb444` | Amiga OCS                 |
| `9`   | `rgb333` | Mega Drive                |
| `8`   | `rgb332` | one byte a colour         |
| `6`   | `rgb222` | Master System             |

## Which colours matter

Each colour gets a role: `dominant` (the largest, together covering about half the image), `secondary` (any other covering 5% or more), `accent` (smaller, but saturated and far from every larger colour) or `detail` (shading steps, outlines, specks). Each also gets an `importance` from 0 to 1, so a small bright colour can outrank a large dull one.

A short palette folds small accents into their neighbours. `--accents keep` reads a wider palette and keeps the most important colours, so the eyes or a gem are among the few.

## Options

| Option              | Default                | Meaning                                          |
| ------------------- | ---------------------- | ------------------------------------------------ |
| `input`             |                        | an image, or a folder of images                  |
| `-o, --output`      | `palettes/<name>.json` | palette file; must end in `.json`                |
| `-n, --colors`      | 16                     | most colours in the palette, 1 to 256            |
| `-m, --method`      | `median-cut`           | `median-cut`, `octree`, `kmeans`, `exact`        |
| `-d, --depth`       | 24                     | bits per colour: 24, 16, 15, 12, 9, 8, 6         |
| `--alpha-threshold` | 128                    | skip pixels with less alpha; 0 counts every one  |
| `--accents`         | `fold`                 | `fold` small bright colours away, or `keep` them |
| `--order`           | `count`                | `count`, `importance`, `luminance`, `hue`        |
| `--swatch`          | off                    | also write the palette as squares, `<name>.png`  |
| `--sort`            | `natural`              | `natural`, `name`, `mtime`, `none`               |
| `--recursive`       | off                    | include subfolders                               |
| `--dry-run`         | off                    | print the palette, write nothing                 |
| `--force`           | off                    | overwrite an existing palette                    |
| `-q, --quiet`       | off                    | no progress or summary; errors still print       |

The file follows a JSON Schema the tool ships. The app reads colours the same way, so a palette taken from an image in the app and this command choose the same colours. A palette file it wrote can be imported into the app as a saved palette (generate's palette menu, or settings › palettes).

It can also be used as a Python library (`extract_palette`, `write_palette`, `swatch`). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/palette-extractor/README.md).
