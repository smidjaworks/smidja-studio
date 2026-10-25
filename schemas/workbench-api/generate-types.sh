#!/bin/sh

# Bundle schema/ and turn it into the TypeScript types asset-workbench's page is
# checked against (apps/asset-workbench/types/api.d.ts), with openapi-typescript.
# Both generated, neither tracked. Needs node (npx).

set -e

cd "$(dirname "$0")"

REDOCLY_VERSION="2.54.3"
OPENAPI_TYPESCRIPT_VERSION="7.4.4"
BUNDLED="$(mktemp -d)/openapi.yaml"
OUTPUT_FILE="../../apps/asset-workbench/types/api.d.ts"

echo "==> Bundling the schema..."
npx --yes "@redocly/cli@$REDOCLY_VERSION" bundle schema/service.yaml --output "$BUNDLED" --ext yaml

echo "==> Generating the types..."
npx --yes "openapi-typescript@$OPENAPI_TYPESCRIPT_VERSION" "$BUNDLED" --output "$OUTPUT_FILE"
rm -f "$BUNDLED"
echo "generated: apps/asset-workbench/types/api.d.ts ($(wc -c < "$OUTPUT_FILE") bytes)"
