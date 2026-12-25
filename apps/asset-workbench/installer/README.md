# installer

Builds `SmidjaStudio-Setup-<version>.exe`, a Windows installer that needs no Python, no uv
and no admin rights. ComfyUI and the LLM endpoint stay external, set in the page's settings as
before.

## What gets installed

To `%LOCALAPPDATA%\Programs\Smidja Studio\` (the user can pick another folder):

```
Smidja Studio.exe        the window (apps/desktop-shell, Go + Wails v3), what the shortcuts start
icon.ico                 the icon, branding/smidja-studio/smidja-studio.ico
LICENSE.txt, THIRD_PARTY_NOTICES.md   ours, and what the setup carries of others
licenses\                the texts the notices name: GPL, LGPL, the other libraries in PyAV's FFmpeg, Go, Wails
runtime\                 python.org's embeddable Python 3.11, signed by the PSF
runtime\python311._pth   its whole sys.path: the stdlib zip, itself, Lib\site-packages
runtime\Lib\site-packages\   asset-workbench, the tools and libs it uses, their locked dependencies
runtime\Lib\site-packages\asset_workbench\guide\   the built guide (docs/guide/html), for the guide drawer and the "?"
```

The window runs `runtime\pythonw.exe -m asset_workbench.desktop --shell --port N` inside a job
object, so the server never outlives it, and shows the page in a WebView2 window once the server
answers: the games window first, then a window per game (ADR 0009). It keeps the tray icon
(*Open Smidja Studio*, what runs, *Open in browser*, *Open data folder*, *Quit*) and one running
copy: a second start shows the window last in front. Closing a game's window lets the game go;
while something runs, closing the last one hides every window into the tray; *Quit* quits,
asking first when something would be lost. See `apps/desktop-shell/README.md` and
ADR 0008. The server's output goes to `~/.asset-workbench/logs/desktop.log`; WebView2 keeps its
data in `~/.asset-workbench/webview/`.

The window needs the Microsoft Edge WebView2 Runtime. Windows 11 has it and Windows 10 gets it
with its updates; where it is missing, setup says so, offers its download page and stops.

The packages are installed, not frozen, so the code finds its data (`ui/static`, the catalog and
audit migrations, the starters, sprite-workbench's pages) by `Path(__file__)` exactly as from a
checkout, and keyring finds its Windows backend.

Setup offers a desktop shortcut and, unticked, starting at sign-in (with `--no-browser`, which
starts the window hidden in the tray).
Upgrading replaces `runtime\` whole. An install from when it was called Asset Workbench
upgrades in place (same AppId, same folder); its old exe and shortcuts are removed.
Uninstalling removes the install folder only: the home (`~/.asset-workbench`: settings,
library, catalog, audit trail) and the game folders stay.

## Build

Needs [gitleaks](https://github.com/gitleaks/gitleaks) (see `CONTRIBUTING.md`, Secrets), [uv](https://docs.astral.sh/uv/), [Go](https://go.dev/) (builds the window, `apps/desktop-shell`; any host Go, it builds for amd64; no MSVC), node (npx fetches the pinned esbuild that compiles the page's `.ts`/`.tsx`;
the install itself carries the compiled `.js` and never needs node) and, for the setup exe,
[Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`).

```powershell
cd apps/asset-workbench/installer
./build.ps1              # build\SmidjaStudio-Setup-<version>.exe
./build.ps1 -StageOnly   # build\stage\ only, the folder setup would install
```

