#!/bin/sh

# workbench-mcp's tests: the workbench's tool list copied in first (internal/relay/tools.json, which
# the binary embeds; not tracked), then `go test` with the arguments given (default ./...). The
# Docker runner (scripts/docker_tests.py) calls this for a project with a go.mod; there
# WORKBENCH_MCP_E2E=1 runs the tests against a real workbench too.

set -e

cd "$(dirname "$0")"

cp ../asset-workbench/src/asset_workbench/agent_tools.json internal/relay/tools.json
# In the runner each uv project keeps its venv under /venvs/<project>: asset-workbench's starts it.
if [ -n "$UV_PROJECT_ENVIRONMENT" ]; then
  venvs=$(dirname "$(dirname "$UV_PROJECT_ENVIRONMENT")")
  export WORKBENCH_APP_VENV="$venvs/apps/asset-workbench"
  unset UV_PROJECT_ENVIRONMENT
fi
if [ "$#" -eq 0 ]; then
  set -- ./...
fi
if [ "$WORKBENCH_MCP_E2E" != "1" ]; then
  echo "workbench-mcp: the tests against a running workbench are skipped (WORKBENCH_MCP_E2E is not 1; the Docker runner sets it)"
fi
GOARCH=amd64 go test "$@"
