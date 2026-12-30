# workbench-mcp and smidjactl

Two small programs that hand the running app's agent tools to something outside it: workbench-mcp
to an AI agent, over MCP, and [smidjactl](#smidjactl) to a person or a script in a terminal.

## workbench-mcp

An MCP server for Smidja Studio's boards. An agent such as Claude Code uses it to read a game's
boards and work on them while the person watches.

It relays a running asset-workbench's agent tools: it lists what `GET /agent/tools` answers and
forwards each call to `POST /agent/tools/{name}`. The workbench runs the tool as one batch of
operations, so what the agent does lands on the open board as a change from elsewhere: ringed,
with *undo*, one undo per call. It is written in Go on the official
[MCP Go SDK](https://github.com/modelcontextprotocol/go-sdk) and builds to one 64-bit binary of
about 13 MB.

The spec is `docs/spec/mcp.md`.

### Tools

The list is the workbench's, so it is not repeated here. In plain words, by group:
[Its tools](../../docs/guide/src/app-agent-tools.md). As the agent is told them, one file each:
[`schema/agent-tools/`](../../schemas/workbench-api/schema/agent-tools/).

The agent never names coordinates: the workbench works out placement and group membership, the
way the page reckons them. The tools are described in workbench-api (`schema/agent-tools/`) and
run in asset-workbench (`features/core/board_tools/`); this relay knows no board.

### Use

```sh
task mcp:install                # builds it into Go's bin folder, on PATH, as workbench-mcp
claude mcp add smidja -- workbench-mcp
```

Claude Code started in this repo needs no `claude mcp add`: the root `.mcp.json` names
`workbench-mcp`, and Claude Code asks once whether to use it. `task mcp:install` again after a
change; nothing has to be added again. `task mcp:build` builds it into this folder instead.
`go install` is not used, since the host's Go may be 32-bit and will not install a 64-bit binary
into `GOBIN`.

The same `.mcp.json` names `smidja-level-mcp`, the way to the level editor Smidja Level, a repo of
its own. `wails3 task mcp:install` there puts it on PATH; it answers while that app is open and lets
Claude draw. Without it only that one server fails to start.

It finds the running desktop app through `desktop.lock` in the workbench home, and looks again on
every call. `task run` keeps that lock too while its window is open. A workbench started from the
command line (`task run:dev`) writes no lock, so pass its address and the
game: `workbench-mcp --url http://127.0.0.1:31288 --game <id>` (or set `WORKBENCH_URL` and
`WORKBENCH_GAME`).

The tools act on one game, called under its prefix, `/games/<id>/` (ADR 0009). `--game <id>` (or
`WORKBENCH_GAME`) names it for good; without it the relay takes the one game the desktop app shows in
a window at the first call (the home's `windows.json`, which the app writes) and stays with it,
whatever window opens later. When the app shows several, or none, or with `--url` and no `--game`,
it refuses until the agent chooses one: the workbench keeps no open game for every window, and
refuses a game route asked for without its prefix (`internal/find`, `session.go`). Two tools are the
relay's own for that, offered whatever `--tools` picks: `list_games` and `choose_game`
(`internal/relay/games.go`; their words in workbench-api's `schema/agent-tools/relay.yaml`).

Every tool is offered unless `--tools` (or `WORKBENCH_MCP_TOOLS`) names groups of them, apart by
commas: `board` (the boards and what goes on them), `catalog` (characters written, the game
exported), `tags`, `recipes`, `renders` (the render line: generate, queue, follow, stop, retry, keep), `sprites` (a clip,
pictures or a folder made into a clean, steady sheet in the catalog), `library` (pictures
found, kept, edited and brought in; prompts and palettes saved) and `files` (the repo's
command-line tools on files and folders, run by the app at `/files/{name}` with no game open). A tool is in every group that needs it, so each group stands on its own:
`workbench-mcp --tools board` is a board-only agent. A group the list does not have stops the
server, naming the ones it has.

## smidjactl

Every tool as a command, its arguments as flags:

```sh
task ctl:install                # builds it into Go's bin folder, on PATH, as smidjactl
smidjactl tools                 # the commands, by group
smidjactl games                 # the games, and which one a command goes to
smidjactl generate --help       # what one takes
smidjactl generate --prompt "a red fox, side view" --count 4 --wait
smidjactl view-picture --render-id RENDER --out fox.png
```

It answers in words, or in JSON with `--json`; the answer goes to stdout, everything else to
stderr, and it ends with 0 (done), 1 (refused or failed), 2 (asked for wrongly) or 130 (stopped
with ctrl+c). `--wait` follows a job to its end. A command that takes something away needs `--yes`.
`smidjactl api ROUTE` reads any route of the app.

It finds the app and the game as workbench-mcp does; `--url` and `--game` (or `WORKBENCH_URL` and
`WORKBENCH_GAME`) go before the command. The spec is `docs/spec/ctl.md`, why it is beside the MCP
server and not under it [ADR 0013](../../docs/adr/0013-a-terminal-program-beside-the-mcp-server.md).

## The tool list built in

When the workbench is not running at start, the relay offers the list built into it,
`internal/agenttools/tools.json`: a copy of asset-workbench's `agent_tools.json`, made by `test.sh` and
`task mcp:tools` (not tracked), with the words of the relay's own two tools and less the tools marked `chatOnly` (`web_search`, `web_read` and
`add_web_picture`, which only the board's chat is offered). The relay asks the workbench for its list every 5 seconds: a tool added
there is offered, one it no longer lists is taken away, so a new tool arrives without a rebuild.
smidjactl asks for the list with every command, and answers `tools` and `--help` from the one built
in while the app is closed.

## Tests

```sh
sh test.sh                      # copy the tool list in, then go test ./...
python ../../scripts/docker_tests.py apps/workbench-mcp      # in Docker, against a real workbench too
```

- **On this machine** the unit tests run: the client, the relay over the SDK's in-memory pipes, and
  smidjactl against a stand-in for the workbench. The tools' own tests are asset-workbench's (`tests/core/test_board_tools.py`).
- **In the Docker runner** (`WORKBENCH_MCP_E2E=1`) each binary is built, asset-workbench is started
  on a new game, and the binary is driven: workbench-mcp over stdio, smidjactl as a script runs it,
  rendering on a stand-in for ComfyUI.

Build with `GOARCH=amd64`: the Go installed here is the 32-bit build, and `test.sh` and the tasks
set it.
