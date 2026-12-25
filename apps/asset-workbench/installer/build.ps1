<#
.SYNOPSIS
Build the Windows installer: a bundled Python with the workbench in it, its window, a setup exe.

.DESCRIPTION
Stages build\stage\ (what gets installed), smoke-tests it, then compiles
asset-workbench.iss into build\SmidjaStudio-Setup-<version>.exe. Needs uv, Go and, for the
last step, Inno Setup 6. Signs the window's exe and the setup exe when AW_SIGN_COMMAND is set.
See README.md.

.PARAMETER StageOnly
Stop after the smoke test, without making the setup exe.

.EXAMPLE
./build.ps1
./build.ps1 -StageOnly
#>
param([switch]$StageOnly)

$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$app = Split-Path $here -Parent
$build = Join-Path $here "build"
$stage = Join-Path $build "stage"
$runtime = Join-Path $stage "runtime"
$python = Join-Path $runtime "python.exe"

function Step($message) { Write-Host "-- $message" -ForegroundColor Cyan }

function Native {
    # Run a program and stop the build when it fails.
    & $args[0] @($args | Select-Object -Skip 1)
    if ($LASTEXITCODE -ne 0) { throw "$($args[0]) failed with exit code $LASTEXITCODE" }
}

function Sign($file) {
    # AW_SIGN_COMMAND is a signtool line with {file} where the file goes, e.g.
    #   signtool sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 /a "{file}"
    if (-not $env:AW_SIGN_COMMAND) { Write-Host "   not signed: $file (AW_SIGN_COMMAND is not set)"; return }
    $line = $env:AW_SIGN_COMMAND.Replace("{file}", $file)
    cmd /c $line
    if ($LASTEXITCODE -ne 0) { throw "signing $file failed" }
}

# The version, from the one place it is kept.
$version = (Select-String -Path (Join-Path $app "pyproject.toml") -Pattern '^version = "([^"]+)"').Matches[0].Groups[1].Value
$numbers = @($version.Split(".") | ForEach-Object { [int]($_ -replace '\D.*$', '') })
while ($numbers.Count -lt 4) { $numbers += 0 }
Write-Host "Smidja Studio $version"

$lock = @{}
Get-Content (Join-Path $here "runtime.lock") | Where-Object { $_ -match '^(\w+)=(.+)$' } | ForEach-Object { $lock[$Matches[1]] = $Matches[2].Trim() }

Step "secret scan (gitleaks, .gitleaks.toml)"
# Nothing ships from a history that holds a secret or personal information; `task secrets` is the same scan.
if (-not (Get-Command gitleaks -ErrorAction SilentlyContinue)) { throw "gitleaks is not installed (CONTRIBUTING.md, Secrets)" }
$repo = (& git -C $here rev-parse --show-toplevel)
Native gitleaks git $repo --no-banner --redact
Native gitleaks git $repo --no-banner --redact --staged
Native gitleaks git $repo --no-banner --redact --pre-commit

Step "fresh stage"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force $runtime, (Join-Path $build "cache") | Out-Null

Step "Python $($lock.version) (embeddable)"
$zip = Join-Path $build "cache\$(Split-Path $lock.url -Leaf)"
if (-not (Test-Path $zip)) { Invoke-WebRequest -UseBasicParsing -Uri $lock.url -OutFile $zip }
$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $lock.sha256) { Remove-Item $zip; throw "$zip has SHA256 $hash, runtime.lock says $($lock.sha256)" }
Expand-Archive $zip -DestinationPath $runtime
$signature = Get-AuthenticodeSignature $python
if ($signature.Status -ne "Valid") { throw "python.exe is not validly signed: $($signature.Status)" }
# The embeddable Python ignores PYTHONPATH and site; its ._pth is the whole of sys.path.
$short = "python" + ($lock.version.Split(".")[0..1] -join "")
Set-Content -Encoding ascii (Join-Path $runtime "$short._pth") @("$short.zip", ".", "Lib\site-packages", "import site")

Step "the page's TypeScript (esbuild, ui/pagebuild.py)"
# Compiled here, into src/asset_workbench/ui/compiled/, which the wheel carries (pyproject's
# artifacts): the install never needs node. --force, so a stale manifest cannot slip through.
Push-Location $app
try { Native uv run --frozen asset-workbench-page --force } finally { Pop-Location }

