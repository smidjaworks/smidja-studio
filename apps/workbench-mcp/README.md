# workbench-mcp

An MCP server for Smidja Studio's boards. An agent such as Claude Code uses it to read a game's
boards and work on them while the person watches.

It is a thin client of a running asset-workbench. A tool call becomes one batch of operations on
`PATCH /board/boards/{id}.json`, so what the agent does lands on the open board as a change from
elsewhere: ringed, with *undo*, one undo per call. It is written in Go on the official
[MCP Go SDK](https://github.com/modelcontextprotocol/go-sdk) and builds to one 64-bit binary of
about 13 MB.

The spec is `docs/spec/mcp.md`.

## Tools

| tool              | does                                                            |
|-------------------|-----------------------------------------------------------------|
| `list_boards`     | the open game's boards, and which one is shown                  |
| `read_board`      | a board as text, every thing and relation with its id           |
| `new_board`       | a new board, made the active one                                |
| `add_note`        | a note or a page: below everything, beside `near`, or into `group` |
| `add_swatch`      | colours with optional names                                     |
| `add_picture`     | a picture from a file, a library entry or a render              |
| `add_drawing`     | a drawing of strokes, in any coordinates                        |
| `add_group`       | a named group round things where they are, or an empty one      |
| `edit_note`       | a note's or page's whole text                                   |
| `relate`          | a relation between two things, labelled                         |
| `move_into_group` | things into a group, or out of their groups                     |
| `remove`          | things or relations                                             |
| `view_picture`    | a picture on the board, as an image the agent sees              |

The agent never names coordinates: placement and group membership are worked out here, the way
the page reckons them.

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
every call. A workbench started from the command line writes no lock, so pass its address:
`workbench-mcp --url http://127.0.0.1:31288` (or set `WORKBENCH_URL`).

## Building from the contract

Each tool's words and schemas, and the Go types in `internal/contract/`, are generated from
`schemas/workbench-mcp`, which references workbench-api's components. The generated files are not
tracked, so run its `generate.sh` (or `task mcp:contract`) before building. It needs node, uv and
Go.

## Tests

```sh
sh test.sh                      # generate, then go test ./...
python ../../scripts/docker_tests.py apps/workbench-mcp      # in Docker, against a real workbench too
```

- **On this machine** the unit tests run: placement, each tool's batch against a fake workbench,
  the client, and the tools as the SDK offers them.
- **In the Docker runner** (`WORKBENCH_MCP_E2E=1`) the binary is built, asset-workbench is started
  on a new game, and the binary is driven over stdio.

Build with `GOARCH=amd64`: the Go installed here is the 32-bit build, and `test.sh` and the tasks
set it.
