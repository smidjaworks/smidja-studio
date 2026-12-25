# workbench-mcp

An MCP server for Smidja Studio's boards. An agent such as Claude Code uses it to read a game's
boards and work on them while the person watches.

It relays a running asset-workbench's agent tools: it lists what `GET /agent/tools` answers and
forwards each call to `POST /agent/tools/{name}`. The workbench runs the tool as one batch of
operations, so what the agent does lands on the open board as a change from elsewhere: ringed,
with *undo*, one undo per call. It is written in Go on the official
[MCP Go SDK](https://github.com/modelcontextprotocol/go-sdk) and builds to one 64-bit binary of
about 13 MB.

The spec is `docs/spec/mcp.md`.

## Tools

| tool              | does                                                            |
|-------------------|-----------------------------------------------------------------|
| `list_boards`     | which game is open, its boards, and which one is shown          |
| `read_board`      | a board as text, every thing and relation with its id           |
| `new_board`       | a new board, made the active one                                |
| `add_note`        | a note or a page: below everything, beside `near`, or into `group` |
| `add_swatch`      | colours with optional names                                     |
| `list_pictures`   | the game's renders and kept pictures, each with its ids; searched and paged |
| `list_characters` | the catalog's characters, each with its portrait, references and sheets by library id, its tags, ties and items |
| `add_picture`     | a picture from a file, a library entry or a render              |
| `add_sound`       | a sound: a track kept in the library, by its id                 |
| `add_character`   | a catalog character's card, by the character's id               |
| `relate_characters` | a tie between two catalog characters (family, rival, ...), kept in the catalog |
| `give_item`       | an item for a catalog character to hold or wear, kept in the catalog |
| `create_character` | a new character in the catalog (a name it has is refused)      |
| `add_variation`   | a variation of a catalog character, kept in the catalog         |
| `list_tags`       | the game's tags, the most used first                            |
| `find_tagged`     | the things carrying some tags (every one, or any)               |
| `tag`             | tags set, put on and taken off catalog items, prompts and library entries |
| `tidy_tags`       | a tag renamed, tags merged, or a tag removed from everything    |
| `add_drawing`     | a drawing of strokes, in any coordinates                        |
| `add_group`       | a named group round things where they are, or an empty one      |
| `edit_note`       | a note's or page's whole text                                   |
| `relate`          | a relation between two things, labelled                         |
| `move_into_group` | things into a group, or out of their groups                     |
| `remove`          | things or relations                                             |
| `view_picture`    | a picture on a board, kept or rendered, as an image the agent sees |
| `read_palette`    | a picture's colours (on a board, kept or rendered), the most important first |
| `list_renders`    | the render line: each job's state, progress, error and what it made |
| `queue_render`    | a render put in line at once: an asset again (new seed or words), or a picture edited by an instruction (with more pictures to go by), or made a clip |
| `list_recipes`    | the recipes a run can start, each with its id, what it runs on and its steps |
| `run_recipe`      | a run of a recipe on a board, one group of it or a render, followed in recipes |
| `list_runs`       | the recipe runs: state, why one waits or failed, each step done and what it made |
| `list_frame_sets` | the frame sets: frames, versions, and the sheets packed from each with their library ids |
| `make_frame_set`  | a frame set from a clip (a span of it), pictures or a folder               |
| `pick_frames`     | the frames that make the animation kept: the pick page's suggestions, the poses of one loop, or given ones |
| `sequence_frames` | the frames named, in the order they play, one more than once           |
| `remove_background` | the frames cut out of their background                                   |
| `clean_frames`    | the stray pixels a cut leaves taken out                                    |
| `place_frames`    | every frame cut to one box, each at its own place, for a jump              |
| `size_frames`     | every frame at one height with the feet on one line, so the sheet plays steady |
| `warp_frames`     | a flat drawing laid on the floor or a wall of an isometric room, or its four corners pulled |
| `make_sheet`      | the frames packed into a sheet with their animation, kept in the library   |
| `assign_animation` | a sheet's animation into a catalog character's animation slot             |
| `unassign_animation` | a character's animation slots of one type taken out of the catalog     |

The agent never names coordinates: the workbench works out placement and group membership, the
way the page reckons them. The tools are described in workbench-api (`schema/agent-tools/`) and
run in asset-workbench (`features/core/board_tools/`); this relay knows no board.

## Use

```sh
task mcp:install                # builds it into Go's bin folder, on PATH, as workbench-mcp
claude mcp add smidja -- workbench-mcp
```

Claude Code started in this repo needs no `claude mcp add`: the root `.mcp.json` names
`workbench-mcp`, and Claude Code asks once whether to use it. `task mcp:install` again after a
change; nothing has to be added again. `task mcp:build` builds it into this folder instead.
`go install` is not used, since the host's Go may be 32-bit and will not install a 64-bit binary
into `GOBIN`.

It finds the running desktop app through `desktop.lock` in the workbench home, and looks again on
every call. `task run` keeps that lock too while its window is open. A workbench started from the
command line (`task run:dev`) writes no lock, so pass its address:
`workbench-mcp --url http://127.0.0.1:31288` (or set `WORKBENCH_URL`).

The tools act on one game, called under its prefix, `/games/<id>/` (ADR 0009). `--game <id>` (or
`WORKBENCH_GAME`) names it; without it the relay takes the one game the desktop app shows in a
window (the home's `windows.json`, which the app writes), and refuses, naming each, when it shows
several, or none. With `--url` and no `--game` it refuses too: the workbench keeps no open game
for every window, and refuses a game route asked for without its prefix (`internal/find`,
`game.go`).

Every tool is offered unless `--tools` (or `WORKBENCH_MCP_TOOLS`) names groups of them, apart by
commas: `board` (the boards and what goes on them, 19 tools), `catalog` (characters written),
`tags`, `recipes`, `renders` (the render line: a render queued, the line read), `sprites` (a clip,
pictures or a folder made into a clean, steady sheet in the catalog), `library` (pictures
found, kept, edited and brought in; prompts and palettes saved) and `files` (the repo's
command-line tools on files and folders, run by the app at `/files/{name}` with no game open). A tool is in every group that needs it, so each group stands on its own:
`workbench-mcp --tools board` is a board-only agent. A group the list does not have stops the
server, naming the ones it has.

## The tool list built in

When the workbench is not running at start, the relay offers the list built into it,
`internal/relay/tools.json`: a copy of asset-workbench's `agent_tools.json`, made by `test.sh` and
`task mcp:tools` (not tracked), less the tools marked `chatOnly` (`web_search`, `web_read` and
`add_web_picture`, which only the board's chat is offered). The relay asks the workbench for its list every 5 seconds: a tool added
there is offered, one it no longer lists is taken away, so a new tool arrives without a rebuild.

## Tests

```sh
sh test.sh                      # copy the tool list in, then go test ./...
python ../../scripts/docker_tests.py apps/workbench-mcp      # in Docker, against a real workbench too
```

- **On this machine** the unit tests run: the client, and the relay over the SDK's in-memory
  pipes. The tools' own tests are asset-workbench's (`tests/core/test_board_tools.py`).
- **In the Docker runner** (`WORKBENCH_MCP_E2E=1`) the binary is built, asset-workbench is started
  on a new game, and the binary is driven over stdio.

Build with `GOARCH=amd64`: the Go installed here is the 32-bit build, and `test.sh` and the tasks
set it.
