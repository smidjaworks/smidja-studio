# ADR 0013: A terminal program beside the MCP server

- **Status:** accepted (2026-12-26)
- **Deciders:** ppincak
- **Touches:** `apps/workbench-mcp`, `schemas/workbench-api/schema/agent-tools`, `scripts/release.py`
- **Related:** [ADR 0001](0001-agent-loop-on-pydantic-ai.md) (the tools), [ADR 0009](0009-a-window-per-game.md)
  (the game a call goes to), [ctl](../spec/ctl.md), [mcp](../spec/mcp.md)

## Context

The app's functions reach outside it in two ways: its HTTP API, which is the page's, and the agent
tools, which workbench-mcp relays to an AI agent. A script had neither: a batch of renders meant
calling routes by hand, with ids and bodies that change with the page. The wish was a command-line
program, `smidjactl`, that does what the API does, and the question was whether the MCP server
should then be built on it.

## Decision

1. **smidjactl's commands are the agent tools**, not the API's routes. The tools are some 77, each
   described in words and checked against a schema, and kept stable for callers outside the app. The
   460 or so routes are the page's own: they change with it, and many mean nothing without it.
2. **The commands are made from the list the running app answers** (`GET /agent/tools`), as the MCP
   server's are. A tool added to the app is a command with no change here. What a terminal needs and
   the list did not say is added to the list: which arguments are files (`paths`), which tools
   answer a picture (`picture`).
3. **It stands beside the MCP server, not under it.** Both are thin callers of the same two routes
   and share the code that finds the app and calls it (`apps/workbench-mcp/internal`). An MCP server
   that started a program for each call would lose the pictures, the errors' shape and the list that
   follows the app, and gain nothing.
4. **For the rest of the API there is one command that reads**, `smidjactl api ROUTE`. It sends no
   other method, so what removes things, settings and keys stay the app's.
5. **What takes something away asks for `--yes`.** An agent's client asks its person before such a
   call; a terminal has nobody in between.

## What it costs

- A tool's names are now typed by people and written in their scripts, so renaming a tool or an
  argument breaks a script, where an agent only read the new list.
- No tool may take an argument named as one of smidjactl's own flags (`json`, `wait`, `out`, `yes`,
  `quiet`, `help`); a test holds it.
- What has no tool has no command. A gap is closed by adding the tool, for agents and terminals
  alike.
- Every start asks the app for its list, about 120 KB on this computer.
