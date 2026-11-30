# workbench-mcp: the boards as MCP tools

An MCP server (`apps/workbench-mcp`, Go) through which an agent such as Claude Code reads and changes
a game's boards. It relays the running workbench's agent tools (`GET /agent/tools`, `POST
/agent/tools/{name}`, `docs/spec/agent-tools.md`): the workbench runs every tool, and the relay
knows no board. What an agent does lands on the open board as a change from elsewhere
(`docs/spec/sync.md`): ringed, with *N things changed elsewhere · undo*.

Code:
- `apps/workbench-mcp`: `cmd/workbench-mcp` (stdio), `internal/find` (where the workbench is),
  `internal/api` (the two tool routes), `internal/relay` (each listed tool registered, each call
  forwarded, the answer mapped to MCP content).
- The tools themselves: asset-workbench's `features/core/board_tools/`, registered in
  `agent_tools.py`'s registry (`libs/workbench-agent`), described in workbench-api's
  `schema/agent-tools/`.

The architecture is drawn in `docs/spec/agent-tools.md`.

## The tool list

- **The workbench's.** At start the relay asks `GET /agent/tools` and offers each tool as it is
  listed (name, words, input and output schema, and `annotations`: a tool that only reads is
  `readOnlyHint`), through the SDK's raw `AddTool`. A tool added in the workbench reaches an
  agent without rebuilding Go. What the workbench lists beside those (`says`, the page's words
  for a call) is left out.
