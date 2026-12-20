# The window check's driver, started inside Windows Sandbox at logon (scripts/window-check.py).
# It serves the checkout's workbench on loopback, opens the window on it, takes the steps of
# checks.ps1, writes C:\results\done.json last and shuts the sandbox down, unless the plan keeps it.

$ErrorActionPreference = 'Stop'
$Results = 'C:\results'
$Base = 'http://127.0.0.1:8765'
$DevtoolsPort = 9333
. (Join-Path $PSScriptRoot 'screen.ps1')

function Write-Step([string] $text) {
    [System.IO.File]::AppendAllText("$Results\steps.log", "$text`r`n")
}

# One step: its name, what it does, and a picture after it, or of where it failed.
$script:StepCount = 0
function Step([string] $name, [scriptblock] $body) {
    $script:StepCount++
    $picture = '{0:00}-{1}' -f $script:StepCount, ($name -replace '[^A-Za-z0-9]+', '-')
    try {
        & $body
        Save-Screen "$Results\$picture.png"
        Write-Step "ok    $name"
    } catch {
        Write-Step "FAIL  ${name}: $_"
        try { Save-Screen "$Results\$picture-failed.png"; Save-Tree "$Results\$picture-failed.txt" } catch { Write-Step "      $_" }
        throw
    }
}

function Wait-For([string] $what, [scriptblock] $test, [int] $seconds = 20) {
    $until = (Get-Date).AddSeconds($seconds)
    do {
        $found = try { & $test } catch { $null }
        if ($found) { return $found }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $until)
    throw "no $what after $seconds s"
}

function Start-Server {
    $sources = Get-ChildItem C:\repo\libs, C:\repo\tools -Directory | ForEach-Object { "$($_.FullName)\src" }
    $env:PYTHONPATH = (@('C:\repo\apps\asset-workbench\src', 'C:\repo\apps\asset-workbench\.venv\Lib\site-packages') + $sources) -join ';'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:ASSET_WORKBENCH_HOME = 'C:\home'
    Start-Process C:\python\python.exe -ArgumentList '-m', 'asset_workbench', '--port', '8765', '--no-browser' -WindowStyle Hidden `
        -RedirectStandardOutput "$Results\server.log" -RedirectStandardError "$Results\server-errors.log" -WorkingDirectory C:\ | Out-Null
    Wait-For 'answer from the server' { (Invoke-RestMethod "$Base/health" -TimeoutSec 2).ok } 120 | Out-Null
}

# The runtime shared from the host, told to the sandbox's Windows the way its installer would.
function Register-WebView {
    $key = 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\ClientState\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    New-Item $key -Force | Out-Null
    Set-ItemProperty $key EBWebView (Get-ChildItem C:\webview2 -Directory | Select-Object -First 1).FullName
}

$ok = $false
try {
    Register-WebView
    Start-Server
    # Its DevTools port, which the checks use to say what the page would (a game's window to open).
    $env:SMIDJA_DEVTOOLS_PORT = $DevtoolsPort
    $script:Window = Start-Process C:\window\shell.exe -ArgumentList '--attach', $Base -PassThru `
        -RedirectStandardOutput "$Results\window.log" -RedirectStandardError "$Results\window-errors.log"
    $null = $script:Window.Handle # kept, so its exit code can be read
    . (Join-Path $PSScriptRoot 'checks.ps1')
    $ok = $true
} catch {
    Write-Step "stopped: $_"
    if ($script:Window -and $script:Window.HasExited) { Write-Step "the window had exited, code $($script:Window.ExitCode)" }
    Copy-Item C:\home\logs $Results -Recurse -ErrorAction SilentlyContinue
}
[System.IO.File]::WriteAllText("$Results\done.json", (@{ ok = $ok } | ConvertTo-Json))
if (-not (Get-Content -Raw "$Results\plan.json" | ConvertFrom-Json).keep) { shutdown.exe /s /t 3 | Out-Null }
