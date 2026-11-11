# workbench-events

The activity log's events as typed, versioned models. asset-workbench keeps the
log (in its catalog, one row per event) and sprite-workbench records its saves into
it; both build their events from the classes here, so a kind and its fields are
written down once. It is a library only: no command, no pages. The command-line
tools do not depend on it.

## What it holds

| Module        | What it gives                                                                 |
| ------------- | ----------------------------------------------------------------------------- |
| `model.py`    | `Event` (kind, UTC `at`, version `v`), `BuildEvent` (+ `set`), `UnknownEvent` |
| `kinds.py`    | one class per kind the log holds today: `Prompts`, `Rendered`, `Picked`, ...  |
| `registry.py` | `event_kind`, `upgrader`, `parse` (upgrades old rows), `dump`, `kinds`        |
| `sink.py`     | `EventSink`, what a library sees of a host's log: `record(event)`             |
| `schema.py`   | `json_schema()`, and `python -m workbench_events.schema` to print it as YAML  |

An event is a flat object, the same in the file and on the wire:

```json
{"kind": "rendered", "at": "2026-10-22T09:05:00+00:00", "v": 1, "count": 8, "seed": 5, "workflow": "flux.json"}
```

## Reading old rows

`parse` reads a row written by any version. A row without `v` (everything the
log held before this library) is version 1. Fields a model does not declare are
kept. A row nothing can read (an unknown kind, a version newer than this code, a
broken row) becomes an `UnknownEvent` that `dump` writes back exactly as it was,
so the host never loses a row. A host that reads with `parse` and writes with
`dump` upgrades its file the next time it writes; there is no step to run.

## Adding a kind

One class in `kinds.py`:

```python
@event_kind
class Tiled(BuildEvent):
    """A tile set was cut from a sheet."""

    kind: Literal["tiled"] = "tiled"
    count: int | None = None
```

Then give it a shape in asset-workbench's activity rail (`SHAPES` in
`ui/static/panels/activity/shapes.ts`) and regenerate the API component (below).
asset-workbench's tests fail until both are done.

## Changing a kind

Raise the kind's version by setting its `v` default, and register the step from
the old shape to the new one beside it. Steps run one version at a time:

```python
@event_kind
class Rendered(Event):
    kind: Literal["rendered"] = "rendered"
    v: int = 2
    images: list[str] | None = None


@upgrader("rendered", 1)
def _image_ids_to_images(row: dict) -> dict:
    row["images"] = row.pop("image_ids", None)
    return row
```

Keep a new field optional when old rows cannot supply it.

## The API schema

workbench-api's `schema/components/schemas/events.yaml` is generated from
here and never edited by hand:

```powershell
cd libs/workbench-events
uv run python -m workbench_events.schema > ../../schemas/workbench-api/schema/components/schemas/events.yaml
```

Then bundle the API locally (`bundle-schema.sh`, `generate-docs.sh` there); the bundle is not tracked.

## Use as a library

```toml
[tool.uv.sources]
workbench-events = { path = "../../libs/workbench-events", editable = true }
```

```python
from workbench_events import Picked, dump, parse

row = dump(Picked(count=3, set="idle"))
event = parse(row)
```

## Tests

```powershell
uv run pytest
```
