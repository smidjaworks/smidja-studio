# workbench-prompts

The prompts a workbench sends its models, kept as files. The host ships its default texts as
`<id>.md` files (a package or a folder), lists them once in a `Registry`, renders them with the
values its code has, and may later lay any number of override layers over them (a user's, a
game's), checked by the same rules. It is a library only: no command, no pages, no storage, and
no dependencies outside the standard library. It knows nothing of the app, of models or of what
a prompt is for.

asset-workbench is its user (`src/asset_workbench/model_prompts/`, the *model prompts*; see
`docs/spec/model-prompts.md`).

## What it holds

| Module        | What it gives                                                                                        |
| ------------- | ---------------------------------------------------------------------------------------------------- |
| `model.py`    | `PromptSpec` (`id`, `kind`, `target`, `title`, `body`, `hint`, `editable`, `vars`, `variant`), `Var`, `Render` |
| `template.py` | `string.Template` checks: the variables a text uses, a text checked against its prompt, a render      |
| `loader.py`   | `parse` one file; `load_package` (`importlib.resources`) and `load_directory`                          |
| `registry.py` | `Registry`: the list, checked once; `get`, `ids`, `variants`, `resolve`, `render`, `check`, `state`   |
| `state.py`    | `PromptState` over layers: `text`, `render`, `is_edited`, `overrides_after`, `describe`               |
| `errors.py`   | `PromptError` and its kinds: `UnknownPrompt`, `LockedPrompt`, `UnknownVariable`, `MissingVariable`, `BadValue`, `BadTemplate`, `BadRegistry` |

`kind` (a system message, a reply contract, a fragment), `target` (what reads it) and variant
names are the host's words; the library never reads them.

## A prompt file

```text
+++
id = "board.writer.system"
kind = "system"
target = "writer"
title = "start a board: what the writer is"
hint = "the writer turns one sentence into notes and a palette"
editable = true                       # the default; false for a contract the code parses

[vars.max_notes]
type = "int"                          # str, int, or list (with a separator)
sample = 6                            # required: every prompt renders with its samples at load
required = true                       # the default; an override may leave out one that is not

[vars.colours]
type = "list"
separator = ", "
sample = ["crimson (#b3262e)"]
+++
You help someone start a video game's idea board. ... At most $max_notes notes.
```

- The file is named after its id, `board.writer.system.md`; a variant is its own file,
  `board.writer.system@qwen.md`, with the same kind, the same variables and the same `editable`.
  Folders under the root are only the host's order.
- The body is everything after the closing `+++` line, less exactly one trailing newline: a
  default renders byte for byte as the literal it replaced.
- The body is a `string.Template`: `$name` or `${name}`, `$$` for a dollar sign. Braces mean
  nothing, so a JSON example needs no escaping. A default uses exactly the variables declared.
- No conditionals: an optional section is a prompt of its own, put together by the host's code.

## Using it

```python
from workbench_prompts import Registry

PROMPTS = Registry.from_package("my_app.prompts")  # or Registry.from_directory(path)

PROMPTS.render("board.writer.system", max_notes=6)
PROMPTS.render("chat.kind", "h3")  # the variant if listed, else the prompt

state = PROMPTS.state(settings["prompts"], game_layer)  # the last layer on top
state.render("board.writer.system", max_notes=6)
settings_layer = state.overrides_after({"board.writer.system": "...$max_notes..."})
state.describe()  # rows for a settings page
```

- A render checks the values: each declared (`UnknownVariable`), every required one given
  (`MissingVariable`, an optional one left out is empty), each of its type (`BadValue`; a list
  is joined with its separator).
- Resolution, the first that is there and checks winning: the variant in the layers (the last
  layer first), the variant's default, the prompt in the layers, the prompt's default.
- `check(changes)` (and so `overrides_after`) refuses an unknown prompt (`UnknownPrompt`), one
  not editable (`LockedPrompt`), a text that is not a template (`BadTemplate`), that uses a
  variable not declared (`UnknownVariable`) or leaves out a required one (`MissingVariable`). A
  change of `None` takes a text back. Each error carries the key as `prompt` (and the variable
  as `variable`), for the host to say no in its own codes.
- `state(*layers)` reads each layer as it is: a key not listed, a text that does not check and a
  locked prompt's are ignored. `overrides_after` writes the top layer: it keeps the keys it does
  not know (a newer version's), drops the junk, and keeps only what differs from the layers
  under it and the defaults.
- `Registry(...)` refuses a repeated key, a variant without its prompt or unlike it, a body whose
  variables are not the declared ones, and a sample that does not render (`BadRegistry`).
- `Render` is the type of `Registry.render` and `PromptState.render`: hand it to the code that
  builds messages, as a model client is handed, so that code stays testable with a fake.

## Tests

```powershell
uv run pytest
```
