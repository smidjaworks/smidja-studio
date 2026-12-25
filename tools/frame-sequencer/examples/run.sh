#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  every second frame"
uv run sequence-frames examples/input --frames 0-15/2 -o examples/out/second --force

step "2  a frame shown twice"
uv run sequence-frames examples/input --frames 3,6,9,6 -o examples/out/back --force

step "3  forwards, a held frame, then backwards"
uv run sequence-frames examples/input --frames 0-8/4,8,8-0/4 -o examples/out/there-and-back --force
