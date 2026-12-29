# workbench-mcp: the boards as MCP tools

An MCP server (`apps/workbench-mcp`, Go) through which an agent such as Claude Code reads and changes
a game's boards. It relays the running workbench's agent tools (`GET /agent/tools`, `POST
/agent/tools/{name}`, `docs/spec/agent-tools.md`): the workbench runs every tool, and the relay
knows no board. What an agent does lands on the open board as a change from elsewhere
(`docs/spec/sync.md`): ringed, with *N things changed elsewhere · undo*.

Code:
- `apps/workbench-mcp`: `cmd/workbench-mcp` (stdio), `internal/find` (where the workbench is),
  `internal/api` (the two tool routes), `internal/agenttools` (the list and its groups, and the copy
  built in), `internal/relay` (each listed tool registered, each call forwarded, the answer mapped
  to MCP content; `games.go`, the two tools of its own).
- `cmd/smidjactl` in the same project offers the same tools as commands of a terminal
  ([ctl](ctl.md)); the two share `find`, `api` and `agenttools`.
- The tools themselves: asset-workbench's `features/core/board_tools/`, registered in
  `agent_tools.py`'s registry (`libs/workbench-agent`), described in workbench-api's
  `schema/agent-tools/`.

The architecture is drawn in `docs/spec/agent-tools.md`.

## The tool list

- **The workbench's.** At start the relay asks `GET /agent/tools` and offers each tool as it is
  listed (name, words, input schema, and `annotations`: a tool that only reads is
  `readOnlyHint`), through the SDK's raw `AddTool`. A tool added in the workbench reaches an
  agent without rebuilding Go. What the workbench lists beside those (`says`, the page's words
  for a call) is left out.
- **When the workbench is not running at start,** the list built in is offered:
  `internal/agenttools/tools.json`, a copy of asset-workbench's `agent_tools.json` made by `test.sh`
  and `task mcp:tools` (untracked) and embedded, less the tools marked `chatOnly` (`web_search`,
  `web_read`, `add_web_picture`: the server offers them only to the board's chat, and never lists
  them for an agent). A call then says the workbench is not running.
- **The list follows the workbench's.** The relay asks `GET /agent/tools` every 5 seconds, whether
  or not the workbench answered at start: a tool it lists that is new or changed is registered,
  one it no longer lists is removed, and the client is told the list changed
  (`notifications/tools/list_changed`). While the workbench does not answer the list stays as it
  is.
- **Groups.** Each tool is in one or more groups (`groups` in `tools.yaml` and the list): `board`
  (the boards and what goes on them), `catalog` (characters written, the game exported), `tags`,
  `recipes`, `renders` (the render line: generate, queue, follow, stop, retry, keep), `sprites` (a
  frame set made into a sheet in the catalog, 2026-12-22), `library` (pictures found, kept, edited
  and brought in; prompts and palettes), `files` (the command-line tools on files) and `web` for
  the chat's own. A tool is in
  every group it is needed in: the lists a group's tools name their ids from are in it too
  (`list_characters` in `board`, `catalog`, `tags` and `sprites`; `list_boards`, `read_board` and
  `list_pictures` in `recipes`; `list_pictures` in `tags`, since `tag` takes a library entry by the
  `library_id` it gives, in `renders`, since `queue_render` takes a render or a library entry by
  its ids, and in `sprites`, since `make_frame_set` takes a clip's or a picture's render id), and so
  are the looks at what those ids name (`view_picture` and `read_palette` in `board`, `library`,
  `tags` and `renders`);
  `assign_animation` and `unassign_animation` are in `catalog` too. The groups `--tools` takes are the list's, so a new group
  needs no change in Go. `--tools board,tags` (or
  `WORKBENCH_MCP_TOOLS`) offers only the tools of the groups named; left out, every tool. A group
  no tool is in stops the server at start, naming the groups. The pick holds while the list
  follows the workbench's. A tool listed with no groups (a workbench from before them) is offered
  whatever is picked.
