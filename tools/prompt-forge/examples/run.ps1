# Runs the commands in examples/README.md, writing to examples/out/.
# The dry-run commands need no model. The commented live command needs a local
# model serving an OpenAI-compatible endpoint (e.g. `ollama serve`).
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  what would it send? (no model needed)"
    uv run forge-prompts "@examples/input/anchor.txt" --dry-run

    Step "2  a different target model and count (still a dry run)"
    uv run forge-prompts "@examples/input/anchor.txt" -n 12 --target-model h3 --dry-run

    Step "3  steer the writer with rules (still a dry run)"
    uv run forge-prompts "@examples/input/anchor.txt" --rules "no wings, under 40 words" --dry-run

    Step "4  add to a batch you already have (still a dry run)"
    uv run forge-prompts "@examples/input/anchor.txt" --avoid-existing examples/input/deer-batch.json --dry-run

    Step "5  a forge of your own, from a folder (still a dry run)"
    uv run forge-prompts "@examples/input/anchor.txt" --forge examples/input/forges --target-model flux --dry-run

    Step "6  is this file a forge?"
    uv run forge-prompts --check examples/input/forges/flux.md

    Step "7  a skill is not a forge"
    uv run forge-prompts --check examples/input/not-a-forge.md

    # Step "8  the real thing (needs a local model)"
    # uv run forge-prompts "@examples/input/anchor.txt" --model qwen2.5:14b -o examples/out/deer.json --force
}
finally {
    Pop-Location
}
