#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  which frames are off?"
uv run size-frames examples/input

step "2  a tighter band"
uv run size-frames examples/input --flag 4

step "3  the off frames brought to the set's height"
uv run size-frames examples/input --normalise --flag 4 -o examples/out/even --force

step "4  the first frame's height as the target"
uv run size-frames examples/input --normalise --reference 1 --flag 4 -o examples/out/first --force

step "5  the whole set at one size, standing on the bottom edge"
uv run size-frames examples/input --to 64x64 --anchor feet --resample smooth -o examples/out/small --force

step "6  the art's own size"
uv run size-frames examples/input --to art -o examples/out/art --force

step "7  cut to the character"
uv run size-frames examples/input --crop character --room 0 -o examples/out/crop --force

step "8  a box of your own, centred in the frame"
uv run size-frames examples/input --crop 8,0,112,128 --after centre -o examples/out/framed --force
