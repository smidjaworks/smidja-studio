#!/bin/sh

# Bundle the tools and the slice of workbench-api with Redocly, then write what workbench-mcp
# builds from (apps/workbench-mcp/internal/contract/): tools.json, and types_gen.go through
# go-jsonschema. All generated, none tracked. Needs node (npx), uv and go.

set -e

cd "$(dirname "$0")"

REDOCLY_VERSION="2.54.3"
GO_JSONSCHEMA_VERSION="v0.24.1"
OUT="../../apps/workbench-mcp/internal/contract"

redocly() {
  NO_UPDATE_NOTIFIER=1 npx --yes "@redocly/cli@$REDOCLY_VERSION" "$@"
}

mkdir -p build "$OUT"

echo "==> Linting and bundling the tools and the slice..."
redocly lint tools
redocly bundle tools --output build/tools.yaml --ext yaml
redocly bundle slice --output build/slice.yaml --ext yaml

echo "==> Writing tools.json and the types' schema..."
uv run --quiet python generate.py "$OUT"

echo "==> Generating the Go types..."
go run "github.com/atombender/go-jsonschema@$GO_JSONSCHEMA_VERSION" \
  --only-models --package contract --output "$OUT/types_gen.go" build/contract.schema.json

echo "generated: $OUT/tools.json, $OUT/types_gen.go"
