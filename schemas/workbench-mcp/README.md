# workbench-mcp-schema

workbench-mcp's contract, as schemas. It has two parts:

- the tools offered to a model: each tool's input and answer, and the words it is introduced with;
- the slice of asset-workbench's API (`schemas/workbench-api`) that the MCP server calls.

The tools' fields that the API already describes (a note's text, an id's pattern) are `$ref`s into
workbench-api, never copies. So a limit changed there reaches the tools and the Go types on the
next generation.

```
schema/mcp.yaml               OpenAPI 3.1, components only: what Redocly lints and bundles
schema/tools/*.yaml           the tools' inputs and outputs
schema/tools.yaml             which tools there are, in order
schema/descriptions/<tool>.md what a model reads about each tool
redocly.yaml                  the two bundles: `tools`, and `slice` (filter-in by operationId)
generate.py, generate.sh      bundles -> apps/workbench-mcp/internal/contract/
```

## Generate

```sh
cd schemas/workbench-mcp
uv sync
sh generate.sh
```

It writes `apps/workbench-mcp/internal/contract/tools.json` and `types_gen.go`. Both are generated
and untracked, like asset-workbench's `types/api.d.ts`.

- **Needs:** node (`npx`, for Redocly at a pinned version), uv and Go. The Go types come from
  [go-jsonschema](https://github.com/atombender/go-jsonschema), also pinned.
- **Simple pieces are inlined.** A `$ref` to a component that is not an object (a pattern, a
  length) is inlined in both outputs, so the bundler's names for those pieces never reach Go or a
  model.
- **`allOf` is flattened.** An `allOf` of objects becomes the one object it describes, because
  go-jsonschema would make it an `interface{}`.

## Adding a tool

1. Write its input and output in `schema/tools/<area>.yaml`, referencing workbench-api for any
   field the API has.
2. Name them in `schema/mcp.yaml`'s components.
3. List the tool in `schema/tools.yaml` and write `schema/descriptions/<name>.md`.
4. Run `generate.sh`, then register the tool in `apps/workbench-mcp/internal/tools/`.
5. If the server calls a route the slice lacks, add its operationId to `redocly.yaml`.