Step "the workbench and its locked dependencies"
$requirements = Join-Path $build "requirements.txt"
$packages = Join-Path $runtime "Lib\site-packages"
Push-Location $app
try {
    # Path sources come out as relative paths, so both run from the app's folder. --no-sources:
    # the projects' own `editable = true` sources would otherwise link back into this checkout.
    Native uv export --frozen --no-dev --no-editable --no-hashes --system-certs --quiet -o $requirements
    Native uv pip install --system-certs --quiet --no-sources --python $python --target $packages --requirement $requirements
} finally { Pop-Location }
$links = @(Get-ChildItem $packages -Filter "*.pth" | Where-Object { $_.Name -match "editable" })
if ($links) { throw "editable installs point back into the checkout: $($links.Name -join ', ')" }
# --target puts console scripts in bin\; the window (Smidja Studio.exe) is the only way in.
Remove-Item -Recurse -Force (Join-Path $packages "bin") -ErrorAction SilentlyContinue
# The built guide, docs/guide/html/, served by the app as the guide drawer and the "?" help
# (features/core/routes/guide.py looks for asset_workbench\guide\ first). Static files only: the
# generator and its sources stay behind.
$builtGuide = Join-Path (Split-Path (Split-Path $app -Parent) -Parent) "docs\guide\html"
$guide = Join-Path $packages "asset_workbench\guide"
New-Item -ItemType Directory -Force $guide | Out-Null
Copy-Item -Recurse (Join-Path $builtGuide "*") $guide
Native $python -m compileall -q -j 0 $packages

Step "the window (apps/desktop-shell, Go + Wails)"
# Smidja Studio.exe: starts the bundled Python as its server and shows the page in a WebView2
# window. Its icon, version and manifest go in through a .syso that cmd/winres writes.
$shell = Join-Path (Split-Path $app -Parent) "desktop-shell"
$icon = Join-Path $app "branding\smidja-studio\smidja-studio.ico"
$exe = Join-Path $stage "Smidja Studio.exe"
Push-Location $shell
$env:GOARCH = "amd64"; $env:CGO_ENABLED = "0"
try {
    Native go run ./cmd/winres -icon $icon -version $version
    Native go build -tags production -trimpath -ldflags "-H windowsgui -s -w -X main.version=$version" -o $exe .
} finally {
    Remove-Item Env:GOARCH, Env:CGO_ENABLED
    Pop-Location
}
Copy-Item $icon (Join-Path $stage "icon.ico")

Step "licences (THIRD_PARTY_NOTICES.md, What the Windows setup carries)"
# Python's and the packages' own come with them (runtime\LICENSE.txt, each *.dist-info). These are
# the rest: ours, the notices, the GPL and LGPL for PyAV's FFmpeg, and what is linked into the window.
$licenses = Join-Path $stage "licenses"
New-Item -ItemType Directory -Force $licenses | Out-Null
$root = Split-Path (Split-Path $app -Parent) -Parent
Copy-Item (Join-Path $root "LICENSE") (Join-Path $stage "LICENSE.txt")
Copy-Item (Join-Path $root "THIRD_PARTY_NOTICES.md") $stage
Copy-Item (Join-Path $here "licenses\*.txt") $licenses
Push-Location $shell
try {
    $wails = Native go list -m -f "{{.Dir}}" github.com/wailsapp/wails/v3
    $texts = @{
        "go.txt"                   = Join-Path (Native go env GOROOT) "LICENSE"
        "golang.org-x-sys.txt"     = Join-Path (Native go list -m -f "{{.Dir}}" golang.org/x/sys) "LICENSE"
        "go-ole.txt"               = Join-Path (Native go list -m -f "{{.Dir}}" github.com/go-ole/go-ole) "LICENSE"
        "wails.txt"                = Join-Path $wails "LICENSE"
        "wails-webview2loader.txt" = Join-Path $wails "internal\webview2\webviewloader\LICENSE"
        "wails-file-dialog.txt"    = Join-Path $wails "internal\go-common-file-dialog\LICENSE"
    }
} finally { Pop-Location }
# A text that moved stops the build ($ErrorActionPreference): a setup never goes out without one.
foreach ($name in $texts.Keys) { Copy-Item $texts[$name] (Join-Path $licenses $name) }

