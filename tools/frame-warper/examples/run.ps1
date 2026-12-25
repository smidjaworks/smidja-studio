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
    Step "1  a rug on the floor"
    uv run warp-frames examples/input/rug --floor 3x3 --tile 120x60 -o examples/out/floor --force

    Step "2  a sign on the left wall"
    uv run warp-frames examples/input/sign --wall left --wide 1.5 --tile 120x60 -o examples/out/left --force

    Step "3  the same sign on the right wall"
    uv run warp-frames examples/input/sign --wall right --wide 1.5 --tile 120x60 -o examples/out/right --force

    Step "4  four corners of your own"
    uv run warp-frames examples/input/sign --corners 0,20 90,0 90,60 0,88 -o examples/out/corners --force

    Step "5  the rug made straight again"
    uv run warp-frames examples/out/floor --from 180,0 360,90 180,180 0,90 --to 256x256 -o examples/out/flat --force
}
finally {
    Pop-Location
}
