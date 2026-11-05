# export-json

The plain JSON export adapter (see `libs/export-model`): a level as the neutral model itself,
`<folder>/<folder name>.level.json`, for a game that reads it directly. The file names its schema
(`$schema`, the level schema's `$id`); every file in it is a path under the game's folder. A
library only; it depends on nothing but export-model and the standard library.

| Name           | What it is                                                         |
| -------------- | ------------------------------------------------------------------ |
| `ADAPTER`      | `json`; writes levels, recognises any folder                       |
| `render_level` | the level's file; the pictures are the host's                      |
| `level_text`   | the file's text: `$schema`, then the level                         |

## Tests

```powershell
uv run pytest
```
