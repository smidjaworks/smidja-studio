# export-model

What an export says in no engine's words, and the adapter an engine plugs in through. A
library only: no command, no pages, and no dependencies outside the standard library (the
schema is checked in the tests, with `jsonschema`, never at run time).

The engines are libraries of their own, each an `Adapter`: `libs/export-godot`,
`libs/export-unity`, `libs/export-aseprite`, `libs/export-tiled`, `libs/export-json`. A host (sprite-packer, asset-workbench) lists the
ones it offers in a `Registry`. An adapter knows nothing of its host, and the host's policy
(which things are exported, what is held back and why, where the files go, what is kept of a
file changed in the game) stays the host's; writing into a game's folder is workbench-export's
`GameFolder`.

## What it holds

| Module                       | What it gives                                                               |
| ---------------------------- | --------------------------------------------------------------------------- |
| `sheet.py`                   | `Sheet`, `Frame`, `Animation` (TypedDicts), `played`, `whole_sheet`, `sheet_of` (an atlas cut to what the model describes), `DEFAULT_FPS` |
| `level.py`                   | `Level`, `Layer`, `TileLayer`, `LevelSheet`, `Sprite`, `Prop`, `Marker` (TypedDicts), `LEVEL_VERSION` |
| `sound.py`                   | `Sound`, and the list of a game's sounds: `GameSounds`, `CharacterSounds`, `MemberSounds`, `Cue`, `GameSound`, `SpokenLine`, `GameDialog`, `DialogLine` (TypedDicts), `SOUNDS_VERSION` |
| `adapter.py`                 | `Adapter(name, label, sheet, level, sound, recognises, marks)`, `SheetWriter(file_of, render)`, `LevelWriter(pictures, render, reference=by_path)`, `LevelFiles`, `SoundWriter(file_of, render)`, `MarkWriter(write, read)` (what the host says of a file, kept in it), `Registry`, `level_path(folder, ending)` (a level's own file, named after its folder) |
| `schema/sheet.schema.json`   | the sheet's JSON Schema (draft 2020-12), version `SCHEMA_VERSION`           |
| `schema/level.schema.json`   | the level's, version `LEVEL_VERSION`; its sheets `$ref` the sheet's         |
| `schema/sound.schema.json`   | a sound's                                                                   |
| `schema/sounds.schema.json`  | the list of a game's sounds, version `SOUNDS_VERSION`                       |

## A sheet

The atlas sprite-packer writes beside its png: pixels, y down, origin at the sheet's top left.
A frame is its rectangle on the sheet and the frame it was cut from (`source`: full size and
where the trimmed rectangle sat); an animation plays frames by index, each for its
milliseconds, `loop` times (`0` for forever). Other keys are kept and ignored; a host putting an
atlas in a file that leaves this computer cuts it with `sheet_of`, since they may name local folders.

## A level

A 2D level, pixels, y down: drawn layers (back to front, `front` ones over the sprites), tile
layers (a picture cut into a grid, solid tiles, cells), the sheets its sprites play, sprites
(standing with a pivot of their first frame on a point), props (a picture on its bottom centre,
solid or not) and markers. Every file it names is a `/` path under the game's folder the host
chose and writes, in a kind the adapter imports (`LevelWriter.pictures`); the adapter adds its own
files under `folder` (`level_path` names the main one) and says how the game names a file
(`reference`; by its path unless the engine says otherwise). The host decides what
goes, what is held back, and how big each thing is drawn; the adapter only says it.

## A sound

A name, the takes the game picks between, each named as the engine's file is to name it, and
whether it loops. Where a take's format can carry the loop it does (a wav's loop points,
workbench-export's `with_loop`); an adapter whose engine keeps it elsewhere reads `loop`.

`GameSounds` is a file of the host's own, `sounds.json`, the same for every engine and read by the
game, not by an adapter: which sound goes with which action of whom, from which frame, the sounds
that are nobody's by name, and the recorded lines, a character's by name and a dialog's in order. Its paths are under the folder it is in.

```json
{
  "version": 1,
  "characters": {
    "fox": {
      "actions": {
        "jump": [
          {
            "id": "sounds/characters/fox/jump",
            "file": "sounds/characters/fox/jump.tres",
            "takes": ["sounds/characters/fox/jump_1.wav", "sounds/characters/fox/jump_2.wav"],
            "loop": false,
            "gain_db": 0.0,
            "frame": 0,
            "sheets": ["fox/jump"]
          }
        ]
      },
      "named": {},
      "lines": {}
    }
  },
  "game": {},
  "dialogs": {
    "at_the_gate": {
      "id": "5b1c22d0",
      "name": "At the gate",
      "lines": [
        {
          "id": "voices/dialogs/at_the_gate/9f3e77a1",
          "file": "voices/dialogs/at_the_gate/9f3e77a1.tres",
          "takes": ["voices/dialogs/at_the_gate/9f3e77a1_1.wav"],
          "loop": false,
          "gain_db": 0.0,
          "words": "Who goes there?",
          "language": "english",
          "line": "9f3e77a1",
          "speaker": "fox"
        }
      ]
    }
  }
}
```

A variation is a member of its base's `variations`, and `follows` names the actions it makes as its
base does.

## An adapter

```python
from export_model import Adapter, Registry, SheetWriter

godot = Adapter(
    "godot",
    "Godot 4",
    sheet=SheetWriter(file_of=lambda png: png.rsplit(".", 1)[0] + ".tres", render=sprite_frames),
    recognises=lambda root: (root / "project.godot").is_file(),
)
engines = Registry([godot, unity, aseprite])
engines.writer("godot", "sheet").render(atlas, animation="walk", fps=10)
```

A writer is pure: it reads the model and answers text. Its output is what a game folder's
ledger hashes, so a change to it marks every exported file as an update: the adapters keep
golden files of their output and a change to one is made on purpose.

## Tests

```powershell
uv run pytest
```
