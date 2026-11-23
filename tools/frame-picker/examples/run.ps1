# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  how many would survive?"
    uv run pick-frames examples/input --unique --dry-run

    Step "2  one frame per run, the crispest of each"
    uv run pick-frames examples/input --unique --pick sharpest -o examples/out/picked --force

    Step "3  group harder"
    uv run pick-frames examples/input -t 10 --pick sharpest -o examples/out/loose --force

    Step "4  no grouping, just every fifth frame"
    uv run pick-frames examples/input --every 5 -o examples/out/every --force

    Step "5  skip the blurred frames of a move"
    uv run pick-frames examples/input --unique --blur-margin 0.01 -o examples/out/sharp --force
}
finally {
    Pop-Location
}