It runs, into `build\` (gitignored):

0. Scans the repo's history and uncommitted changes with gitleaks (`.gitleaks.toml`, the same
   scan as `task secrets`) and stops on any secret or personal information.
1. Downloads the Python pinned in `runtime.lock` (once, into `build\cache\`), checks its SHA256
   and that `python.exe` is validly signed, and writes the `._pth`.
2. Compiles the page's TypeScript (`asset-workbench-page --force`, `ui/pagebuild.py`) into
   `src/asset_workbench/ui/compiled/`, which the wheel carries as an artifact. Then
   `uv export --frozen --no-dev --no-editable` from `uv.lock`, then `uv pip install --no-sources
   --target runtime\Lib\site-packages`. `--no-sources` matters: without it the projects' own
   `editable = true` path sources install as links back into this checkout, which work only on the
   machine that built them. The build stops if any editable link is left.
3. Copies the built guide (`docs/guide/html/`: its pages, stylesheets, pictures, clips and
   `help.json`) into the package as `asset_workbench\guide\`, which the app serves under `/guide/`
   (the guide drawer and the "?" help; a checkout serves `docs/guide/html/` itself). Static files
   only, about 20 MB, most of it the guide's clips. Then byte-compiles everything, so the read-only install never writes `__pycache__`.
4. Builds the window, `apps/desktop-shell`: `go run ./cmd/winres` writes its icon, version (from
   `pyproject.toml`) and manifest into a `.syso`, then `go build -tags production` makes
   `Smidja Studio.exe` (64-bit, no console, DevTools off). Copies the icon beside it, then the
   licences: the repo's `LICENSE` and `THIRD_PARTY_NOTICES.md`, `licenses/` here (PyAV's FFmpeg and the
   libraries it uses) and those of the Go modules in the window, from the module cache.
5. Smoke test, from outside the checkout with a throwaway home: imports every local package,
   checks keyring's backend is `keyring.backends.Windows` and that the compiled page matches its
   sources, then serves with a game open and asks for the page, `/settings.json`,
   sprite-workbench's stylesheet, `/catalog.json` (the bundled migrations), `/ui/toggles.js` (a
   compiled module), `/guide/docs/index.html` and `/guide/help.json` (the guide came along), and stops it with `POST /quit`. Then starts the window itself hidden
   (`--no-browser`), finds its server's port in `desktop.lock`, asks `/busy`, and quits it through
   `POST /quit`: the window has to go with its server.
6. Signs the window's exe, compiles `asset-workbench.iss`, signs the setup exe.

The stage is about 220 MB, most of it PyAV's FFmpeg (63 MB), numpy and openai.

### Version

The one in `apps/asset-workbench/pyproject.toml`. It goes into the window's version info, the
setup's name and *Apps & features*. Raise it before a release; Inno Setup's `AppId` in
`asset-workbench.iss` must never change, or upgrades install beside the old copy.

### Python

`runtime.lock` names the embeddable zip and its SHA256. Keep it on the minor version in
`../.python-version`; python.org publishes embeddable zips for bugfix releases only, so 3.11 stays
on 3.11.9. Moving to 3.12+ means changing `.python-version`, `runtime.lock` and relocking.

### Licences

The setup carries GPL libraries, x264 and x265 inside PyAV
([ADR 0012](../../../docs/adr/0012-open-source-and-free.md)). When PyAV, Python or a Go module of the
window is raised, bring *What the Windows setup carries* in
[THIRD_PARTY_NOTICES.md](../../../THIRD_PARTY_NOTICES.md) up to date: the versions, and where the source is.

The source goes out beside the setup. `scripts/release-sources.py` downloads the source of PyAV and of
every library in its `av.libs`, checks each against a pinned SHA-256 and packs them into
`build\SmidjaStudio-Setup-<version>-sources.zip` (about 240 MB); downloads are kept in
`build\cache\sources\`. `task release` runs it first and stops when it fails. By itself:

```powershell
python scripts/release-sources.py --output sources.zip   # from the root; publishes nothing
```

When PyAV is raised it refuses until it is brought up to date:

1. `scripts/ffmpeg-latest.json` in PyAV's tag names the pyav-ffmpeg release. That release must still be on GitHub:
   its `scripts/pkg.py` has the address and SHA-256 of each source, for `SOURCES`.
2. libiconv, zlib, winpthreads and the GCC runtimes come from whatever MSYS2 shipped on the day of that
   release. Take the package from <https://repo.msys2.org/mingw/mingw64/> whose DLL has the same code (the
   `.text` and `.rdata` sections) as the one in the pyav-ffmpeg release, and its source from
   <https://repo.msys2.org/mingw/sources/>.
3. Take the texts in `licenses/` again from those sources, and the versions into the notices.

### Signing

Unsigned, Windows SmartScreen warns "Windows protected your PC" on the setup exe. Set
`AW_SIGN_COMMAND` to a signing line with `{file}` where the file goes, and the build signs the
window's exe and the setup exe:

```powershell
$env:AW_SIGN_COMMAND = 'signtool sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 /a "{file}"'
```

Azure Trusted Signing (its `signtool ... /dlib Azure.CodeSigning.Dlib.dll /dmdf metadata.json`
line) is the cheapest certificate with immediate SmartScreen reputation; an OV certificate also works.

## Release

From this machine, there is no CI: `task release -- <version> --notes <file>`
(`scripts/release.py`) raises the version, takes the notes from the file, runs `./build.ps1` (with `AW_SIGN_COMMAND` set it
signs), tags the commit `asset-workbench-v<version>`, and attaches
`build\SmidjaStudio-Setup-<version>.exe`, its `.sha256` and the sources of its GPL parts (*Licences*
above) to that tag's GitHub release
(CONTRIBUTING.md, *Releasing*). The app's update check reads the latest release (`ASSET_WORKBENCH_RELEASES` points it at another
feed): the tag's version after its last `v`, the notes, and the setup, which it refuses to start
without a `.sha256` that matches.

## Updating

Settings › updates downloads the setup into `<home>\updates\`, checks it, backs up the home's
databases, writes the setup's name into `updates\pending.txt` and stops the server; `desktop.main`
exits with 75. The window, seeing 75, starts that setup (only a plain `SmidjaStudio-Setup-*.exe`
name in `updates\`) with `/SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /relaunch=yes
/LOG=...` once it has gone (`internal/update`); the setup's `[Run]` entry checked by `Relaunching`
starts the app again. The setup is started by the window, not the server, because the server runs
inside the window's kill-on-close job and a setup started from there would die with it. A server
started without the window (`SMIDJA_LAUNCHER` unset) refuses to install, and so does one while another copy runs from the install folder: Restart
Manager cannot close a windowless pythonw, and a silent setup then aborts. If the setup gives up
anyway, it rolls back and starts the version still there (`DeinitializeSetup`), which says the
setup did not finish.

## Not covered

- macOS and Linux. The same shape (a standalone Python, the packages installed into it, the
  window, which Wails also builds there) would carry over, with python-build-standalone in place
  of the embeddable zip. What is particular to Windows already sits behind per-OS seams for it
  to fill ([ADR 0010](../../../docs/adr/0010-os-specific-code-behind-platforms.md)).
- Opening a folder on a running copy: `Smidja Studio.exe <folder>` opens the folder only when it
  starts the server; with one running it only shows the window.
