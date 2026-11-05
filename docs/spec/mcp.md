# workbench-mcp: the boards as MCP tools

An MCP server (`apps/workbench-mcp`, Go) through which an agent such as Claude Code reads and changes
a game's boards. It is a client of the running workbench, one more writer of the kind
`docs/spec/sync.md` describes: what it does lands on the open board as a change from elsewhere,
ringed, with *N things changed elsewhere · undo*.

Code:
- `apps/workbench-mcp`: `cmd/workbench-mcp` (stdio), `internal/find` (where the workbench is),
  `internal/api` (its HTTP slice), `internal/place` (layout and groups), `internal/board` (each
  tool's work), `internal/tools` (registration).
- `schemas/workbench-mcp`: the contract, generated into `internal/contract`.

The architecture is drawn in `docs/spec/agent-tools.md`. That page also holds the proposed move
of the tools into the server, shared with the board chat.

## The contract

`schemas/workbench-mcp` holds the contract as schemas.

- **Tools.** They are described in workbench-api (since 2026-11-05, `docs/spec/agent-tools.md`):
  `schema/agent-tools/tools.yaml` lists them in the order a model sees them, `<tool>.md` beside it
  holds what a model reads about each one, and `components/schemas/agent-tools.yaml` holds their
  inputs and answers.
- **Fields come from the API.** A field the API already has is a `$ref` into workbench-api, so
  the API's limits (a note's 20 000 characters, the id patterns, 16 colours) are the tools'.
- **The slice.** The routes the server calls are cut from workbench-api by operationId (Redocly's
  `filter-in`, `redocly.yaml`): `listBoards`, `newBoard`, `getBoardById` and `changeBoardById`.
- **Generated, untracked** (`generate.sh`):
  - `tools.json` holds each tool with every `$ref` resolved. The server hands it to the SDK as it
    is, and the SDK checks a call's arguments against it before a handler runs.
  - `types_gen.go` holds the Go types of the inputs, the answers and the slice (go-jsonschema).
    Simple references are inlined, and an `allOf` of objects is flattened.
- **Checks.** The schema project's tests check that every listed tool has its schemas and words,
  that the slice's operations exist, and that each `inputSchema` is valid and judges calls as the
  API would.

## Tools

| tool              | does                                                                | batch                  |
|-------------------|---------------------------------------------------------------------|------------------------|
| `list_boards`     | the open game's boards, and which one is shown                      | (read)                 |
| `read_board`      | a board as text: groups and what they hold, notes, swatches, pictures, drawings, relations; every one with its id | (read) |
| `new_board`       | a board, named; it becomes the active one                           | (`POST /board/boards`) |
| `add_note`        | a note or a page, below everything, beside `near`, or into `group`  | `put` (+ group `set`)  |
| `add_swatch`      | colours with optional names                                         | `put`                  |
| `add_picture`     | a picture from a `file` (uploaded), a `library_id` or a `render_id`; 240 on its long side unless `size` | `POST /board/picture`, `put` |
| `add_drawing`     | a drawing of the strokes given (`pen`, `colour`, `size`, `points` as x, y pairs) | `put` (the server stores the strokes as a vector) |
| `add_group`       | a named group round `holding` where they are, or empty below        | `put` + `set group`s   |
| `edit_note`       | a note's or page's whole text                                       | `set text`             |
| `relate`          | a relation from → to with a label (one each way)                    | `put` on edges         |
| `move_into_group` | things into a group, or out of their groups                         | `set`s                 |
| `remove`          | things or relations; a thing's relations go too, a group's things stay | `drop`s             |
| `view_picture`    | a picture on the board as an image the model sees, shrunk to `size` (1024) on its long side | (read) |

- **One call is one change.** Each tool call is one batch, so it is one rev and one undo on the
  page.
- **A board is read for every call.** Nothing is cached, so a change made in between is never
  overwritten. A field set on something removed meanwhile is ignored and counted in `ignored`.
