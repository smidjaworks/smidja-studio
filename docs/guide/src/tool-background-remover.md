# background-remover

Erases a flat background colour from an image and writes a cutout with real transparency. It works on one PNG or a whole folder.

## Usage

Run these from the tool's folder, `tools/background-remover/`.

```
uv sync
uv run remove-background hero.png white
uv run remove-background hero.png "#2b8a3e"
uv run remove-background hero.png
uv run remove-background picked/run "#00ff00" --soft 40 --despill -o clean/
uv run remove-background render.png --method pixel --grid auto
```

The colour can be a hex code, a name or `r,g,b`. Leave it out and the tool uses the most common colour around the image's edge, and says which one it used. If the edge isn't one flat colour, a note suggests the colour and tolerance to use instead.

## How it decides

A pixel is removed when it matches the colour and can be reached from the image's edge without crossing anything else. White eyes on a character keyed off a white background stay, because the outline walls them off. Use `--everywhere` to remove every matching pixel.

## Soft edges

- `--tolerance` (default 12): how far a colour channel can be from the key and still be removed.
- `--soft`: a further band where pixels fade instead of vanishing. This keeps anti-aliased edges smooth.
- `--despill`: removes the key colour's tint from faded edge pixels.
- `--defringe` (default 2): cleans the pale ring the key leaves on the edge.

These three work only with the default `smooth` method; the others refuse them.

## Methods

`-m/--method` picks how background is told from sprite. All methods except `smooth` keep or clear each pixel, with nothing in between, which suits pixel art.

| Method    | What it removes                                              |
| --------- | ------------------------------------------------------------ |
| `smooth`  | matching pixels, faded at the edge (default)                 |
| `pixel`   | the same match, with hard edges                              |
| `checker` | a painted transparency checkerboard                          |
| `outline` | everything outside the sprite's dark outline, any background |
| `halo`    | `pixel`, then repaints the pale rim in the sprite's colours  |

`--grid auto` (or a size) snaps pixel art to its grid before keying. It needs one of the hard methods; `smooth` refuses it.

A flag the chosen method would ignore is refused rather than ignored: `--halo-width` and `--halo-tolerance` need `halo`, `--outline-dark` and `--outline-gap` need `outline`, `checker` and `outline` take no colour, and `outline` refuses `--everywhere`.

## Options

| Option             | Default              | Meaning                                         |
| ------------------ | -------------------- | ----------------------------------------------- |
| `input`            |                      | image or folder                                 |
| `color`            | sampled              | colour to remove                                |
| `-o, --output`     | `cutouts/<name>.png` | output file or folder                           |
| `-t, --tolerance`  | 12                   | match distance per channel                      |
| `-s, --soft`       | 0                    | fade band beyond the tolerance                  |
| `--despill`        | off                  | remove key tint from faded pixels               |
| `--defringe`       | 2                    | rows of edge pixels to clean                    |
| `--everywhere`     | off                  | remove every matching pixel                     |
| `--border`         | 1                    | how deep to sample the colour                   |
| `-m, --method`     | `smooth`             | `smooth`, `pixel`, `checker`, `outline`, `halo` |
| `--grid`           | off                  | `auto` or a block size; not with `smooth`       |
| `--halo-width`     | 2                    | halo: rows to repaint                           |
| `--halo-tolerance` | 128                  | halo: how close to the key counts               |
| `--outline-dark`   | 60                   | outline: how dark the outline is                |
| `--outline-gap`    | 1                    | outline: bridge small breaks                    |
| `--recursive`      | off                  | include subfolders                              |
| `--dry-run`        | off                  | report, write nothing                           |
| `--force`          | off                  | overwrite                                       |
| `-q, --quiet`      | off                  | no progress or summary; errors still print      |

A folder's cutouts land in `cutouts/` itself, one PNG per image under its own name (with `--recursive`, in the same subfolders). The output is always an RGBA PNG the same size as the input, so frames stay aligned.

It can also be used as a Python library (`remove_background`, `sample_key`). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/background-remover/README.md).
