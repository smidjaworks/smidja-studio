# The workbench is a browser app; its Prompts and Generate stages need a live
# LLM endpoint and a running ComfyUI, so there is nothing headless to render
# here. This shows the command surface and points at the settings.
# From the project folder:  pwsh examples/run.ps1
$ErrorActionPreference = "Stop"

$project = Split-Path -Parent $PSScriptRoot

function Step($text) {
    Write-Host ""
    Write-Host "--- $text" -ForegroundColor Cyan
}

Push-Location $project
try {
    Step "1  the command surface"
    uv run asset-workbench --help

    Step "2  a sample API-format workflow lives in examples/input/workflow.json"
    Write-Host "Point the workbench's 'workflow folder' setting at examples/input to try it."

    # Step "3  launch it (opens a browser; needs an LLM + ComfyUI configured)"
    # uv run asset-workbench examples/input --stage prompts
}
finally {
    Pop-Location
}
