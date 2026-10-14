#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

clip="../../samples/fox-girl.mp4"

step "1  how many frames is that?"
uv run extract-frames "$clip" --dry-run

step "2  every frame (124 PNGs, about 30MB)"
uv run extract-frames "$clip" -o examples/out/frames --force

step "3  just the 0.7s-1.3s stretch"
uv run extract-frames "$clip" --start 0.7 --end 1.3 -o examples/out/stretch --force

step "4  the first eight frames"
uv run extract-frames "$clip" --max-frames 8 -o examples/out/first --force