- **When the workbench is not running at start,** the list built in is offered:
  `internal/relay/tools.json`, a copy of asset-workbench's `agent_tools.json` made by `test.sh`
  and `task mcp:tools` (untracked) and embedded, less the tools marked `chatOnly` (`web_search`:
  the server offers it only to the board's chat, and never lists it for an agent). A call then
  says the workbench is not running.
- **The list follows the workbench's.** The relay asks `GET /agent/tools` every 5 seconds, whether
  or not the workbench answered at start: a tool it lists that is new or changed is registered,
  one it no longer lists is removed, and the client is told the list changed
  (`notifications/tools/list_changed`). While the workbench does not answer the list stays as it
  is.
- **A call** is forwarded unchanged as `POST /agent/tools/{name}` with `X-Agent-Client:
  mcp-<hex>`, one id per process. The workbench checks the arguments against the schema. Its
  answer is mapped: `image` to `ImageContent`, `text` to `TextContent` (the result's JSON when
  there is neither), `result` to the structured content. A refusal is the tool's error text,
  `message (code)`, followed by each problem in its `errors` (`; field: message`).

## Tools

| tool              | does                                                                | batch                  |
|-------------------|---------------------------------------------------------------------|------------------------|
| `list_boards`     | the open game's boards, and which one is shown                      | (read)                 |
| `read_board`      | a board as text: groups and what they hold, notes, swatches, pictures, drawings, relations; every one with its id | (read) |
| `new_board`       | a board, named; it becomes the active one                           | (`POST /board/boards`) |
| `add_note`        | a note or a page, below everything, beside `near`, or into `group`  | `put` (+ group `set`)  |
| `add_swatch`      | colours with optional names                                         | `put`                  |
| `list_pictures`   | the open game's renders, the newest first, then what else the library keeps: each one's `render_id`, `library_id` once kept, name, kind, tags and the start of its prompt; `kept`, `kind`, `limit` (40) | (read) |
| `list_characters` | the open game's catalog characters: id, name, role, the start of the description, and the portrait, references and sheets of each with their `library_id` | (read) |
| `add_picture`     | a picture from a `file` (uploaded), a `library_id` or a `render_id`; 240 on its long side unless `size` | `POST /board/picture`, `put` |
| `add_sound`       | a sound: a kept track by its `library_id` (`list_pictures`, `kind: track`), pointed at | `POST /board/picture`, `put` |
| `add_character`   | a catalog character's card, by its `character` (id or name, `list_characters`), nothing copied | (catalog read), `put` |
| `relate_characters` | a tie between two catalog characters (`from`, `to`, `kind`, `label`, `both_ways`, `note`), kept in the catalog; one they have is changed | (catalog write, no batch) |
| `give_item`       | an item for a catalog character (or a variation, made when missing) to hold or wear, in a slot | (catalog write, no batch) |
| `create_character` | a new character in the catalog: `name`, `role`, `description`, `tags`, `variant_of`; a name it has is refused | (catalog write, no batch) |
| `add_variation`   | a variation of a catalog character, its own `name`, and the animation types it `own`s | (catalog write, no batch) |
| `list_tags`       | the game's tags, the most used first, with how many carry each and its old spellings | (read) |
| `find_tagged`     | the things carrying `tags` (every one, or any), among `kinds`, with all their tags | (read) |
| `tag`             | tags `set`, put on and taken off characters, backgrounds, assets, saved prompts and library entries; without `set` nothing else changes | (catalog write, no batch) |
| `tidy_tags`       | a tag renamed, tags merged into one, or a tag removed from everything | (catalog write, no batch; destructive) |
| `add_drawing`     | a drawing of the strokes given (`pen`, `colour`, `size`, `points` as x, y pairs) | `put` (the server stores the strokes as a vector) |
| `add_group`       | a named group round `holding` where they are, or empty below        | `put` + `set group`s   |
| `edit_note`       | a note's or page's whole text                                       | `set text`             |
| `relate`          | a relation from → to with a label (one each way)                    | `put` on edges         |
| `move_into_group` | things into a group, or out of their groups                         | `set`s                 |
| `remove`          | things or relations; a thing's relations go too, a group's things stay | `drop`s             |
| `view_picture`    | a picture on the board as an image the model sees, shrunk to `size` (1024) on its long side | (read) |
| `read_palette`    | a picture's colours, the most important first, with role and share; accents kept unless `fold` | (read) |
| `list_recipes`    | the game's recipes, each with its id, what a run of it is made on, and its steps | (read) |
| `run_recipe`      | a run of a recipe on a board or one group of it, on the recipes line; answers the run's id at once | (a run, not a batch) |

- **One call is one change.** Each tool call is one batch, so it is one rev and one undo on the
  page.
- **A board is read for every call.** Nothing is cached, so a change made in between is never
  overwritten. A field set on something removed meanwhile is ignored and counted in `ignored`.
- **Ids.** New ids are 8 characters of `[a-z0-9]`, like the page's. The batch's client is
  `mcp-<hex>`, one per process, and the workbench numbers each client's batches. A call whose
  answer was lost is not sent again: a call makes new ids, so the store could not know it had
  seen it; the agent reads the board instead.

## Placement and groups

A model never names coordinates.

- **Where a new thing goes** (`board_tools/place.py`):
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

- A call the schema refuses (too long, a bad id, an unknown field) is `agent.bad_args`, with each
  problem in `errors`; the error text names every one, so a model puts them right in one go.
- A refusal by the workbench comes back as its message with its code, for example
  `there is no board 9 (board.missing)`.
- An id the board does not have is refused with what to do ("read_board names them",
  `agent.no_thing`).

All of these are the tool's error text, which a model can act on.

## Tests

- **The tools** are asset-workbench's: `tests/core/test_board_tools.py` (placement, each tool's
  batch, the registry's checks, the routes), ported from the Go tests by name.
- **Go unit tests:** the client (refusal shape and its problems, the writer's name) and the relay
  over the SDK's in-memory pipes (a call forwarded, the answer mapped, the embedded list without
  the chat's tools, the workbench's list replacing it, a tool it stops listing removed).
- **`cmd/workbench-mcp/workbench_test.go`** (Linux, `WORKBENCH_MCP_E2E=1`, so only in the Docker
  runner) builds the binary, starts asset-workbench on a new game, and drives the binary over
  stdio. It did not change when the tools moved into the workbench, as the proof that an agent
  sees nothing different.
- **Running them:** `test.sh` copies the tool list in and runs `go test`. The runner
  (`scripts/docker_tests.py`) calls it for a project with a `go.mod`, and `affected-tests.py` runs
  it when the board tools, their routes or their description change.

## Decisions

- 2026-11-05. The user asked for an MCP server for the board (2026-11-04), parked it until the
  board was kept by the server, then chose:
  - Go, on the official `modelcontextprotocol/go-sdk`, for a light single binary;
  - boards only;
  - `apps/workbench-mcp`;
  - finding the workbench through the lock, else `--url`;
  - the contract generated from a schema project of its own that references workbench-api's
    components rather than copying them (retired the same day, below).
- 2026-11-05. Pictures and drawings were added (the user: "we dont need the generating things as
  we can do that"):
  - `add_picture` takes a file path, a library entry or a render, never generates; a file is read
    here and uploaded, so the agent and the workbench need not share a folder;
  - `add_drawing` takes strokes in any coordinates; they are moved to their own corner with room
    for the widest pen, and the drawing's frame is that box up to 480 on its long side (or `size`);
  - `view_picture` answers the picture itself (`ImageContent`), shrunk to `size`; a format that
    cannot be decoded is sent as it is when under 4 MB;
  - an add the workbench's clean leaves out (ink past the board's limit) is an error, not an id.
- 2026-11-05. The tools moved into the workbench (the user, for the board chat: "can the mcp and
  toolist use same openAPI schema?"; picked: the server runs every tool). They are described in
  workbench-api and run in Python (`features/core/board_tools/`); this server became a relay of
  `/agent/tools`, and `schemas/workbench-mcp`, `internal/{board,place,picture,contract,tools}` and
  go-jsonschema went. The integration test stayed as it was and passes.
- 2026-11-08. `list_recipes` and `run_recipe` joined the list (recipes canvas, E1, 97bdd5ec): an
  agent starts a run the person follows in the recipes place, so the server is no longer boards
  only. They came through the relay unchanged; the tables here caught up on 2026-11-11.
- 2026-11-11 (review). The list is kept in step with the workbench's for as long as the relay
  runs, removals included; before, it was asked for only until the workbench first answered and
  was only ever added to, so the built-in copy's `web_search` (the chat's own) stayed offered to an
  agent. A tool only the chat is offered is marked `chatOnly` in `tools.yaml` and the list, and the
  built-in copy leaves it out; `test_board_tools.py` checks the mark against what an agent is
  offered. A refusal's text carries its `errors` too.
- 2026-11-12. `list_pictures` joined the list. An agent (and the board's chat) could add a
  picture by a render's or a library entry's id but had no tool that named one, so *put her
  kept render on the board* ended in a guessed id and `render.missing`. It came through the
  relay unchanged.
- 2026-11-13. `list_characters` joined the list (the user: a tool to add a character's
  reference from the catalog, or its sheet, and for MCP too). The catalog's characters were
  out of reach: `list_pictures` lists library entries but not whose they are. It names each
  character's portrait, references and sheets by `library_id`, which `add_picture` already
  takes, so adding stayed one tool. It came through the relay unchanged. A frame-set link
  is listed without an id: putting a set's first frame on a board is not built.
- 2026-11-14. `add_sound` joined the list with the board's `sound` kind ([board](sections/board.md)): a kept track on a board by its `library_id`. It came through the relay unchanged.
- 2026-11-14. `add_character` joined the list with the board's `character` kind: a catalog
  character's card on a board by its id (`list_characters` names them). It came through the
  relay unchanged.
- 2026-11-17. `relate_characters` joined the list with the catalog's ties between characters
  ([catalog](catalog.md#relationships)): it writes the catalog, not a board, and the board shows
  the tie between the two cards by itself. A proposed turn of the chat is not offered it
  (`relation.ask_first`), as with `run_recipe`. It came through the relay unchanged.
- 2026-11-20. `create_character`, `add_variation`, `tag` and `list_tags` joined the list (the
  user: tools to add characters to the catalog, their variations and tags). They write the
  catalog, not a board, like `relate_characters`; a proposed turn of the chat is not offered
  the three that write. `add_character`'s words now say it makes no character. They came
  through the relay unchanged.
- 2026-11-30. `find_tagged` and `tidy_tags` joined the list, and `tag` takes `set`: an agent finds
  what carries a tag and tidies the vocabulary as the tags tab does. `tidy_tags` is destructive
  (a merge or a removal rewrites every store) and never proposed. They came through the relay
  unchanged.
- **Left out:**
  - generating pictures (an agent has its own ways);
  - make…;
  - export;
  - removing a board, which the page asks about first.
- **Open:** the outside-change toast could name the writer ("Claude added 3 things") from the
  batch's `client`, but that is a visible change and needs a canvas first. The binary is not in
  the installer yet.
