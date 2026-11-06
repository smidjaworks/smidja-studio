#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# Example 2 is the one committed as examples/result/fox-girl-15bit.json and .png.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  the frames' palette, written nowhere"
uv run extract-palette examples/input --dry-run

step "2  eight colours a SNES could show, dark to light, with a swatch"
uv run extract-palette examples/input -n 8 -d 15 --order luminance --swatch -o examples/out/fox-girl-15bit.json --force

step "3  one frame, k-means, round the colour wheel"
uv run extract-palette examples/input/frame_000005_t0.208s.png -m kmeans --order hue --swatch -o examples/out/frame-5.json --force

step "4  every colour left at 6 bits"
uv run extract-palette examples/input -d 6 -m exact -n 64 --dry-run

step "5  five colours, small bright ones folded away"
uv run extract-palette examples/input/frame_000005_t0.208s.png -n 5 -m kmeans --order importance --dry-run

step "6  the same five, accents kept"
uv run extract-palette examples/input/frame_000005_t0.208s.png -n 5 -m kmeans --order importance --accents keep --dry-run
