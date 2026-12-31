# export-tiled

What [Tiled](https://www.mapeditor.org/) reads, written for it: tilesets and a project's types, as
files any number of maps name. A library only; it depends on nothing but the standard library. It is
no `Adapter` of export-model: nothing of the app is exported to Tiled, and the maps are Tiled's own.

## Tilesets and types of their own

What a person lays a map out with in Tiled itself, as files any number of maps name. sprite-packer's
`tiled-set` writes them from a list ([its README](../../tools/sprite-packer/README.md#tilesets-for-tiled)).

| Name                      | What it is                                                                                |
| ------------------------- | ----------------------------------------------------------------------------------------- |
| `Strip`, `StripTile`      | tiles of one size side by side in one picture; `collision` (`solid`, `one_way`) as bools and a box |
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
`marks.py` holds what a solid tile carries.

## Tests

```powershell
uv run pytest
```
