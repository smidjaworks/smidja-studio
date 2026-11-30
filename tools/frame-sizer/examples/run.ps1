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
    Step "1  which frames are off?"
    uv run size-frames examples/input

    Step "2  a tighter band"
    uv run size-frames examples/input --flag 4

    Step "3  the off frames brought to the set's height"
    uv run size-frames examples/input --normalise --flag 4 -o examples/out/even --force

    Step "4  the first frame's height as the target"
    uv run size-frames examples/input --normalise --reference 1 --flag 4 -o examples/out/first --force

    Step "5  the whole set at one size, standing on the bottom edge"
    uv run size-frames examples/input --to 64x64 --anchor feet --resample smooth -o examples/out/small --force

    Step "6  the art's own size"
    uv run size-frames examples/input --to art -o examples/out/art --force

    Step "7  cut to the character"
    uv run size-frames examples/input --crop character --room 0 -o examples/out/crop --force

    Step "8  a box of your own, centred in the frame"
    uv run size-frames examples/input --crop 8,0,112,128 --after centre -o examples/out/framed --force
}
finally {
    Pop-Location
}
