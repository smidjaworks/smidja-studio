# export-aseprite

The Aseprite export adapter (see `libs/export-model`): a packed sheet as Aseprite's JSON export
in its array form (`<sheet>.aseprite.json`), a frame tag per animation. Most 2D engines and
loaders read it (Phaser, LÖVE libraries, Defold, ...). A library only; it depends on nothing
but export-model and the standard library.

| Name         | What it is                                                                  |
| ------------ | --------------------------------------------------------------------------- |
| `ADAPTER`    | `aseprite`; there is no Aseprite game folder, so it recognises none         |
| `sheet_json` | the export as a dict; each animation lists its played frames under its tag  |
| `sheet_file` | `fox.png` -> `fox.aseprite.json`                                            |

Each played frame is named by its place (`"0"`, `"1"`, ...), as Aseprite writes it with the item
filename `{frame}`: a picture that plays twice is two frames of two names, and Phaser's
`createFromAseprite` finds them (it looks a tag's frames up by place). A trimmed frame keeps its
registration through `spriteSourceSize`; an animation that plays `N` times carries Aseprite's
`repeat`. `tests/golden/` holds the output byte for byte.

## Tests

```powershell
uv run pytest
```
