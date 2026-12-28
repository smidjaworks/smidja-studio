# smidjactl: the agent tools from a terminal

A command-line program (`apps/workbench-mcp`, `cmd/smidjactl`, Go) that works in the running app
for a person or a script. Every tool an agent is offered ([mcp](mcp.md),
[agent-tools](agent-tools.md)) is a command, and the workbench runs it: nothing here knows a tool by
name. Why the tools and not the routes, and why beside the MCP server:
[ADR 0013](../adr/0013-a-terminal-program-beside-the-mcp-server.md). For whoever uses it, the guide's
page: `docs/guide/src/app-terminal.md`.

Code:
- `cmd/smidjactl`: where it runs (stdin, stdout, stderr, ctrl+c) and its version, the app's.
- `internal/ctl`: the commands. `ctl.go` (one run, the exit code, `--yes`), `flags.go` (a flag to an
  argument), `schema.go` (what a tool takes), `show.go` (the answer, `--out`, `api`), `wait.go`
  (`--wait`), `list.go` (a list gone through in more calls than one), `help.go` (`tools`, `games`, `--help`).
- Shared with workbench-mcp: `internal/find` (the app and the game), `internal/api` (the calls),
  `internal/agenttools` (the list, and the copy built in).

## A command

`smidjactl [--url ADDRESS] [--game ID] COMMAND [flags]`

- **The command is the tool's name**, with `-` or `_` between its words: `list-renders`. One it does
  not know is refused naming those that hold the word.
