# Documents the server writes (sync)

A document the page edits, and that more than one writer may change (another window, a script,
an agent), is written only by the server. Writers send **changes**, never the whole document.
The server applies them to the document as it is at that moment, keeps it, and tells everyone
who is listening. The board is the first document kept this way; story dialogs, catalog scenes
and levels still save whole and are candidates for it.

Code: `libs/workbench-sync` (stdlib only: the operations, the store, the bus);
asset-workbench's `docsync.py` (one store and one bus for the process), `features/core/routes/sync.py`
(`/sync/stream`), and the page's `lib/sync/` (`ops.ts`, `stream.ts`, `synced_doc.ts`).

## The model

- **A document** is a JSON object: plain fields, and *collections*, each an ordered list of
  entities with a string `id`. A `Shape` names the collections and the host's cleaner, which runs
  after every change (the board's is `board.clean` plus storing drawings as vectors).
- **Operations** (`v: 1`):
  - `set {coll?, id?, fields, unset}` merges fields into one entity, or into the document's own
    fields;
  - `put {coll, id, entity, after?}` adds an entity or replaces it whole;
  - `drop {coll, id}` removes one;
  - `order {coll, ids}` reorders a collection.
- **Merging** follows the same rules on the server and the page:
  - operations apply in the order they arrive;
  - within a field, the last writer wins;
  - a `set` on an entity that is gone is ignored and counted in `ignored`, so a removal wins over
    an edit;
  - a `put` brings an entity back;
  - a `drop` of something that is not there does nothing;
  - `order` puts the ids it names first, then the rest in their old order.
- **`diff(before, after)`** gives one operation per entity changed. So one window moving a note
  while another rewrites it keeps both changes.
- **Parity:** `libs/workbench-sync/tests/fixtures/ops.json` holds the cases both copies of the
  rules must answer alike. pytest runs them against the Python copy, and
  `tests/ui/unit/sync_ops.test.ts` runs them against the page's copy, in Node.

## The store and the bus

- A document's file holds the document plus `rev`, which rises by one with each change that
  actually changes something.
- Every write to a path takes that path's one lock for the whole process (`DocStore.lock`), so
  two requests never lose each other's change.
- A batch carries `client` and `seq`. A batch sent again is answered from memory (the last 64
  answers per path are kept) and is not applied twice.
- The store remembers the hash of what it last wrote. If it finds the file different, the file
  was edited by hand while the server ran: the store keeps the edit, raises `rev` and announces
  it. This is not supported use, but nothing is lost.
- `ChangeBus` numbers every event with `seq` and keeps the last 1000.
  - A listener resuming from an older `seq`, or from another `epoch` (a new process), is told
    `reset`.
  - Events are `doc {doc, rev, client, batch, scope}` (e.g. `doc: "board/2"`) and
    `list {list, scope}`. `scope` names the game (`docsync.scope_of(folder)`, the token a board's
    answer carries too): the store is told it on every read and write (`scope=`) and puts it on
    the event. One bus serves every game; its `seq` counts them all.

## The wire

- `GET /board/boards/{id}.json` answers the board, plus `rev`, `epoch`, and `scope` (the
  request's game as a short token, the one its events carry).
- `PATCH` (same path) takes `{v, client, seq, ops}` and answers the board as kept, plus `rev`,
  `ignored` and `repeated`.
- A bad batch is refused with `sync.bad_op`, `sync.batch_too_large` or `sync.bad_version`.
- `PUT` still replaces a board whole, for imports and older callers.
- `GET /sync/stream` is server-sent events with ids of the form `<epoch>:<seq>`.
  - It starts with `hello`, or with `reset` when the `Last-Event-ID` sent back cannot be resumed
    from.
  - Under a game's prefix (`/games/<id>/sync/stream`, ADR 0009) it tells that game's events only
    (and any that name no game); without one, every game's, until the unprefixed routes go.
  - Then it sends events as they happen, with a ping after 15 s of quiet.
  - The browser reconnects by itself; when it gives up for good (an answer it cannot read, as
    while the server restarts) the page opens it again 5 s later (`lib/sync/stream.ts`).
  - The page asks for it under its game's prefix (`/games/<id>/sync/stream`, built by
    `lib/api.ts`'s `syncStream`) and opens it again under the new prefix when it opens another
    game (ADR 0009).

## The page

`SyncedDoc` (`lib/sync/synced_doc.ts`) holds `base`, the document as the server last kept it.
The page's own copy changes freely.

- **Sending:** `push()` sends `diff(base, local)`, one batch at a time, so batches arrive in
  order. `seq` is shared across the whole page load (`nextSeq`), so it is never reused, even when
  a board is opened again.
- **Answer:**
  - The answer becomes the base.
  - The page's copy is rebased onto it: what the page changed since sending is applied on top.
    The rebase is quiet when only this batch landed, which is how the server's cleaning is taken
    up.
  - When `rev` jumped by more than one, someone else also wrote, and `onLocal` reports an
    outside change.
- **Heard:** a `doc` event from another client with a newer `rev` makes the page reread the
  document and rebase onto it the same way. `hello` and `reset` also reread.
- **Offline:** a send that gets no answer, or a 5xx, is resent unchanged (same `seq`) after 0.5 s,
  1 s, 2 s and so on, up to 30 s. The status is `offline`.
- **Refused:** a coded 4xx stops sending (status `failed`) until `reload()`. `flush()` (an export
  waits for it) rejects with the refusal meanwhile.
- **Kept:** changes not sent yet, those made while a batch is out and those made just before the page
  goes (`pagehide`) included, are mirrored to `localStorage` under
  `sync.pending.<scope>.<key>` and put back on the next load. The server runs on a free port, so
  they survive a reload, not a restart of the workbench.
- **Elsewhere:** what the page writes to a document it does not show goes as another client
  (`CLIENT_ELSEWHERE`), so the document opened meanwhile hears it.
- **Undo** stays the page's own snapshots. An outside change pushes the snapshot from before it,
  so ctrl+Z restores that snapshot, and the restore goes out as an ordinary diff. Undo therefore
  sends only what it changes back.

## Adopting it for another document

1. Give the document's model a `Shape` (its collections and its cleaner), and have its writes go
   through `docsync.STORE` with a key like `"level/<area>"`.
2. Add a `PATCH` beside its read, answering `rev`, `epoch` and `scope` the same way, with its
   schema in `schemas/workbench-api/`.
3. On the page, build a `Wire` (`read`, `send`) and hold a `SyncedDoc`. Decide what an outside
   change looks like there; the board's choice is a ring, a keyed info toast and one undo step
   (`docs/design/decisions.md`).

## Decisions

- 2026-11-04, board sync canvas (https://claude.ai/artifact/3Pv6EEjVKsXXTS4uk6U8D5), picked
  1B + 2B + 3A + 4A. The user chose:
  - only the server writes the file, so there is no file watcher;
  - changes merge per thing (per field, in fact);
  - an outside change is a toast with undo and one undo step.
- Not built: a per-document operation journal, so that a page that missed a few changes could
  catch up without rereading. Documents are small and a reread is always correct.
- Agents write through the same store: an agent tool (`docs/spec/agent-tools.md`), called by the
  board's chat or relayed by workbench-mcp (`docs/spec/mcp.md`), runs on the server as one batch
  with its own client id.
