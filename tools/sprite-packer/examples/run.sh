#!/usr/bin/env bash
# Runs every command in examples/README.md, writing to examples/out/.
# Example 2 is the one committed as examples/result/fox.png.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  what would the sheet look like?"
uv run pack-sprites examples/input --dry-run

step "2  the default grid"
uv run pack-sprites examples/input -o examples/out/fox.png --force

step "3  packed and trimmed, where the space is won"
uv run pack-sprites examples/input --layout packed --trim -o examples/out/packed.png --force

step "4  one padded strip, rounded to a power of two"
uv run pack-sprites examples/input -c 7 --padding 2 --pot -o examples/out/strip.png --force

step "5  the grid, with what Godot, Aseprite and Unity load"
uv run pack-sprites examples/input -o examples/out/fox-walk.png --export godot --export aseprite --export unity --animation walk --fps 10 --force

step "6  one sheet, three named animations"
uv run pack-sprites examples/input -o examples/out/fox-anims.png --export godot --export aseprite --animations examples/fox-animations.json --force

step "7  the colour groups of the set"
uv run recolour-sprites examples/input --groups -q

step "8  the same, as a summary"
uv run recolour-sprites examples/input --groups > /dev/null

step "9  a recoloured copy: the reds turned blue, the gold made ice"
uv run recolour-sprites examples/input --look examples/fox-look.json -o examples/out/fox-blue --force

step "10 a marked set: anchors.json carried into the atlas"
mkdir -p examples/out/marked
cp examples/input/*.png examples/out/marked/
cp examples/fox-anchors.json examples/out/marked/anchors.json
uv run pack-sprites examples/out/marked -o examples/out/fox-marked.png --force

step "11 tilesets and types for Tiled, from one list"
uv run tiled-set examples/fox-tiled.json -o examples/out/tiled --force
