#!/bin/sh

# Bundle schema/ into the one openapi.yaml the package ships, with Redocly.
# npx when node is here, else the same CLI in Docker.

set -e

REDOCLY_VERSION="2.54.3"
INPUT_FILE="schema/service.yaml"
OUTPUT_FILE="openapi-bundled.yaml"

redocly() {
  if command -v npx >/dev/null 2>&1; then
    npx --yes "@redocly/cli@$REDOCLY_VERSION" "$@"
  else
    docker run --rm -v "$(pwd):/spec" -w /spec "redocly/cli:$REDOCLY_VERSION" "$@"
  fi
}

echo "==> Linting the schema..."
redocly lint "$INPUT_FILE"

echo "==> Bundling the schema..."
redocly bundle "$INPUT_FILE" --output "$OUTPUT_FILE" --ext yaml

echo "==> Copying it into the package..."
mv "$OUTPUT_FILE" src/asset_workbench_api/openapi.yaml
echo "bundled: src/asset_workbench_api/openapi.yaml ($(wc -c < src/asset_workbench_api/openapi.yaml) bytes)"
