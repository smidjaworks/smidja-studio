#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

frame="examples/input/frame_000018_t0.750s.png"
art="examples/pixel-art"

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

step "6  pixel art through the smooth key"
uv run remove-background "$art/fox-on-white.png" -o examples/out/pixel-smooth.png --force

step "7  a hard key"
uv run remove-background "$art/fox-on-white.png" -m pixel -t 24 -o examples/out/pixel-hard.png --force

step "8  a hard key on the art's own grid"
uv run remove-background "$art/fox-on-white.png" -m pixel -t 24 --grid auto -o examples/out/pixel-grid.png --force

step "9  repaint the rim"
uv run remove-background "$art/fox-on-white.png" -m halo -t 24 -o examples/out/pixel-halo.png --force

step "10 a painted checkerboard"
uv run remove-background "$art/fox-on-checker.png" -m checker -t 24 --grid auto -o examples/out/pixel-checker.png --force

step "11 any background, by the outline"
uv run remove-background "$art/fox-on-gradient.png" -m outline --grid auto -o examples/out/pixel-outline.png --force