- **The app and the game** are found as workbench-mcp finds them
  ([mcp](mcp.md#finding-the-workbench)). `--url` and `--game` go before the command, since some tools
  take a `url`; after it they are refused saying so. `WORKBENCH_URL` and `WORKBENCH_GAME` work too.
  An address may leave out `http://`, and may be that of a game's page, copied from the browser: it
  then names the game too, unless `--game` does. An empty value is refused (2): a script's variable that was never set must not mean *whichever game
  is open*. The app is found again for every call of a command, the game once
  (`find.Session`), so a long wait stays with the game it began in. `smidjactl games` lists the
  games with their ids, saying which are open in a window and which one a command goes to: what an
  agent reads with `list_games` ([mcp](mcp.md#the-tool-list)), and `--json` answers the same. There
  is no choosing one for later commands; each names its own.
- **The list is asked of the app** with every command. When the app does not answer, the list built
  in serves `tools`, `--help` and what is wrong with the flags; the call itself then says the app is
  not running (1).
- **Its own commands** are `tools` (`--group`, `--json`), `games` (`--json`), `help` and `api`. No tool may have one of
  these names.

## Flags

| the argument is | the flag                                                                                      |
|-----------------|-----------------------------------------------------------------------------------------------|
| text            | as it is written                                                                              |
| a number        | `--count 4`; not a number is refused here                                                     |
| true or false   | `--write`, or `--write=false`                                                                 |
| a list          | the flag once for each; numbers also together, `--indices 0,4,8`; `--set ""` is an empty list |
| an object       | JSON, `@file.json`, or `-` for stdin; a list of them takes one or a JSON list                 |
| a file, folder  | made whole from the terminal's folder, `~` too: the tool's `paths` in `tools.yaml` name it    |

- Both `--name value` and `--name=value`. A word left over is refused, which is what an unquoted
  prompt makes. One value stands without its flag: what a tool on files works on (an `input` among its
  `paths`), as the first word, `smidjactl files-cut-list inn.json`.
- Only what the flag's type and the needed arguments call for is checked here (2). Lengths, ranges
  and choices are the workbench's to refuse, in its own words (1).
- **smidjactl's own flags** come after the command: `--json`, `--wait`, `--out FILE`, `-y/--yes`,
  `-q/--quiet`, `-h/--help`. No tool may take an argument of these long names. One letter is
  smidjactl's after one dash only: `--q fox` and `--h 200` are the tool's `q` and `h`.

## The answer

- **stdout** has the answer alone: the tool's `text`, or its `result` as JSON with `--json` (and when
  it has no text). Everything else, notes and errors, is on **stderr**; `--quiet` leaves the notes out.
- **Exit codes**, the tools' own ([CONTRIBUTING.md](../../CONTRIBUTING.md)): 0 done; 1 refused by the
  workbench, failed, or the app not running; 2 asked for wrongly, nothing sent; 130 ctrl+c.
- **A refusal** is `error: message (code)`, with each problem of its `errors` the message does not
  say already.
- **What of a call was not done** is in its result's `refused` (a file `import-files` could not bring
  in, a picture `keep-pictures` could not keep, a file that stopped `export-game`): named after the
  answer, and the command ends with 1.
- **Ctrl+c during a call** says what becomes of the work. A `files-…` command is stopped by the
  workbench too, and what it had written stays
  ([agent-tools](agent-tools.md#who-is-offered-what)). Anything else that changes something may still
  be finished there.
- **A tool that answers what it did not get to** (`left` in its result, `only` among its arguments:
  `files_cut_list`) is called again for those until none is left (`list.go`). Its words are written as
  each call answers; with `--json` the answers are joined into one. Names in its `refused` make the
  command end with 1, after the answer. Broken off part way (the app closed, ctrl+c), it still answers
  what was done until then, with what is `left`, and says why it stopped.
- **`--out FILE`** saves the picture of a tool that answers one (`picture: true` in `tools.yaml`),
  whole or not at all: it is written beside the file and takes its name at the end.
  Without it a note says there was one. A file that is there already is refused before anything is
  sent, unless `--yes`.
- **`--yes`** is needed by a tool that is `destructiveHint`, with two exceptions that say it
  themselves: a tool with a `force` argument (the `files-…` writers write over nothing without it),
  and one with a `write` argument, which only plans until `--write` (`export-game`).

## Waiting for a job

`--wait` is for the tools that put a job on a line: those whose result has `paused` and a `job_id`
(the render line: `generate`, `queue-render`, `retry-render`, `design-voice`, `record-lines`,
`make-sounds`) or a
`run_id` (the recipes line: `run-recipe`).

- The line's plain route (`GET /renders`, `GET /recipe-runs`) is read every 2 seconds. It is not a
  tool call, so the log keeps nothing of the waiting. Each change is one line on stderr (*waiting, 2
  ahead*, *running, 1 of 4*).
- When the job has ended it is read once by its id, with `list_renders` or `list_runs`, and its own
  row is the answer: what it made, by the ids other commands take. A job that failed or was stopped is
  1, and so is one of whose pictures any failed: *r7: 1 of 4 failed: CUDA out of memory*, after the
  answer. A line keeps the last ones that ended; a job no longer on it is 1 too, saying so. One last seen
  waiting is said to have been taken off the line (the page's stop button does that to a waiting job,
  and the line keeps nothing of it), before it began or before it was finished.
- What would need the person ends the wait (1), and leaves the job: a run that is parked, and a
  paused line. The job running on a paused line finishes the picture it is on first, which is said once
  and waited for; seen twice with pictures left and none being made, it is held, and the wait ends. A
  job that lists no pictures is given 30 seconds. A recipe's run also ends the wait when what it
  renders waits on a paused render line (`GET /renders`, the jobs named after the run).
- A workbench that has not answered, or answered with a fault of its own (5xx), for 30 seconds ends it
  too.
- Ctrl+c stops the waiting, not the job, and says so. `stop-render` stops a job.

## Reading a route

`smidjactl api ROUTE` writes what a `GET` of the app answers, for what no tool reads. JSON is laid
out over lines; what is not text needs `--out`. A slash before the route may be left out (Git Bash
rewrites a leading one). The route is asked of the app first and, when refused with `game.unnamed`,
of the game. There is no way to send another method.

A render's original, a picture or a clip, is saved this way, byte for byte as it was rendered:
`smidjactl api generate/image/ID --out clip.mp4`. So there is no command of its own for it.

## In the log

Every command calls as the client `smidjactl`, so the commands of a while (30 minutes idle) are one
session on the log's sessions tab, *from a terminal, for 3 min* ([log](sections/log.md)), one for
each game. Commands run at once share it safely: the workbench numbers a client's batches itself.

## Tests

- **`internal/ctl/ctl_test.go`**: flags, answers, exit codes, the waiting and the help against a
  stand-in for the workbench that has the real list. One test goes through every tool: its command
  reads, explains itself, is listed once, and takes no argument that is a long flag of smidjactl's own.
- **`cmd/smidjactl/smidjactl_test.go`** (Linux, only in the Docker runner): the binary against a real
  asset-workbench with a stand-in for ComfyUI. A batch is rendered with `--wait`, looked at, kept and
  put on the board from a terminal's folder.
- Both run with workbench-mcp's (`test.sh`, `task mcp:test`).

## Decisions

- 2026-12-26. The user asked whether a program for all of the API's functions, with the MCP server
  on top of it, makes sense, and took the plan: the agent tools as commands, beside the MCP server
  ([ADR 0013](../adr/0013-a-terminal-program-beside-the-mcp-server.md)). The `files-…` commands stay
  in, though the repository's own command-line tools do the same: they need no Python where only the
  app is installed. Not in the installer yet. Left out: a command for each route, starting the app,
  shell completion.
