# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot
$frame = "examples/input/frame_000018_t0.750s.png"
$art = "examples/pixel-art"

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

    Step "6  pixel art through the smooth key"
    uv run remove-background "$art/fox-on-white.png" -o examples/out/pixel-smooth.png --force

    Step "7  a hard key"
    uv run remove-background "$art/fox-on-white.png" -m pixel -t 24 -o examples/out/pixel-hard.png --force

    Step "8  a hard key on the art's own grid"
    uv run remove-background "$art/fox-on-white.png" -m pixel -t 24 --grid auto -o examples/out/pixel-grid.png --force

    Step "9  repaint the rim"
    uv run remove-background "$art/fox-on-white.png" -m halo -t 24 -o examples/out/pixel-halo.png --force

    Step "10 a painted checkerboard"
    uv run remove-background "$art/fox-on-checker.png" -m checker -t 24 --grid auto -o examples/out/pixel-checker.png --force

    Step "11 any background, by the outline"
    uv run remove-background "$art/fox-on-gradient.png" -m outline --grid auto -o examples/out/pixel-outline.png --force
}
finally {
    Pop-Location
}
