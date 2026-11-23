#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  how many would survive?"
uv run pick-frames examples/input --unique --dry-run

step "2  one frame per run, the crispest of each"
uv run pick-frames examples/input --unique --pick sharpest -o examples/out/picked --force

step "3  group harder"
uv run pick-frames examples/input -t 10 --pick sharpest -o examples/out/loose --force

step "4  no grouping, just every fifth frame"
uv run pick-frames examples/input --every 5 -o examples/out/every --force

step "5  skip the blurred frames of a move"
uv run pick-frames examples/input --unique --blur-margin 0.01 -o examples/out/sharp --force