Step "smoke test"
$smoke = Join-Path $build "smoke"
if (Test-Path $smoke) { Remove-Item -Recurse -Force $smoke }
$game = Join-Path $smoke "game"
New-Item -ItemType Directory -Force $game | Out-Null
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$listener.Start(); $port = $listener.LocalEndpoint.Port; $listener.Stop()
$env:ASSET_WORKBENCH_HOME = Join-Path $smoke "home"
# From elsewhere, so nothing in this checkout can stand in for what was installed.
Push-Location $smoke
$server = $null
$window = $null
try {
    $modules = "asset_workbench.desktop, sprite_workbench, frame_extractor, frame_picker, frame_sequencer, background_remover, frame_placer, frame_sizer, frame_warper, sprite_cleaner, sprite_packer, animation_builder, prompt_forge, comfy_batch, contact_sheet, palette_extractor, workbench_core, workbench_events, workbench_audit, av, numpy, keyring"
    Native $python -c "import $modules; b = keyring.get_keyring(); print('   keyring:', type(b).__module__); assert type(b).__module__ == 'keyring.backends.Windows', b"
    # The compiled page came along and matches its sources: otherwise the server would compile it
    # on start with this machine's node, which an install does not have.
    Native $python -c "from asset_workbench.ui.pagebuild import stale; why = stale(); assert not why, why"
    # A game open from the start, so its catalog is made by the bundled migrations.
    $server = Start-Process -FilePath $python -ArgumentList "-m", "asset_workbench", "`"$game`"", "--no-browser", "--port", $port -PassThru -WindowStyle Hidden
    $base = "http://127.0.0.1:$port"
    $answered = $false
    for ($i = 0; $i -lt 100 -and -not $answered; $i++) {
        try { $answered = (Invoke-WebRequest -UseBasicParsing "$base/").StatusCode -eq 200 } catch { Start-Sleep -Milliseconds 200 }
    }
    if (-not $answered) { throw "the staged workbench did not answer on $base" }
    # The page, the build pages' scoped stylesheet, a catalog read (migrations) and a compiled module.
    # /ui/toggles.js is a compiled .tsx module: the page's compiled output made it into the package.
    # /guide/docs/index.html and /guide/help.json: the built guide was copied in for the drawer and the "?".
    foreach ($path in "/settings.json", "/logo.svg", "/build-ui/style.css", "/catalog.json", "/ui/toggles.js", "/guide/docs/index.html", "/guide/help.json") {
        $status = (Invoke-WebRequest -UseBasicParsing "$base$path").StatusCode
        if ($status -ne 200) { throw "$path answered $status" }
    }
    Invoke-WebRequest -UseBasicParsing -Method Post "$base/quit" | Out-Null
    if (-not $server.WaitForExit(10000)) { throw "the staged workbench did not stop on /quit" }
    Write-Host "   served and quit on port $port"
    # The window: started as the start-at-sign-in shortcut does (hidden, in the tray), it starts the
    # bundled server, which names its port in desktop.lock; the server's quit ends the window too.
    # One window at a time: a Smidja Studio already running (the installed one) would take the
    # staged exe's start as its own second launch, and no server would start here.
    if (Get-Process -Name "Smidja Studio" -ErrorAction SilentlyContinue) {
        throw "Smidja Studio is running: quit it from its tray, then build again (the window test starts one)"
    }
    $window = Start-Process -FilePath $exe -ArgumentList "--no-browser" -PassThru
    $lock = Join-Path $env:ASSET_WORKBENCH_HOME "desktop.lock"
    $answered = $false
    for ($i = 0; $i -lt 300 -and -not $answered; $i++) {
        try { $answered = (Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$((Get-Content $lock -ErrorAction Stop).Trim())/busy").StatusCode -eq 200 } catch { Start-Sleep -Milliseconds 200 }
    }
    if (-not $answered) { throw "the window's server did not answer (desktop.lock in $env:ASSET_WORKBENCH_HOME)" }
    Invoke-WebRequest -UseBasicParsing -Method Post "http://127.0.0.1:$((Get-Content $lock).Trim())/quit" | Out-Null
    if (-not $window.WaitForExit(15000)) { throw "the window did not quit with its server" }
    Write-Host "   the window started its server and quit with it"
} finally {
    if ($server -and -not $server.HasExited) { Stop-Process -Id $server.Id -Force }
    if ($window -and -not $window.HasExited) { Stop-Process -Id $window.Id -Force }
    Remove-Item Env:ASSET_WORKBENCH_HOME
    Pop-Location
    Remove-Item -Recurse -Force $smoke -ErrorAction SilentlyContinue
}
$size = (Get-ChildItem -Recurse -File $stage | Measure-Object -Sum Length).Sum / 1MB
Write-Host ("   stage: {0:N0} MB" -f $size)

Sign $exe
if ($StageOnly) { Write-Host "staged in $stage"; return }

Step "setup exe"
$iscc = @(
    (Get-Command iscc -ErrorAction SilentlyContinue | ForEach-Object Source),
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 is not installed (winget install JRSoftware.InnoSetup); the stage is ready in $stage" }
Native $iscc /Q "/DAppVersion=$version" "/DStage=$stage" "/O$build" (Join-Path $here "asset-workbench.iss")
$setup = Join-Path $build "SmidjaStudio-Setup-$version.exe"
Sign $setup
# The app's update check downloads the setup only with its checksum beside it (services/updates.py).
$hash = (Get-FileHash -Algorithm SHA256 $setup).Hash.ToLower()
Set-Content -Encoding ascii -NoNewline -Path "$setup.sha256" -Value "$hash  $(Split-Path -Leaf $setup)"
Write-Host "built $setup"
Write-Host "  and $setup.sha256"
