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

## Tilesets and types of their own

What a person lays a map out with in Tiled itself, as files any number of maps name. sprite-packer's
`tiled-set` writes them from a list ([its README](../../tools/sprite-packer/README.md#tilesets-for-tiled)).

| Name                      | What it is                                                                                |
| ------------------------- | ----------------------------------------------------------------------------------------- |
| `Strip`, `StripTile`      | tiles of one size side by side in one picture; `collision` as a level's solid tiles have it |
| `Collection`, `PictureTile` | every tile a picture, or a rectangle of one, where it lies                              |
| `strip_text`, `collection_text` | the tileset's `.tsj`, given the `Earlier` file it is written over, as a `Merged`: the text, and what the earlier file said that is `replaced` |
| `read_tileset`            | a `.tsj`, written here or saved by Tiled, as an `Earlier`: its tiles and all the ids it ever gave, or why it is none written here |
| `picture_name`, `named_picture` | what a picture, or a rectangle of one, is called among those ids, and back        |
| `EnumType`, `ClassType`   | a project's types; `Value` is a value with Tiled's type, or an enum's                     |
| `project_text`            | the `.tiled-project` with those types laid in, the rest of an earlier one kept (`Merged`) |

The host gives the ids (`next_id` says from where); these functions only keep them. Every id ever
given is written, by the tile's name, into the tileset's one property `tile_ids` (compact JSON): the
tiles in the file do not say it once one was taken away, a class can be typed over, and Tiled keeps a
property when it saves. The same property tells a tileset written here from one made by hand. What
the writer is told nothing of stays as an earlier file has it (terrain sets, animations, shapes, a
class, properties), at the tileset and at each tile; what it is told goes in, and what the file said
instead is in `Merged.replaced`. Terrain sets and animations lose the tiles that are gone.
`marks.py` holds what a solid tile carries, for the map and the tileset alike.

## Tests

```powershell
uv run pytest
```
