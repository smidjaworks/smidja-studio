# Runs every command in examples/README.md, writing to examples/out/.
# Example 3 is the one committed as examples/result/exported.png.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  how big would the sheet be?"
    uv run contact-sheet examples/input --dry-run

    Step "2  a folder of frames, captioned by name"
    uv run contact-sheet examples/input -o examples/out/frames.png --force

    Step "3  an export from asset-workbench, captioned by prompt and seed"
    uv run contact-sheet examples/exported -c 2 -o examples/out/exported.png --force

    Step "4  seeds only, smaller and wider"
    uv run contact-sheet examples/exported -c 4 --tile 96 --caption seed -o examples/out/seeds.png --force

    Step "5  who is taller: figures at one scale"
    uv run contact-sheet examples/input --layout one-scale --against frame_000005_t0.208s --heights examples/heights.json --tile 160 -o examples/out/line-up.png --force
}
finally {
    Pop-Location
}
