#!/usr/bin/env bash
# Runs the commands in examples/README.md, writing to examples/out/.
# The dry-run commands need nothing running. The commented live command needs a
# ComfyUI serving at --host with the workflow's models installed.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  what would it queue? (no ComfyUI needed)"
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --dry-run

step "2  four images each, at a set size (still a dry run)"
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --size 768x768 --images-per-prompt 4 --dry-run

step "3  override the render knobs (still a dry run)"
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --steps 30 --cfg 6.5 --sampler euler --negative "blurry, extra limbs" --dry-run

# step "4  the real thing (needs a running ComfyUI)"
# uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json -o examples/out --force
