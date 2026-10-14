#!/bin/sh

# Render the bundled schema as one Redoc page, docs/api.html.

set -e

REDOCLY_VERSION="2.54.3"
INPUT_FILE="src/asset_workbench_api/openapi.yaml"
OUTPUT_FILE="docs/api.html"

redocly() {
  if command -v npx >/dev/null 2>&1; then
    npx --yes "@redocly/cli@$REDOCLY_VERSION" "$@"
  else
    docker run --rm -v "$(pwd):/spec" -w /spec "redocly/cli:$REDOCLY_VERSION" "$@"
  fi
}

redocly build-docs "$INPUT_FILE" --output "$OUTPUT_FILE"
echo "docs: $OUTPUT_FILE"
