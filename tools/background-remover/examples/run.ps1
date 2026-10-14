# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot
$frame = "examples/input/frame_000018_t0.750s.png"

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  sample the colour off the border"
    uv run remove-background $frame -o examples/out/sampled.png --force

    Step "2  name it, and soften the edge"
    uv run remove-background $frame white --soft 40 --despill -o examples/out/soft.png --force

    Step "3  every matching pixel, reachable or not"
    uv run remove-background $frame --everywhere -o examples/out/everywhere.png --force

    Step "4  what would the whole folder do?"
    uv run remove-background examples/input --soft 40 --despill --dry-run

    Step "5  the whole folder"
    uv run remove-background examples/input --soft 40 --despill -o examples/out/cutouts --force
}
finally {
    Pop-Location
}
