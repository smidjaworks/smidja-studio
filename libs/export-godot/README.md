# export-godot

The Godot 4 export adapter (see `libs/export-model`): a packed sheet as a `SpriteFrames`
resource, a level as a `.tscn` scene and a tile layer's `TileSet`, a sound as an
`AudioStreamRandomizer` of its takes. A library only; it depends
on nothing but export-model and the standard library, reads plain dicts and answers text.

| Module             | What it gives                                                                  |
| ------------------ | ------------------------------------------------------------------------------ |
| `__init__.py`      | `ADAPTER` (`godot`), `sheet_file` (`fox.png` -> `fox.tres`), `is_project` (holds `project.godot`) |
| `level.py`         | `render_level(level)`: an `export_model.Level` as the scene, a TileSet per tile layer and a SpriteFrames per sheet, `res://` named; `PICTURES` it imports |
| `sprite_frames.py` | `sprite_frames(sheet, animation=, fps=, loop=)`: a `SpriteFrames` `.tres`, an entry per animation |
| `sound.py`         | `randomizer(sound)`: an `AudioStreamRandomizer` `.tres`, a stream per take; `sound_file` (`jump` -> `jump.tres`) |
| `scene.py`         | `level_scene(scene)` (Godot 4.3+: `Parallax2D`, `TileMapLayer`), `tileset(...)`, `node_name`, `tile_map_data` |
| `marks.py`         | `with_mark(text, name, values)`, `read_mark(text, name)`: a host's strings as `metadata/<name>` on the resource or the scene's root |

A trimmed frame keeps its registration through its `AtlasTexture`'s margin; an animation's
speed is one frame of its most common duration, and each frame's own duration a multiple of it.
`level_scene` takes `res://` paths already chosen, as a `LevelScene` (its parts `SceneLayer`,
`SceneTiles`, `SceneSprite`, `SceneProp`, `SceneMarker`; the docstring has the shape). A sheet's
`file` is written as given: the bare png name beside the `.tres`, or a `res://` path when the
caller writes into a project's own art folder (`fox_res.tres` holds that case).

A sound is a randomizer even with one take, so the game loads `jump.tres` before and after another
is made. A take's path is written as given, as a sheet's `file` is. The resource has no word for a
loop: Godot takes it from the wav's own loop points when it imports it.

The files are what a game folder's ledger hashes, so `tests/golden/` holds them byte for byte;
a change on purpose rewrites the golden file in the same commit.

## Tests

```powershell
uv run pytest
```
