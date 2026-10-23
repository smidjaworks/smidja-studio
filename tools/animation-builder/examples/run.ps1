# Runs every command in examples/README.md, writing to examples/out/.
# Example 2 is the one committed as examples/result/fox.gif.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  what would it build?"
    uv run build-animation examples/input --dry-run

    Step "2  the default: 12 fps, looping forever"
    uv run build-animation examples/input -o examples/out/fox.gif --force

    Step "3  slower, and holding the last frame"
    uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/held.gif --force

    Step "4  the same timing, exactly, as webp"
    uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/exact.webp --force

    Step "4b  and the other two formats, for the size comparison"
    uv run build-animation examples/input --fps 8 --hold last=400 --lossy -o examples/out/lossy.webp --force
    uv run build-animation examples/input --fps 8 --hold last=400 -o examples/out/apng.png --force

    Step "5  a rhythm spelled out frame by frame"
    uv run build-animation examples/input --durations 80x3,400,80x3 -o examples/out/rhythm.gif --force

    Step "6  there and back again, at double size"
    uv run build-animation examples/input --boomerang --scale 2 --fps 10 -o examples/out/pingpong.gif --force

    Step "7  a frame that plays twice"
    uv run build-animation examples/input --fps 8 --repeat 3=2 -o examples/out/repeated.gif --force

    Step "7b  the same repeat, where apng keeps the copy"
    uv run build-animation examples/input --fps 8 --repeat 3=2 -o examples/out/repeated.png --force

    Step "8  one of a packed sheet's named animations"
    uv run build-animation examples/packed/fox.png --animation run --format webp -o examples/out/fox.run.webp --force
}
finally {
    Pop-Location
}
