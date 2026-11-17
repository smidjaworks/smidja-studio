# contact-sheet

Lays a folder of images out on one page, with each image's prompt and seed (or file name) under it. Use it to look over a batch of renders, share one, or keep a record of which seed made which picture. For a sprite sheet with an atlas, use [`pack-sprites`](tool-sprite-packer.md).

## Usage

Run these from the tool's folder, `tools/contact-sheet/`.

```
uv sync
uv run contact-sheet renders/deer
uv run contact-sheet exported -c 6 --tile 192 --caption seed
uv run contact-sheet frames/deer-walk --dry-run
```

The first command writes `sheets/deer-contact.png` and a `.json` beside it: the sheet is named after the folder it lays out.

## Layout

Each image is scaled down to fit a square tile and centred. Images smaller than the tile keep their size, so pixel art stays sharp. Prompts and seeds come from a `manifest.json` (or a frame set's `frameset.json`) beside the images. Files that don't open as images are skipped and named.

## Options

| Option          | Default                       | Meaning                                    |
| --------------- | ----------------------------- | ------------------------------------------ |
| `input`         |                               | folder of images                           |
| `-o, --output`  | `sheets/<folder>-contact.png` | output sheet                               |
| `-c, --columns` | 4                             | images per row, 1 to 12                    |
| `--tile`        | 256                           | tile size in pixels, 64 to 1024            |
| `--caption`     | `auto`                        | `auto`, `prompt`, `seed`, `name`, `none`   |
| `--manifest`    | beside the images             | where the prompts and seeds are            |
| `--sort`        | `natural`                     | `natural`, `name`, `mtime`, `none`         |
| `--recursive`   | off                           | include subfolders                         |
| `--dry-run`     | off                           | report the size, write nothing             |
| `--force`       | off                           | overwrite an existing sheet                |
| `-q, --quiet`   | off                           | no progress or summary; errors still print |

It can also be used as a Python library (`write_contact_sheet`, `compose`). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/contact-sheet/README.md).
