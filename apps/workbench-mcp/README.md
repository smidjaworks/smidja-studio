# workbench-mcp

An MCP server for Smidja Studio's boards (plan: `.claude/plans/workbench-mcp.md`).

It is a thin client of a running asset-workbench. A tool call becomes operations on
`PATCH /board/boards/{id}.json`, so what an agent does lands on the open board as a change from
elsewhere. That change is ringed, and the person can undo it.

Written in Go, on the official [MCP Go SDK](https://github.com/modelcontextprotocol/go-sdk). Each
tool's words and schemas, and the Go types, are generated from `schemas/workbench-mcp`, which
references workbench-api's components.

**Status:** spike. `add_note` is registered from the contract, and the SDK checks its arguments
against the generated schema. It is not wired to the workbench yet.

```sh
sh ../../schemas/workbench-mcp/generate.sh   # internal/contract/tools.json, types_gen.go
GOARCH=amd64 go test ./...
```

Build with `GOARCH=amd64`, because the Go installed on this machine is the 32-bit build.
