# Runs every command in examples/README.md, writing to examples/out/.
# Example 2 is the one committed as examples/result/fox-girl-15bit.json and .png.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  the frames' palette, written nowhere"
    uv run extract-palette examples/input --dry-run

    Step "2  eight colours a SNES could show, dark to light, with a swatch"
    uv run extract-palette examples/input -n 8 -d 15 --order luminance --swatch -o examples/out/fox-girl-15bit.json --force

    Step "3  one frame, k-means, round the colour wheel"
    uv run extract-palette examples/input/frame_000005_t0.208s.png -m kmeans --order hue --swatch -o examples/out/frame-5.json --force

    Step "4  every colour left at 6 bits"
    uv run extract-palette examples/input -d 6 -m exact -n 64 --dry-run

    Step "5  five colours, small bright ones folded away"
    uv run extract-palette examples/input/frame_000005_t0.208s.png -n 5 -m kmeans --order importance --dry-run

    Step "6  the same five, accents kept"
    uv run extract-palette examples/input/frame_000005_t0.208s.png -n 5 -m kmeans --order importance --accents keep --dry-run
}
finally {
    Pop-Location
}
