#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

frame="examples/input/frame_000005_t0.208s.png"
art="examples/pixel-art/fox-strays.png"

step "1  specks and pinholes"
uv run clean-sprites "$frame" -o examples/out/plain.png --force

step "2  name the background"
uv run clean-sprites "$frame" --background white -o examples/out/background.png --force

step "3  a tighter match"
uv run clean-sprites "$frame" --background white --tolerance 24 -o examples/out/tight.png --force

step "4  what would the whole folder do?"
uv run clean-sprites examples/input --background white --dry-run

step "5  the whole folder"
uv run clean-sprites examples/input --background white -o examples/out/run --force

step "6  pixel art, pixel by pixel"
uv run clean-sprites "$art" --dry-run

step "7  pixel art on its grid"
uv run clean-sprites "$art" --grid auto -o examples/out/fox.png --force

step "8  odd colours too"
uv run clean-sprites "$art" --grid auto --odd --dry-run
