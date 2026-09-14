# Runs every command in examples/README.md, writing to examples/out/.
# Example 2 is the one committed as examples/result/fox.png.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  what would the sheet look like?"
    uv run pack-sprites examples/input --dry-run

    Step "2  the default grid"
    uv run pack-sprites examples/input -o examples/out/fox.png --force

    Step "3  packed and trimmed, where the space is won"
    uv run pack-sprites examples/input --layout packed --trim -o examples/out/packed.png --force

    Step "4  one padded strip, rounded to a power of two"
    uv run pack-sprites examples/input -c 7 --padding 2 --pot -o examples/out/strip.png --force
}
finally {
    Pop-Location
}
