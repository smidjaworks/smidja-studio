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
    Step "1  every second frame"
    uv run sequence-frames examples/input --frames 0-15/2 -o examples/out/second --force

    Step "2  a frame shown twice"
    uv run sequence-frames examples/input --frames 3,6,9,6 -o examples/out/back --force

    Step "3  forwards, a held frame, then backwards"
    uv run sequence-frames examples/input --frames 0-8/4,8,8-0/4 -o examples/out/there-and-back --force
}
finally {
    Pop-Location
}
