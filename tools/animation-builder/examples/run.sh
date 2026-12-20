#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# Example 2 is the one committed as examples/result/fox.gif.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  what would it build?"
uv run build-animation examples/input --dry-run

step "2  the default: 12 fps, looping forever"
uv run build-animation examples/input -o examples/out/fox.gif --force

step "3  slower, and holding the last frame"
uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/held.gif --force

step "4  the same timing, exactly, as webp"
uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/exact.webp --force

step "4b  and the other two formats, for the size comparison"
uv run build-animation examples/input --fps 8 --hold last=400 --lossy -o examples/out/lossy.webp --force
uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/apng.png --force

step "5  a rhythm spelled out frame by frame"
uv run build-animation examples/input --durations 80x3,400,80x3 -o examples/out/rhythm.gif --force

step "6  there and back again, at double size"
uv run build-animation examples/input --boomerang --scale 2 --fps 10 -o examples/out/pingpong.gif --force

step "7  a frame that plays twice"
uv run build-animation examples/input --fps 8 --repeat 3=2 -o examples/out/repeated.gif --force

step "7b  the same repeat, where apng keeps the copy"
uv run build-animation examples/input --fps 8 --repeat 3=2 -o examples/out/repeated.png --force

step "8  one of a packed sheet's named animations"
uv run build-animation examples/packed/fox.png --animation run --format webp -o examples/out/fox.run.webp --force
