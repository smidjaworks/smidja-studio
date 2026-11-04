# export-unity

The Unity export adapter (see `libs/export-model`): a packed sheet as the `<sheet>.png.meta`
Unity's importer reads, a multiple-sprite texture with one named rect per frame. A library
only; it depends on nothing but export-model and the standard library.

| Name           | What it is                                                                      |
| -------------- | ------------------------------------------------------------------------------- |
| `ADAPTER`      | `unity`; recognises a folder holding `Assets/` and `ProjectSettings/`            |
| `texture_meta` | the `.meta` text; rects measured from the bottom, GUIDs fixed per sheet name    |
| `sheet_file`   | `fox.png` -> `fox.png.meta`                                                      |

A trimmed frame pivots where its untrimmed centre was. Unity plays no animation from a meta,
so `animation`, `fps` and `loop` change nothing. `tests/golden/` holds the output byte for
byte, as a game folder's ledger hashes it.

## Tests

```powershell
uv run pytest
```
