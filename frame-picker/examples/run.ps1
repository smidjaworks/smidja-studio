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
    Step "1  how many would survive?"
    uv run pick-frames examples/input --unique --dry-run

    Step "2  one frame per run, the crispest of each"
    uv run pick-frames examples/input --unique --pick sharpest -o examples/out/picked --force

    Step "3  group harder"
    uv run pick-frames examples/input -t 10 --pick sharpest -o examples/out/loose --force

    Step "4  no grouping, just every fifth frame"
    uv run pick-frames examples/input --every 5 -o examples/out/every --force

    Step "5  picking by hand"
    # The page is a click-through, so the runner drives the HTTP endpoints it
    # uses and keeps frames 0, 2, 3 and 15 by hand.
    $port = 31287
    $proc = Start-Process -FilePath uv -ArgumentList @(
        "run", "pick-frames", "examples/input", "--ui", "--no-browser",
        "--port", "$port", "-o", "examples/out/by-hand", "--force"
    ) -PassThru -NoNewWindow
    foreach ($i in 1..100) {
        if ($proc.HasExited) { throw "the picker server exited before it could be reached" }
        try {
            Invoke-RestMethod "http://127.0.0.1:$port/frames.json" -TimeoutSec 2 | Out-Null
            break
        } catch { Start-Sleep -Milliseconds 100 }
    }
    Invoke-RestMethod -Method Post "http://127.0.0.1:$port/save" `
        -ContentType "application/json" -Body '{"indices":[0,2,3,15]}' |
        ConvertTo-Json -Compress
    Invoke-RestMethod -Method Post "http://127.0.0.1:$port/quit" `
        -ContentType "application/json" -Body '{}' | Out-Null
    Wait-Process -Id $proc.Id
}
finally {
    Pop-Location
}
