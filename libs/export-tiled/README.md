# export-tiled

The Tiled export adapter (see `libs/export-model`): a level as a `.tmx` map (Tiled 1.10+), which
Tiled opens and most engines import (Godot, Unity, Defold, LÖVE and Phaser have importers). A
library only; it depends on nothing but export-model and the standard library.

| Name           | What it is                                                                      |
| -------------- | ------------------------------------------------------------------------------- |
| `ADAPTER`      | `tiled`; writes levels, recognises any folder (Tiled needs no project)          |
| `render_level` | the level's `<folder>/<folder name>.tmx`; the pictures are the host's            |
| `map_text`     | the map's text; `cell_size` is its cell (the level's, else its first tile layer's) |

Backgrounds are image layers (`parallaxx` the scroll; drawn unscaled, so `scale` is a property),
tile layers carry their tileset embedded and stretched to the map's cells, solid tiles a box and
`solid`/`one_way`. Props and sprites are tile objects of one image collection, `pictures`: a
prop's picture, or the first frame a sprite plays (a rectangle of its sheet), placed as the level
stands them and flipped as they are; a sprite says its `sheet`, `animation` and `scale`. Markers
are points. `tests/golden/level.tmx` holds the map of `tests/golden/level.json` byte for byte.

## Tests

```powershell
uv run pytest
```
