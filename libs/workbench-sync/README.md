# workbench-sync

Documents that only the server writes. The page and any other writer (another tab, a script, an
agent) send *changes* to a document, not the whole of it. The server applies each change to the
document as it is now, keeps it, and tells everyone who is listening. It is a library only: no
command, no routes, no pages, and no dependencies but [workbench-fs](../workbench-fs/README.md),
which writes its files whole. It knows nothing of the app.

asset-workbench is its user. The board is the first document kept this way
(`src/asset_workbench/board.py`, `docsync.py`, `features/core/routes/sync.py`; the page's copy of the rules
is `ui/static/lib/sync/`). See `docs/spec/sync.md`.

## What it holds

| Module     | What it gives                                                                                  |
| ---------- | ---------------------------------------------------------------------------------------------- |
| `ops.py`   | `Shape` (a document's collections and its cleaner); `validate`, `apply`, `diff`, `touched`; `OpError` |
| `store.py` | `DocStore`: `read`, `apply(Batch)`, `replace`, one lock per path; `Batch`, `Written` |
| `bus.py`   | `ChangeBus`: `publish`, `since(seq)`, `wait(seq, timeout)`; `epoch`, `last`                     |

## A document and its changes

A document is a JSON object made of plain fields and *collections*: ordered lists of entities,
each with a string `id`. There are four changes:

| Op      | Fields                          | What it does                                                        |
| ------- | ------------------------------- | ------------------------------------------------------------------- |
| `set`   | `coll?`, `id?`, `fields`, `unset` | merges fields into one entity, or into the document's own fields   |
| `put`   | `coll`, `id`, `entity`, `after?`  | adds a whole entity or replaces one; `after` places it (None: first) |
| `drop`  | `coll`, `id`                      | takes an entity away                                                |
| `order` | `coll`, `ids`                     | puts the named entities first; the rest follow in their old order   |

The rules for merging:
- changes apply in the order they arrive;
- within one field, the last writer wins;
- a `set` on an entity that is gone is ignored and reported back;
- a `put` brings an entity back;
- a `drop` of something that is not there does nothing.

`diff(before, after)` gives the changes that turn one document into the other, one per entity
changed, so two writers who changed different things both keep their changes.
`tests/fixtures/ops.json` holds the cases both copies of these rules must answer alike.

## Using it

```python
from workbench_sync import Batch, ChangeBus, DocStore, Shape

BUS = ChangeBus()
STORE = DocStore(BUS)
BOARD = Shape(("items", "edges"), clean=clean_board)

doc, rev = STORE.read("board/1", path, BOARD)
done = STORE.apply("board/1", path, BOARD, Batch(ops, client="tab-3f2a", seq=12))
done.doc, done.rev, done.ignored  # as kept, cleaned
BUS.since(seq)  # events after seq; None if some were missed: reread
```

- The file holds the document plus its `rev`, which rises by one with every change.
- A `Batch` sent again with the same `client` and `seq` gets its first answer back and is not
  applied twice.
- A file edited by hand while the server runs is noticed on the next read: the store takes the
  edit, raises the `rev` and announces the change.
- `scope=` on `read`, `apply` and `replace` says whose document it is (a host's token, such as
  its game): every event about the change carries it as `scope`, so a listener can tell one
  scope's changes from another's. Without it the event has no `scope`.

## Tests

`uv run pytest` (through `python scripts/docker_tests.py libs/workbench-sync` on this machine).
