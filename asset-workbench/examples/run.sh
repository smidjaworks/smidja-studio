#!/usr/bin/env bash
# The workbench is a browser app; its Prompts and Generate stages need a live
# LLM endpoint and a running ComfyUI, so there is nothing headless to render
# here. This shows the command surface and points at the settings.
# From the project folder:  bash examples/run.sh
set -euo pipefail

cd "$(dirname "$0")/.."

step() {
    printf '\n\033[36m--- %s\033[0m\n' "$1"
}

step "1  the command surface"
uv run asset-workbench --help

step "2  a sample API-format workflow lives in examples/input/workflow.json"
echo "Point the workbench's 'workflow folder' setting at examples/input to try it."

# step "3  launch it (opens a browser; needs an LLM + ComfyUI configured)"
# uv run asset-workbench examples/input --stage prompts