- **Two tools of its own** (2026-12-27, `internal/relay/games.go`): `list_games` and `choose_game`.
  The workbench's tools each act in one game, so which game that is belongs to the relay, and the
  workbench neither lists nor runs them; the board's chat has its game and is offered neither. Their
  words and schemas are workbench-api's all the same (`schema/agent-tools/relay.yaml`), written into
  `agent_tools.json` under `relay`, beside `tools`, and built in with it. They are in no group:
  offered whatever `--tools` picks, and never taken away when the list follows the workbench's.
  - `list_games` (reads): `games`, each with its `id`, `name`, `in_window` (left out when it is not
    known: a workbench given by `--url`) and `gone` (its folder is not where it was); `works_on`,
    the session's game; `fixed_by`, what named it at the start; `would_take`, the game the next call
    takes while there is none. It settles nothing.
  - `choose_game` (changes nothing in the workbench, but is not marked as only reading: every later
    call goes elsewhere): `game`, an id or a name in any case. A name several games have is refused
    with their ids, a game whose folder has gone is refused saying so, and one other than `--game`
    is refused naming what fixed it. No window has to show the game, and none opens.
- **A call** is forwarded unchanged as `POST /agent/tools/{name}` with `X-Agent-Client:
  mcp-<hex>`, one id per process (the batches' client; a value that does not fit, or starts
  `chat-`, is taken as `agent`). The workbench checks the arguments against the schema. Its
  answer is mapped: `image` to `ImageContent`, `text` to `TextContent` (the result's JSON when
  there is neither), `result` to the structured content. A refusal is the tool's error text,
  `message (code)`, followed by each problem in its `errors` the message does not say already
  (`; field: message`). Some clients show their model the structured content alone, so a result says
  every fact its text does ([agent-tools](agent-tools.md#now-one-tool-surface-on-the-server)).

## Tools

Groups: **b** board, **c** catalog, **t** tags, **r** recipes, **n** renders, **s** sprites, **l** library,
**f** files
(the command-line tools on files, below the table).

| tool              | does                                                                | batch                  | groups  |
|-------------------|---------------------------------------------------------------------|------------------------|---------|
| `list_boards`     | which game is open (`game`: id, name), its boards, and which one is shown | (read)                 | b r     |
| `read_board`      | a board as text: groups and what they hold, notes, swatches, pictures, drawings, relations; every one with its id | (read)                 | b r     |
| `new_board`       | a board, named; it becomes the active one                           | (`POST /board/boards`) | b       |
| `add_note`        | a note or a page, below everything, beside `near`, or into `group`  | `put` (+ group `set`)  | b       |
| `add_swatch`      | colours with optional names                                         | `put`                  | b       |
| `list_pictures`   | the open game's renders, the newest first, then what else the library keeps: each one's `render_id`, `library_id` once kept, name, kind, tags and the start of its prompt; `q` (the assets' search), `kept` (true or false), `kind`, `limit` (40), `offset`; `total` and `more` | (read)                 | b r t n s |
| `list_characters` | the open game's catalog characters: id, name, role, the start of the description, the portrait, references and sheets of each with their `library_id`, its tags, ties, held items and a variation's own animation types; one `character` in full, with its notes, artist, licence and height | (read)                 | b c t s |
| `add_picture`     | a picture from a `file` (uploaded), a `library_id` or a `render_id`; 240 on its long side unless `size` | `POST /board/picture`, `put` | b       |
| `add_sound`       | a sound: a kept track by its `library_id` (`list_pictures`, `kind: track`), pointed at | `POST /board/picture`, `put` | b       |
| `add_character`   | a catalog character's card, by its `character` (id or name, `list_characters`), nothing copied | (catalog read), `put`  | b       |
| `relate_characters` | a tie between two catalog characters (`from`, `to`, `kind`, `label`, `both_ways`, `note`), kept in the catalog; one they have is changed | (catalog write, no batch) | c       |
| `give_item`       | an item for a catalog character (or one of its variations) to hold or wear, in a slot | (catalog write, no batch) | c       |
| `create_character` | a new character in the catalog: `name`, `role`, `description`, `tags`; a name it has is refused (a variation is `add_variation`'s) | (catalog write, no batch) | c       |
| `add_variation`   | a variation of a catalog character, its own `name`, and the animation types it `own`s | (catalog write, no batch) | c       |
| `list_tags`       | the game's tags, the most used first, with how many carry each and its old spellings | (read)                 | c t     |
| `find_tagged`     | the things carrying `tags` (every one, or any), among `kinds`, with all their tags | (read)                 | t       |
| `tag`             | tags `set`, put on and taken off characters, backgrounds, assets, saved prompts and library entries; without `set` nothing else changes | (catalog write, no batch) | t       |
| `tidy_tags`       | a tag renamed, tags merged into one, or a tag removed from everything | (catalog write, no batch; destructive) | t       |
| `add_drawing`     | a drawing of the strokes given (`pen`, `colour`, `size`, `points` as x, y pairs) | `put` (the server stores the strokes as a vector) | b       |
| `add_group`       | a named group round `holding` where they are, or empty below        | `put` + `set group`s   | b       |
| `edit_note`       | a note's or page's whole text                                       | `set text`             | b       |
| `relate`          | a relation from → to with a label (one each way)                    | `put` on edges         | b       |
| `move_into_group` | things into a group, or out of their groups                         | `set`s                 | b       |
| `remove`          | things or relations; a thing's relations go too, a group's things stay | `drop`s                | b       |
| `view_picture`    | a picture (on a board by `id`, or by `library_id` or `render_id`, put on no board) as an image the model sees, shrunk to `size` (1024) on its long side | (read)                 | b t n l |
| `read_palette`    | a picture's colours (on a board by `id`, or by `library_id` or `render_id`), the most important first, with role and share; accents kept unless `fold` | (read)                 | b t n l |
| `list_recipes`    | the game's recipes `run_recipe` starts (none made on a prompt), each with its id, what a run of it is made on, and its steps with the names of their knobs | (read)                 | r       |
| `run_recipe`      | a run of a recipe on a board or one group of it, or on a render (`render_id`), on the recipes line; answers the run's id at once | (a run, not a batch)   | r       |
| `list_runs`       | the recipe runs, the newest first (or one, `run`): state, where and why one is parked, its error, and each step done or not with what it made (render ids with their library ids, a frame set, a library entry) | (read)                 | r       |
| `list_renders`    | the render line, the newest job first: id, kind, label, state, the ComfyUI host it was sent to, progress while it runs, error, what it made (render ids with their library ids); `state`, `limit` (20), `offset` | (read)                 | n       |
| `queue_render`    | a render put on the render line, answered at once (`job_id`, jobs `ahead`, whether the line is `paused` and why): `way: again` (an asset as it was made, with a new `seed` or other words, `prompt`) or `way: edit` (a picture changed by `instruction` through an edit pipeline, `pipeline` and `seeds` as the edit dialog remembers them; more pictures in `slots`, a `canvas`, and a clip of it, `seconds` long, through a pipeline that makes clips) | (a job, not a batch)   | n       |
| `list_pipelines`  | the pipelines a render can be made with: `ref`, what each makes and `needs` a picture for, the `slots` it takes pictures in, what ComfyUI is `missing` for it, the one `chosen`; where more than one ComfyUI is saved, the `hosts` (in use, whether each answers) and the `host` a pipeline runs on; for one named (`pipeline`), its `settings` | (read, agents only) | n       |
| `generate`        | something new from a `prompt` on the render line, answered at once: `pipeline`, `count`, `seed`, `size`, `lyrics`, `settings` | (a job, not a batch; agents only) | n       |
| `stop_render`     | one job of the render line stopped, by its `job_id`; at once, or `after_this` | (the line; destructive; agents only) | n       |
| `keep_pictures`   | renders kept in the library, each with its `library_id`              | (library write, no batch; agents only) | n       |
| `view_frames`     | a set's frames (its current `version`, or another; `indices`) as one numbered image the model sees | (read, agents only) | s       |
| `set_frame_version` | an earlier or later version of a set made its current one           | (a switch, no version; agents only) | s       |
| `list_frame_sets` | the game's frame sets: kind, frames, current version and every version, the sheets packed from each with their animations and `library_id`; one `set` | (read)                 | s       |
| `make_frame_set`  | a frame set from a clip (`render_id`, `start`/`end` seconds, `max_frames` to stop after), pictures (`render_ids`) or a `folder`, named; the open set stays open | (a set, not a batch)   | s       |
| `pick_frames`     | the frames kept as the set's next version: `indices` as `view_frames` numbers them, or `keep` of the pick page's suggestions (`way: spread`) or of the poses (`way: poses`, `loop`) | (a version)            | s       |
| `sequence_frames` | the frames named (`frames`: `8,10,13,10`, `7-51/2`), in that order and as often as named, as the next version | (a version)            | s       |
| `remove_background` | the set's background removed (`method`, `tolerance`, `color`, `everywhere`; `one_color` for the whole set, answered) as its next version | (a version)            | s       |
| `clean_frames`    | the strays a cut leaves (edge leftovers, specks, pinholes) taken out as the next version; none leaves it as it was | (a version)            | s       |
| `place_frames`    | every frame cut to a box of one `size`, `at` a place per frame (or one), as the next version | (a version)            | s       |
| `size_frames`     | every frame's character at one `height` (the median), its `anchor` (feet) on one line, one frame size, or the set brought `to` one size or cut to a `crop`, as the next version | (a version)            | s       |
| `warp_frames`     | every frame laid on a `floor` or a `wall` of an isometric room (`tile`, `wide`), its four `corners` pulled, or a part made flat (`from`, `to`), as the next version             | (a version)            | s       |
| `make_sheet`      | the set packed into a sheet (`mode`, `columns`, `padding`, `trim`) with an animation of every frame (`animation`, `fps`, `loop`); answers the sheet's `library_id` | (a sheet in the library) | s       |
| `assign_animation` | a sheet's animation as a catalog character's `anim_type` slot (made first when `create` says how), as the catalog's assign does | (catalog write, no batch) | s c     |
| `unassign_animation` | a character's slots of an animation type taken out of the catalog | (catalog write, no batch; destructive) | s c     |

Agents only too, each through the app's own routes (2026-12-22,
[agent-tools](agent-tools.md#who-is-offered-what)): `read_catalog`, `edit_character`,
`save_catalog_entry`, `take_back`, `export_game` (**c**); `list_saved`, `save_prompt`, `save_palette`,
`edit_picture`, `import_files` (**l**); `read_colour_groups` (**l**, **s**); `change_frame_set` (**s**);
`retry_render` (**n**); `rename_board` (**b**). While the voices feature is on, the group `voices` has
`design_voice`, `list_lines`, `write_lines`, `record_lines` and `pick_takes`, with `list_characters`,
`edit_character` and `list_renders`, and while the sound effects are on too `list_sounds`,
`write_sounds` and `make_sounds`. The group `library` also has `list_pictures`,
`view_picture`, `read_palette` and `keep_pictures`. The relay hands a client no `outputSchema`: a third
of the list, and nothing a call needs.

The group `files` (2026-12-22) is the repo's command-line tools, on files and folders of this
computer by their whole paths, called at `POST /files/{name}` under no game: `files_extract_frames`,
`files_pick_frames`, `files_sequence_frames`, `files_remove_background`, `files_clean_sprites`,
`files_place_frames`, `files_size_frames`, `files_warp_frames`,
`files_pack_sprites`, `files_build_animation`, `files_colour_groups`, `files_recolour_sprites`,
`files_contact_sheet`, `files_extract_palette`, `files_cut_list`, which takes a whole list of
pictures through the cut in one call, and `files_tiled_set`, which writes tilesets and a project's
types for Tiled from one list. The app has to run; no game has to be open. A
command may take ten minutes and a long set's tool a few, so the relay waits eleven for any call;
one still unanswered is said to be possibly still at work, so it is not simply called again
([agent-tools](agent-tools.md#who-is-offered-what)). A call the client takes back is dropped here
too, and the workbench then stops its command.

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
   if a workbench answers `settings.json` there within 5 s. One that is there and takes longer is
   refused as busy (*did not answer in time; it may be busy: try again in a moment*), not as not
   running. This is the desktop app's lock, written by
   `desktop.py` (`desktop.lock_path`).

`task run` keeps the lock too while its window is open (`scripts/run-window.py`), unless an installed
app that answers holds it. A workbench started from the command line (`task run:dev`) writes no lock,
so it needs `--url`.

The game the tools act on is the session's (`find.Session`, one for each process), named by the
routes' prefix, `/games/<id>/` ([ADR 0009](../adr/0009-a-window-per-game.md)). It is settled once,
and stays whatever window the person opens, closes or switches to later:
1. `--game <id>`, or `WORKBENCH_GAME`, when given (or the address of a game's page in `--url`). It
   holds for good: `choose_game` takes no other;
2. else the game chosen with `choose_game`, until another is;
3. else, the desktop app found by its lock, the one game it shows in a window at the first call that
   needs a game, read from the
   home's `windows.json` (`{"games": [...]}`, written by desktop-shell's `internal/windows`). With
   none it refuses (*no game is open in a Smidja Studio window*), with several it refuses naming
   each by its id and name, and says to choose one with `choose_game` (smidjactl: with `--game`);
4. else it refuses the same way: with an address given (`--url`) and no game; with no `windows.json`
   it is the refusal of none. The workbench keeps no open game for every window, so there is no
   unprefixed fallback (a game route without the prefix is refused, `game.unnamed`).

A session's game that has gone since (taken off the list, `project.missing`; its folder moved,
`project.folder_gone`) is not replaced by another: the refusal says that it has gone, and that
`choose_game` takes another.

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
  the chat's tools, the workbench's list replacing it, a tool it stops listing removed). The game: a
  session keeps its first one, one is chosen by id or name or refused (`internal/find/game_test.go`),
  and the relay's two tools with their hints (`internal/relay/games_test.go`).
- **`cmd/workbench-mcp/workbench_test.go`** (Linux, `WORKBENCH_MCP_E2E=1`, so only in the Docker
  runner) builds the binary, starts asset-workbench on a new game (`internal/workbenchtest`), and
  drives the binary over stdio. It did not change when the tools moved into the workbench, as the proof that an agent
  sees nothing different.
- **Running them:** `test.sh` copies the tool list in and runs `go test` (against a real workbench
  with `-count=1`: Go's kept results know nothing of the workbench's Python). The runner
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
- 2026-11-08. `list_recipes` and `run_recipe` joined the list (recipes canvas, E1, 5bf19763): an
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
- 2026-12-18. Groups and `--tools` (the user, on whether the server offers too many tools; picked
  over a second server of search and execute, which would have put every tool behind one
  permission and one unchecked argument object, while Claude Code already loads an MCP tool's
  schema only when it is needed). With the same review: `create_character` lost `variant_of`
  (`add_variation` made the same variation; its answer lost `variation_of` with it), the `board`
  argument's words, repeated in 18 tools, no longer speak of the chat, and `give_item`'s `layer`
  says *its* body. `add_picture` still names none of `file`, `library_id`, `render_id` as
  required: exactly one is checked when it runs, since the Claude API refuses a `oneOf` at the
  top of a tool's input.
- 2026-12-20. The tools review: `view_picture` and `read_palette` look at a kept picture or a
  render where it is (`library_id`, `render_id`, exactly one with a board's `id`), so a look is
  no change on a board; `list_pictures` takes `q` (the assets' search), `offset` and
  `kept: false`, and says `more` instead of asking for a higher limit; `list_boards` says which
  game is open; `list_recipes` leaves out a recipe made on a prompt, which `run_recipe` refuses;
  `run_recipe`'s `render` is `render_id`, as `add_picture` and `list_pictures` name it (renamed
  with no alias: an agent sending `render` is refused, `agent.bad_args`).
- 2026-12-20. The render line reached agents (the user: an agent asked to make a render again with
  another prompt, and to edit a still with an instruction, had no tool for either): `queue_render`
  puts an again or an edit on the line as the assets place does and answers at once, never
  waiting; `list_renders` follows it; `list_runs` reads the recipe runs `run_recipe` starts. The
  new group `renders` holds the first two (and `list_pictures`); `list_runs` is in `recipes`.
- 2026-12-22. The sprite tools reached agents (the user: the agent tools could not make sprites,
  while the app and the repo's tools do it all). The new group `sprites` holds a step of the build
  pages each: `make_frame_set`, `list_frame_sets`, `pick_frames`, `remove_background`,
  `clean_frames`, `size_frames`, `make_sheet`, then `assign_animation` and `unassign_animation`
  (in `catalog` too), with `list_pictures` and `list_characters`, whose ids they take. An agent
  takes a kept clip to a clean, steady sheet in the catalog with no HTTP of its own; the sheet
  recipes run the same steps (`clean` and `size` joined them). They came through the relay
  unchanged; only its group test and `--tools` help name the group.
- 2026-12-25. What a game's own scripts still did beside the app (the user: the same behaviour, in
  the studio): `sequence_frames` and `place_frames`, each a command-line tool of its own first
  (frame-sequencer, frame-placer) and in `files` too; the settings `remove_background`,
  `clean_frames` and `size_frames` lacked; `queue_render`'s `slots`, `canvas` and `seconds`; and the
  recipes *pixel clip to sheet* and *picture to game piece*, which run the whole chain. That game's
  71 sheets and pictures come out of them pixel for pixel.
- 2026-12-25. `warp_frames` and `files_warp_frames` (the user: a tool for perspective, as a picture
  editor has one, for a game seen from a high corner). A command-line tool first (frame-warper). What
  a person says is where a thing goes (a floor, a wall, how many tiles), not a matrix; four corners
  serve the rest. No page of the app pulls corners by hand yet: that needs a canvas first.
- 2026-12-26. `files_cut_list`, `files_contact_sheet` at one scale, `sample_from` in both background
  tools, `halo_width`, `halo_tolerance`, `height` and `fit` in the recipe *picture to game piece*
  (the user, through an agent at work on a game: fifty to eighty pictures went through a shell script,
  one process per step; canvas WmxaWTcH, both As).
- 2026-12-27. `files_tiled_set` (the user, through an agent at work on a game whose levels are laid out
  in Tiled): the first part of the Tiled round trip, tilesets and types out.
- 2026-12-27. `list_games` and `choose_game`, the relay's own (the user, on the review's list: "fix
  all"). With several games open an agent was refused until the person closed windows or started the
  server again with `--game`; with one open, its calls went to whatever game the window switched to,
  without a word. A session now keeps its game as a command of smidjactl does.
- **Left out:**
  - generating pictures from a generate tab's prompts (an agent has its own ways; it makes one
    again or edits one with `queue_render`);
  - make…;
  - removing a board, which the page asks about first.
- **Open:** the outside-change toast could name the writer ("Claude added 3 things") from the
  batch's `client`, but that is a visible change and needs a canvas first. The binary is not in
  the installer yet.
