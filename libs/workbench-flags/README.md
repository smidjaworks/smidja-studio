# workbench-flags

Features a workbench can turn on and off. The host lists its features once (a `Registry` of
`Feature`s), keeps the switches that differ from the defaults in its own settings, and asks a
`FeatureState` what is enabled. It is a library only: no command, no pages, no storage, and no
dependencies outside the standard library. It knows nothing of the app.

asset-workbench is its user (`src/asset_workbench/feature_registry.py`, `services/feature_service.py`,
settings › features). The page's word is "features"; the library is "flags" so it does not clash
with the app's `features/<area>/` folders, which are something else.

## What it holds

| Module        | What it gives                                                                                |
| ------------- | -------------------------------------------------------------------------------------------- |
| `model.py`    | `Feature`: `id`, `kind`, `label`, `added_in`, `hint`, `parent`, `requires`, `experimental`, `default`, `locked` |
| `registry.py` | `Registry`: the list, checked once; `get`, `ids`, `check(changes)`, `state(overrides)`       |
| `state.py`    | `FeatureState`: `is_on`, `is_enabled`, `blocked_by`, `enabled`, `overrides_after`, `describe`, `filter` |
| `errors.py`   | `FeatureError` and its kinds: `UnknownFeature`, `LockedFeature`, `NotAFlag`, `BadRegistry`   |

`kind` is the host's word (a place, a step, a tool, a pipeline kind); the library never reads it.

## Using it

```python
from workbench_flags import Feature, Registry

FEATURES = Registry(
    [
        Feature("board", "place", "board", "1.0.0", locked=True),
        Feature("catalog", "place", "catalog", "1.0.0"),
        Feature("story", "place", "story", "1.0.0", experimental=True),
        Feature("story.map", "tool", "the map", "1.0.0", parent="story"),
    ]
)

state = FEATURES.state(settings["features"])  # {id: bool}, only what differs from a default
state.is_on("story.map")  # its own switch
state.is_enabled("story.map")  # on, and its parent and what it requires enabled too
state.filter(rows)  # the rows whose `feature` is enabled; a row naming none is kept
settings["features"] = state.overrides_after({"story": False})  # checked, then what to keep
```

- *On* is a feature's own switch: its default, or the override, unless it is `locked`.
- *Enabled* is on with its `parent` and everything in `requires` enabled; `blocked_by` names
  what it needs that is not.
- `state(overrides)` reads a file as it is: an id not listed, a value that is not a bool and a
  locked feature's are ignored. `overrides_after` keeps the ids it does not know (a newer
  version's), drops the junk, and keeps only what differs from a default.
- `check(changes)` (and so `overrides_after`) refuses an unknown id (`UnknownFeature`), a locked
  feature (`LockedFeature`) and a value that is not true or false (`NotAFlag`); each carries the
  id as `feature`, for the host to say no in its own codes.
- `Registry(...)` refuses a repeated id, a need that is not listed, and a loop (`BadRegistry`).
- `describe()` is each feature's `described()` with `on`, `enabled` and `blocked_by`, in the
  registry's order: what a settings page draws a row from.

## Tests

```powershell
uv run pytest
```
