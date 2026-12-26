#!/bin/sh

# The tests of workbench-mcp and smidjactl: the workbench's tool list copied in first
# (internal/agenttools/tools.json, which the binaries embed; not tracked), then `go test` with the
# arguments given (default ./...). The
# Docker runner (scripts/docker_tests.py) calls this for a project with a go.mod; there
# WORKBENCH_MCP_E2E=1 runs the tests against a real workbench too.

set -e

cd "$(dirname "$0")"

cp ../asset-workbench/src/asset_workbench/agent_tools.json internal/agenttools/tools.json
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
if [ "$WORKBENCH_MCP_E2E" = "1" ]; then
  # Go keeps a package's pass until its own files change, and cannot see that the workbench the
  # tests start is Python that did: -count=1 runs them each time. What is built stays kept.
  set -- -count=1 "$@"
fi
GOARCH=amd64 go test "$@"
