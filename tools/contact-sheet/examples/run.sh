#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# Example 3 is the one committed as examples/result/exported.png.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  how big would the sheet be?"
uv run contact-sheet examples/input --dry-run

step "2  a folder of frames, captioned by name"
uv run contact-sheet examples/input -o examples/out/frames.png --force

step "3  an export from asset-workbench, captioned by prompt and seed"
uv run contact-sheet examples/exported -c 2 -o examples/out/exported.png --force

step "4  seeds only, smaller and wider"
uv run contact-sheet examples/exported -c 4 --tile 96 --caption seed -o examples/out/seeds.png --force

step "5  who is taller: figures at one scale"
uv run contact-sheet examples/input --layout one-scale --against frame_000005_t0.208s --heights examples/heights.json --tile 160 -o examples/out/line-up.png --force
