#!/bin/sh

# desktop-shell's tests: the packages under internal/, which hold everything but the Wails window
# itself (main, shell.go, tray.go, which need Wails' native backend). Those are vetted, for both
# systems: Wails' pure Go backend stands in for GTK's, which needs its headers. The Docker runner (scripts/docker_tests.py)
# calls this for a project with a go.mod, on Linux; `task shell:test` runs it on Windows too.

set -e

cd "$(dirname "$0")"

if [ "$#" -eq 0 ]; then
  set -- ./internal/...
fi
GOARCH=amd64 CGO_ENABLED=0 go test "$@"
GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go vet ./...
GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go vet -tags purego ./...
