# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  pwsh examples/run.ps1 clip.mp4
param([Parameter(Mandatory)][string]$Clip)  # its path from the project folder
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  how many frames is that?"
    uv run extract-frames $clip --dry-run

    Step "2  every frame"
    uv run extract-frames $clip -o examples/out/frames --force

    Step "3  just the 0.7s-1.3s stretch"
    uv run extract-frames $clip --start 0.7 --end 1.3 -o examples/out/stretch --force

    Step "4  the first eight frames"
    uv run extract-frames $clip --max-frames 8 -o examples/out/first --force
}
finally {
    Pop-Location
}
