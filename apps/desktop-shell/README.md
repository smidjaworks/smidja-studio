# desktop-shell

`Smidja Studio.exe`, the installed app's window. A Go program on [Wails v3](https://v3.wails.io)
that starts the workbench's server, the bundled Python, and shows its page in a WebView2 window.
The page stays served by Python over HTTP: this only hosts it. Why it is built this way is
[ADR 0008](../../docs/adr/0008-desktop-window-wails-shell.md); what the user sees is the shell
spec's *Starting and quitting* (`docs/spec/sections/shell.md`).

It depends on no project's code, and nothing imports it. The installer
(`apps/asset-workbench/installer/build.ps1`) builds it into its stage.

## What it does

1. Keeps one copy per user (Wails' single-instance lock): a second start shows the first one's
   window.
2. Shows a splash (`splash.html`) and starts `runtime\pythonw.exe -m asset_workbench.desktop
   --shell --port N` from the folder it sits in, on a free port, with `SMIDJA_LAUNCHER=1`, inside a
   job object that kills the server with the window.
3. Asks `/health` until the server answers (90 s at most), then loads `http://127.0.0.1:N/`.
   A server that stops first, or never answers, is said in an error box naming
   `logs\desktop.log` in the home.
4. Hears the page (`lib/shell.ts`, `chrome.webview.postMessage`, from the server's own origin
   only): `open:<url>` opens an http(s) address in the user's browser, `unsaved:1` /
   `unsaved:0` say whether the page holds work only it has, and
   `theme:<dark|light>:<--bg-app>:<--bg-bar>:<--text-primary>:<--border-strong>` is the theme
   painted. The title bar takes the bar's colour, the text and the border (DWM; Windows 10 shows
   only dark or light), and the theme is kept in the home's `window-theme.json`, so the next
   start's splash and frame begin in it (plum dusk before any).
5. Closing the window or the tray's *Quit* quits. When the page holds unsaved work, or
   `GET /busy` names something running, it asks first (*Quit* or *Keep working*). It then posts
   `/quit` and waits up to 10 s for the server.
6. The server stopping by itself (the page's quit, a crash) ends the window too. Exit code 75 is
   the server asking for an update: once the window has gone, the setup `updates\pending.txt`
   names is started, quiet and told to start the app again (`internal/update`).

The tray: *Open Smidja Studio* (also a click on the icon), *Open in browser*, *Open data folder*,
*Quit*. `--no-browser`, which the start-at-sign-in shortcut passes, starts the window hidden in
the tray. Anything else on the command line (a workspace folder) goes on to the server.

WebView2 keeps its data in the home's `webview\`, which an uninstall leaves.

## Layout

| path               | holds                                                                 |
|--------------------|-----------------------------------------------------------------------|
| `main.go`          | the app and its window (Windows only)                                 |
| `shell.go`         | starting, watching and stopping the server; closing; the start error  |
| `tray.go`          | the tray icon and its menu                                            |
| `splash.html`      | what the window shows until the server answers                        |
| `internal/launch`  | the command line                                                      |
| `internal/sidecar` | the server's command line, the job object, `/health`, `/busy`, `/quit` |
| `internal/page`    | what the page posts, and from which origin it is heard                |
| `internal/look`    | the theme: read from the page, kept in the home, painted on the frame |
| `internal/update`  | the pending setup: which names it starts, and how                     |
| `internal/home`    | the home folder, as the server's `settings.home()` finds it           |
| `cmd/winres`       | writes the `.syso`: icon, version, manifest                           |

## Build and test

Needs Go (any host Go: the build is `GOARCH=amd64`, `CGO_ENABLED=0`).

```powershell
task shell:build                                  # Smidja Studio.exe here, version from the app's pyproject
task shell:attach -- http://127.0.0.1:8765        # the window on a server running from a checkout
task shell:test                                   # go test ./internal/...
```

`--attach <address>` shows a server that is already running (`uv run asset-workbench --port 8765`)
instead of starting the bundled one, and leaves it running on quit: the way to work on the window
from a checkout. The build passes `-tags production`, which turns WebView2's DevTools off.

The tests cover `internal/`, which is everything but the window. The Docker runner runs them on
Linux through `test.sh`. The window itself is checked by the installer's smoke test, which starts
the staged exe hidden, finds its server through `desktop.lock` and quits it through `/quit`.
