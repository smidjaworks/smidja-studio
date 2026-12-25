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
    Step "1  a place for each frame"
    uv run place-frames examples/input --size 100x100 --at 8,0 8,2 8,6 8,8 8,10 8,14 8,20 -o examples/out/followed --force

    Step "2  one place for every frame"
    uv run place-frames examples/input --size 112x128 --at 8,0 -o examples/out/one --force

    Step "3  room on every side"
    uv run place-frames examples/input --size 140x140 --at=-6,-6 -o examples/out/room --force
}
finally {
    Pop-Location
}