- **Ids.** New ids are 8 characters of `[a-z0-9]`, like the page's. The client id is `mcp-<hex>`,
  one per process, and `seq` rises with each batch. A batch whose answer was lost is sent again
  unchanged, and the store answers it from memory.

## Placement and groups

A model never names coordinates.

- **Where a new thing goes** (`internal/place`):
  - below the board's lowest thing, at its left edge;
  - or to the right of `near`, moved down until it overlaps nothing but `near`'s own group;
  - or into a group, under what it holds, with the group's frame grown to hold it.
- **Sizes** are the page's: a note 220×140, a page 520×420, a swatch 46 high with 30 per colour,
  and an empty group 400×260.
- **Which group a thing is in follows the frames.** The page decides membership by geometry: the
  smallest group frame holding the thing's centre (`groupAt`), recomputed on its next edit. So
  each batch also carries the `group` fields the frames call for, judged against the board as it
  was read. A group made round things takes them. A thing moved out is placed below everything.
  Removing a group leaves its things where they are, out of it.

## Finding the workbench

The address is looked up again on every call, so a workbench started again on a new port is found:
1. `--url`, or `WORKBENCH_URL`, when given;
2. else `desktop.lock` in the workbench home (`ASSET_WORKBENCH_HOME`, else `~/.asset-workbench`),
   if a workbench answers `settings.json` there. This is the desktop app's lock, read as
   `desktop.running_url` reads it.

A workbench started from the command line writes no lock, so it needs `--url`.

## Errors

- A refusal by the schema (too long, a bad id, an unknown field) never reaches the workbench.
- A refusal by the workbench comes back as its message with its code, for example
  `there is no board 9 (board.missing)`.
- An id the board does not have is refused with what to do ("read_board names them").

All of these are the tool's error text, which a model can act on.

## Tests

- **Go unit tests** with a fake workbench that applies operations: placement, groups, each tool's
  batch, and the client's sequence numbers and resend.
- **The SDK over in-memory pipes** checks that what is offered is the contract.
- **`cmd/workbench-mcp/workbench_test.go`** (Linux, `WORKBENCH_MCP_E2E=1`, so only in the Docker
  runner) builds the binary, starts asset-workbench on a new game, and drives the binary over
  stdio.
- **Running them:** `test.sh` generates the contract and then runs `go test`. The runner
  (`scripts/docker_tests.py`) calls it for a project with a `go.mod`, and `affected-tests.py` runs
  it when the board's routes, workbench-sync or the schemas change.

## Decisions

- 2026-11-05. The user asked for an MCP server for the board (2026-11-04), parked it until the
  board was kept by the server, then chose:
  - Go, on the official `modelcontextprotocol/go-sdk`, for a light single binary;
  - boards only;
  - `apps/workbench-mcp`;
  - finding the workbench through the lock, else `--url`;
  - the contract generated from a schema project of its own that references workbench-api's
    components rather than copying them.
- 2026-11-05. Pictures and drawings were added (the user: "we dont need the generating things as
  we can do that"):
  - `add_picture` takes a file path, a library entry or a render, never generates; a file is read
    here and uploaded, so the agent and the workbench need not share a folder;
  - `add_drawing` takes strokes in any coordinates; they are moved to their own corner with room
    for the widest pen, and the drawing's frame is that box up to 480 on its long side (or `size`);
  - `view_picture` answers the picture itself (`ImageContent`), shrunk here by averaging; a format
    Go cannot decode (WebP) is sent as it is when under 4 MB;
  - an add the workbench's clean leaves out (ink past the board's limit) is an error, not an id.
- **Left out:**
  - generating pictures (an agent has its own ways);
  - make…;
  - export;
  - removing a board, which the page asks about first.
- **Open:** the outside-change toast could name the writer ("Claude added 3 things") from the
  batch's `client`, but that is a visible change and needs a canvas first. The binary is not in
  the installer yet.
