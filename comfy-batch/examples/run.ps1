# Runs the commands in examples/README.md, writing to examples/out/.
# The dry-run commands need nothing running. The commented live command needs a
# ComfyUI serving at --host with the workflow's models installed.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  what would it queue? (no ComfyUI needed)"
    uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --dry-run

    Step "2  four images each, at a set size (still a dry run)"
    uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --size 768x768 --images-per-prompt 4 --dry-run

    Step "3  override the render knobs (still a dry run)"
    uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --steps 30 --cfg 6.5 --sampler euler --negative "blurry, extra limbs" --dry-run

    # Step "4  the real thing (needs a running ComfyUI)"
    # uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json -o examples/out --force
}
finally {
    Pop-Location
}
