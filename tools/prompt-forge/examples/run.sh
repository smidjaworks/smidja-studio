#!/usr/bin/env bash
# Runs the commands in examples/README.md, writing to examples/out/.
# The dry-run commands need no model. The commented live command needs a local
# model serving an OpenAI-compatible endpoint (e.g. `ollama serve`).
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  what would it send? (no model needed)"
uv run forge-prompts "@examples/input/anchor.txt" --dry-run

step "2  a different target model and count (still a dry run)"
uv run forge-prompts "@examples/input/anchor.txt" -n 12 --target-model h3 --dry-run

step "3  steer the writer with rules (still a dry run)"
uv run forge-prompts "@examples/input/anchor.txt" --rules "no wings, under 40 words" --dry-run

step "4  add to a batch you already have (still a dry run)"
uv run forge-prompts "@examples/input/anchor.txt" --avoid-existing examples/input/deer-batch.json --dry-run

step "5  a forge of your own, from a folder (still a dry run)"
uv run forge-prompts "@examples/input/anchor.txt" --forge examples/input/forges --target-model flux --dry-run

step "6  is this file a forge?"
uv run forge-prompts --check examples/input/forges/flux.md

step "7  a skill is not a forge"
uv run forge-prompts --check examples/input/not-a-forge.md || true

# step "8  the real thing (needs a local model)"
# uv run forge-prompts "@examples/input/anchor.txt" --model qwen2.5:14b -o examples/out/deer.json --force
