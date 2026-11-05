#!/bin/sh

# workbench-mcp's tests: its contract generated first (schemas/workbench-mcp; the generated files
# are not tracked, so a fresh tree has none), then `go test` with the arguments given (default
# ./...). The Docker runner (scripts/docker_tests.py) calls this for a project with a go.mod;
# there WORKBENCH_MCP_E2E=1 runs the tests against a real workbench too.

set -e

cd "$(dirname "$0")"

# In the runner each uv project keeps its venv under /venvs/<project>; this one uses two, the
# schema's (to generate) and asset-workbench's (to start it), so each gets its own.
if [ -n "$UV_PROJECT_ENVIRONMENT" ]; then
  venvs=$(dirname "$(dirname "$UV_PROJECT_ENVIRONMENT")")
  UV_PROJECT_ENVIRONMENT="$venvs/schemas/workbench-mcp" sh ../../schemas/workbench-mcp/generate.sh > /dev/null
  export WORKBENCH_APP_VENV="$venvs/apps/asset-workbench"
  unset UV_PROJECT_ENVIRONMENT
else
  sh ../../schemas/workbench-mcp/generate.sh > /dev/null
fi
if [ "$#" -eq 0 ]; then
  set -- ./...
fi
GOARCH=amd64 go test "$@"
