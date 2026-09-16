# Runs every command in examples/README.md, writing to examples/out/.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot
$port = 31290

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    # uv warns about any VIRTUAL_ENV inherited from the caller's shell; the
    # runner's children get a clean one.
    $env:VIRTUAL_ENV = $null

    # The later stages follow the pick stage's output, so a leftover run
    # would change what the state shows. Start from nothing, every time.
    if (Test-Path examples/out) { Remove-Item -Recurse -Force examples/out }

    Step "one workbench session, four stages, driven over HTTP"
    # The pages are a click-through, so the runner drives the HTTP endpoints
    # they use: regroup the pick page, save a hand-picked set, key the
    # background out of it, lay out and save a sheet, plan and save an
    # animation.
    $err = Join-Path $env:TEMP "sprite-workbench-examples.err"
    $proc = Start-Process -FilePath uv -ArgumentList @(
        "run", "sprite-workbench", "examples/input", "--no-browser",
        "--port", "$port", "-o", "examples/out", "--force"
    ) -PassThru -WindowStyle Hidden -RedirectStandardError $err -RedirectStandardOutput (Join-Path $env:TEMP "sprite-workbench-examples.out")
    foreach ($i in 1..100) {
        if ($proc.HasExited) { throw "the workbench exited before it could be reached" }
        try {
            Invoke-RestMethod "http://127.0.0.1:$port/state.json" -TimeoutSec 2 | Out-Null
            break
        } catch { Start-Sleep -Milliseconds 100 }
    }

    Step "the chain, as the page first sees it"
    $state = Invoke-RestMethod "http://127.0.0.1:$port/state.json"
    $state.stages.PSObject.Properties | ForEach-Object {
        "{0,-8} {1,3} frames  {2}" -f $_.Name, $_.Value.count, $_.Value.input
    }

    Step "the pick page, regrouped at -t 10"
    $group = Invoke-RestMethod -Method Post "http://127.0.0.1:$port/pick/group" `
        -ContentType "application/json" -Body (@{
            unique = $true; threshold = 10; compare = "last"
            scenes = $false; scene_threshold = 0.25; pick = "first"
        } | ConvertTo-Json)
    "the 16 frames fall into {0} runs" -f ($group.frames[-1].group + 1)

    Step "saving picks by hand: frames 0, 2, 3 and 15"
    $saved = Invoke-RestMethod -Method Post "http://127.0.0.1:$port/pick/save" `
        -ContentType "application/json" -Body '{"indices":[0,2,3,15]}'
    "saved $($saved.written) picks"

    Step "the process page: white sampled off the border, soft 40, despill"
    $thumb = Invoke-WebRequest "http://127.0.0.1:$port/process/thumb/0?w=64&soft=40&despill=true" -UseBasicParsing
    "frame 0 keyed on {0}, {1}% cleared" -f $thumb.Headers["X-Key-Color"], `
        [math]::Round([double]$thumb.Headers["X-Cleared"] * 100)
    $saved = Invoke-RestMethod -Method Post "http://127.0.0.1:$port/process/save" `
        -ContentType "application/json" -Body '{"soft":40,"despill":true}'
    "saved {0} cutouts, {1}% cleared overall" -f $saved.written, [math]::Round($saved.cleared * 100)

    Step "the pack page: grid of two columns, 2px padding, trimmed"
    $knobs = '{"mode":"grid","columns":2,"padding":2,"trim":true}'
    $layout = Invoke-RestMethod -Method Post "http://127.0.0.1:$port/pack/layout" `
        -ContentType "application/json" -Body $knobs
    "{0} sprites, {1}x{2}, {3}% used" -f $layout.source.count, `
        $layout.sheet.width, $layout.sheet.height, [math]::Round($layout.occupancy * 100)
    Invoke-RestMethod -Method Post "http://127.0.0.1:$port/pack/save" `
        -ContentType "application/json" -Body $knobs | Out-Null

    Step "the animate page: 8fps, the last frame held 400ms, frame 1 twice"
    $knobs = '{"format":"gif","fps":8,"holds":["last=400"],"repeats":["1=2"]}'
    $plan = Invoke-RestMethod -Method Post "http://127.0.0.1:$port/animate/plan" `
        -ContentType "application/json" -Body $knobs
    "{0} frames, {1}ms" -f $plan.played, $plan.total_ms
    $plan.notes | ForEach-Object { $_ }
    Invoke-RestMethod -Method Post "http://127.0.0.1:$port/animate/save" `
        -ContentType "application/json" -Body $knobs | Out-Null

    Invoke-RestMethod -Method Post "http://127.0.0.1:$port/quit" `
        -ContentType "application/json" -Body '{}' | Out-Null
    Wait-Process -Id $proc.Id

    Step "the session, as the command reported it"
    Get-Content $err
    Remove-Item $err -ErrorAction SilentlyContinue
}
finally {
    Pop-Location
}
