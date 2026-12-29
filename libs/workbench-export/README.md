# workbench-export

Writing exports out of a workbench. The host gathers what an export holds (which sheets, which
pictures, what is held back and why) and makes the files' bytes; this library names them, keeps
them inside the folder they go to, and writes them there without losing what the folder's owner
changed. It is a library only: no command, no pages, and no dependencies but
[workbench-fs](../workbench-fs/README.md), which writes its files whole.

asset-workbench's exports are its users (`src/asset_workbench/exports/`). The engine file formats
(Godot `.tres`/`.tscn`, Unity `.meta`, Tiled, plain JSON) are not here: the export adapters write
them (`libs/export-model`, `libs/export-godot`, `libs/export-unity`, `libs/export-aseprite`,
`libs/export-tiled`, `libs/export-json`).

## What it holds

| Module      | What it gives                                                                                                             |
| ----------- | ------------------------------------------------------------------------------------------------------------------------- |
| `names.py`  | `slug`, `unique`, `make_id(pattern, tokens)` (an id from a pattern of the host's own tokens), `inside`, `UNSAFE_IN_NAMES` |
| `files.py`  | `FileSet` (path -> bytes or a file to copy, `held`, `primary`), `Held(name, why)`                                         |
| `target.py` | `GameFolder`: `plan(files)` and `write(files, conflicts)` over a ledger of what it wrote                                  |
| `bundle.py` | `bundle_zip`, `bundle_folder` (numbered, with a manifest); `zip_files` (a FileSet)                                        |
| `xmp.py`    | `with_xmp`, `read_xmp`: the host's own values in a png, jpg or webp, in its `Namespace`; the pixels stay as they are      |
| `wav.py`    | `with_loop`: a wav with loop points over the whole of it (`smpl`), which Godot reads on import; the samples stay          |

`make_id` knows no tokens of its own: the host passes them, each with its value for one file,
and the library fills the pattern with their slugs and tidies away what is left empty.
A slug is ASCII: accents come off (`Liška` is `liska`), Cyrillic and Greek are spelled out, and a
name in another script ends in a short mark made from the whole of it (`level_3fa2b1c4`), so two
such names never share a file. Two names may still have one slug (`Cave 1`, `Cave-1`): the host
looks for that.
asset-workbench's catalog export declares its tokens and default pattern
(`{character}/{variation}/{animation}_{direction}`, in `features/catalog/exports/game.py`):

```python
make_id(
    "{character}/{variation}/{animation}_{direction}",
    {"character": "Snow Fox", "variation": "", "animation": "walk", "direction": "down"},
)
# "snow_fox/walk_down": an empty token leaves no folder
```

## A game folder

```python
from workbench_export import FileSet, GameFolder, Held

files = FileSet(
    files={"levels/cave/cave.tscn": scene_bytes, "levels/cave/tiles/rock.png": Path("rock.png")},
    held=[Held("ghost", "its slot is gone")],
    primary="levels/cave/cave.tscn",
)
target = GameFolder(game_dir, ledger="levels/cave/.workbench.json")
target.plan(files)  # rows: path, size, state, recorded; counts; held
target.write(files, "ask")  # stops on a changed file; "keep" leaves it, "replace" writes it
```

Each file is *new* (nothing there), *unchanged* (the same bytes), an *update* (what is there is
what was written last) or *changed* (edited since, or never written by the workbench:
`recorded` false). The ledger, `{"files": {path: sha256}}`, is a dot-file Godot and Unity skip.
It is written even when a write fails halfway, so what was written stays the workbench's.
`plan(files, compare=False)` answers without reading the new bytes, for an export that makes them
only when it writes; a file that is there is then an update or changed.

A path that leaves the folder (`../x`, an absolute path) is held back, never written.

## Tests

```powershell
uv run pytest
```
