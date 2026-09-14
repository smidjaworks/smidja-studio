#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

frame="examples/input/frame_000018_t0.750s.png"

step "1  sample the colour off the border"
uv run remove-background "$frame" -o examples/out/sampled.png --force

step "2  name it, and soften the edge"
uv run remove-background "$frame" white --soft 40 --despill -o examples/out/soft.png --force

step "3  every matching pixel, reachable or not"
uv run remove-background "$frame" --everywhere -o examples/out/everywhere.png --force

step "4  what would the whole folder do?"
uv run remove-background examples/input --soft 40 --despill --dry-run

step "5  the whole folder"
uv run remove-background examples/input --soft 40 --despill -o examples/out/cutouts --force
