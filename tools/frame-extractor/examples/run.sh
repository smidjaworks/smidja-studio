#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh clip.mp4
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

clip="${1:?usage: bash examples/run.sh <clip>, its path from the project folder}"

step "1  how many frames is that?"
uv run extract-frames "$clip" --dry-run

step "2  every frame"
uv run extract-frames "$clip" -o examples/out/frames --force

step "3  just the 0.7s-1.3s stretch"
uv run extract-frames "$clip" --start 0.7 --end 1.3 -o examples/out/stretch --force

step "4  the first eight frames"
uv run extract-frames "$clip" --max-frames 8 -o examples/out/first --force
