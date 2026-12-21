# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot
$frame = "examples/input/frame_000005_t0.208s.png"
$art = "examples/pixel-art/fox-strays.png"

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  specks and pinholes"
    uv run clean-sprites $frame -o examples/out/plain.png --force

    Step "2  name the background"
    uv run clean-sprites $frame --background white -o examples/out/background.png --force

    Step "3  a tighter match"
    uv run clean-sprites $frame --background white --tolerance 24 -o examples/out/tight.png --force

    Step "4  what would the whole folder do?"
    uv run clean-sprites examples/input --background white --dry-run

    Step "5  the whole folder"
    uv run clean-sprites examples/input --background white -o examples/out/run --force

    Step "6  pixel art, pixel by pixel"
    uv run clean-sprites $art --dry-run

    Step "7  pixel art on its grid"
    uv run clean-sprites $art --grid auto -o examples/out/fox.png --force

    Step "8  odd colours too"
    uv run clean-sprites $art --grid auto --odd --dry-run
}
finally {
    Pop-Location
}
