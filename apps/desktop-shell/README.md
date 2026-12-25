# desktop-shell

`Smidja Studio.exe`, the installed app's windows. A Go program on [Wails v3](https://v3.wails.io)
that starts the workbench's server, the bundled Python, and shows its page in WebView2 windows: a
window per game and the games window ([ADR 0009](../../docs/adr/0009-a-window-per-game.md)).
The page stays served by Python over HTTP: this only hosts it. Why it is built this way is
[ADR 0008](../../docs/adr/0008-desktop-window-wails-shell.md); what the user sees is the shell
spec's *Starting and quitting* (`docs/spec/sections/shell.md`).

It depends on no project's code, and nothing imports it. The installer
(`apps/asset-workbench/installer/build.ps1`) builds it into its stage.

## What it does

1. Keeps one copy per user (Wails' single-instance lock): a second start shows the window last
   in front, or the Godot project it names (below). Each start writes where the program is to the
   home's `desktop-app.json`, `{"exe", "version"}` (`internal/appfile`).
2. Shows a splash (`splash.html`) and starts `runtime\pythonw.exe -m asset_workbench.desktop
   --shell --port N` from the folder it sits in, on a free port, with `SMIDJA_LAUNCHER=1`, inside a
   job object that kills the server with the window.
3. Asks `/health` until the server answers (90 s at most), then loads `http://127.0.0.1:N/`, the
   games page, in the first window.
   A server that stops first, or never answers, is said in the window itself (`failed.html`, in
   the kept theme like the splash): *Smidja Studio could not start*, what went wrong, the last
   16 lines of `logs\desktop.log` in the home (the error alone when there is none), the log's
   path, and *open the log* (selected in Explorer), *copy details* (the error, the versions of
   the app, Windows and WebView2, and the log's tail), *quit* and *try again* (the splash, and
   the server started afresh). Its buttons post `failed:log`, `failed:copy`, `failed:quit` and
   `failed:retry`, heard only while that page shows and only from it: both the sender and the
   window's top document have to be `about:blank`, which WebView2 names a page shown from a
   string, never the server's page or a frame in it.
4. Hears the page (`lib/shell.ts`, `chrome.webview.postMessage`, from the server's own origin
   only): `open:<url>` opens an http(s) address in the user's browser (a new-window link, or any
   link to another site), `unsaved:1` /
   `unsaved:0` say whether the page holds work only it has, and
   `theme:<dark|light>:<--bg-app>:<--bg-bar>:<--text-primary>:<--border-strong>` is the theme
   painted. The window's border takes the theme's colour (DWM; Windows 10 shows only dark or
   light), and the theme is kept in the home's `window-theme.json`, so the next
   start's splash and frame begin in it (plum dusk before any). `pick:<json>` (an id, a title, where
   to start, and the endings a file may have; none means a folder) shows Windows' own file window
   over the page, and the path goes back as a `smidja:picked` event on it, empty when cancelled
   (`pick.go`). Every message is heard for the window that sent it (its unsaved work, its file
   window, its caption, below); a theme paints every window.
   `game:open:<id>` shows that game's window, or makes one at `/games/<id>/`; `game:here:<id>` loads
   the game in the window that sent it (when another window shows that game, that window shows
   instead); `game:games` shows the games window: the one there is, the first window back as it,
   or a new one (`window.go`); `game:shows:<id>` says the page moved to another game by itself (a
   folder opened in it; no id for the games page), so the window is found by the game it shows. Which window shows which game is `internal/windows`; the games shown
   in a window are kept in the home's `windows.json`, where workbench-mcp reads which game to relay
   to; written afresh once the server answers, and only by the window whose server `desktop.lock`
   names (or when it names none), so `task run` beside the installed app leaves that one's alone.
5. A window is frameless (`Frameless: true`): Windows keeps its border, shadow, rounded corners,
   Aero snap and Win+arrows, and the page's title bar is the caption. The page posts
   `window:minimise`, `window:maximise` (which restores a maximised window), `window:close` (the
   window's own close, which hides it, 6), `window:drag` once a press on the caption
   moves, and `window:resize:<n|ne|e|se|s|sw|w|nw>` from its rim (`lib/window_frame.ts`), heard from
   the server's origin only, as 4's. A drag or resize lets go of the view's pointer capture and
   posts `WM_NCLBUTTONDOWN` with the caption's or edge's hit-test code at the cursor
   (`internal/frame`), on the window's thread, so Windows runs its own move and size loop. The
   splash and the failed page have a caption strip of their own (`window:drag`, `window:minimise`,
   `window:close`, from `about:blank` there). Windows 11's snap layouts on hovering maximise are
   not offered: Windows shows them only for a non-client `HTMAXBUTTON`, which Wails reaches only
   with `WebView2CompositionHosting`, and its composition path in 3.1.0 does not forward OS file
   drops, which the board, layers and import into assets take.
6. Once the page shows, closing a game's window asks first when its page holds unsaved work
   (*Close* or *Keep working*), then the window goes and, when no other window shows its game,
   `POST /projects/close` lets the game go (the server keeps a game whose renders or recipes run).
   After the last game's window the games window shows; while `GET /busy` names something running
   every window hides into the tray instead (no taskbar button; the server and its renders go on;
   a click on the icon or *Open Smidja Studio* brings back the window last in front). Closing the
   games window with no game open quits, or hides into the tray while something runs. The first
   window is never destroyed: closed, it hides on `about:blank` and comes back as the games window.
   On the splash or a failed start closing quits. The tray's *Quit* quits: when a page holds
   unsaved work, or `GET /busy` names something running or is not answered in 3 s by a server that
   is there, the window in front comes back and asks first (*Quit* or *Keep working*). Closing the
   last window takes no answer for something running too, and hides into the tray. It then posts `/quit` and waits up to 10 s for the server.
7. A window opens where its game's window last was: its normal rectangle and whether it was
   maximised are kept by game (the games window's apart) in the home's `window-places.json` when it
   closes, is hidden into the tray or quits (Windows' `GetWindowPlacement`, physical pixels); the one
   window's `window-place.json` of before is read for a window with no place of its own. A window is
   created hidden, put there once its first page (the splash, or its game's) has loaded (3 s at
   most), then shown, maximised if it was; started hidden at sign-in, its first show does that. A place whose title bar's top (inset 48 px from the corners) is on no screen now, as
   on an unplugged monitor, is not used: Windows centres the window as on a first start
   (`internal/placement`, `place.go`).
8. The server stopping by itself (the page's quit, a crash) ends the window too. Exit code 75 is
   the server asking for an update: once the window has gone, the setup `updates\pending.txt`
   names is started, quiet and told to start the app again (`internal/update`).

The tray: *Open Smidja Studio* (also a click on the icon), then what runs in words (a line never
clicked: *rendering 3 of 12 · fox girl run*, *render line paused · 2 renders left*, *a refine loop
is running*, *nothing running*), *Pause the render line* or *Resume the render line* while the
line of the game in front has renders left, *Open in browser* (the page of the window in front),
*Open data folder*, *Quit*. The icon wears
a dot in its corner: green while something runs, amber while the render line is paused with
renders left, a prompt is held or ComfyUI is not answering, red when a render failed since the
window was last looked at (opening or focusing it clears it) or the server could not start; no
dot when nothing runs. A server that leaves `GET /health` unanswered 10 times in a row (about a
minute) though it runs, hung, is said in red, *the server does not answer*, with *Restart the
server* where the window started it: the server is killed, the splash shows, and a new one starts
on a new port (`traystate.Silence`). The tray asks `GET /busy` and `GET /renders` every 3 s while the server
is up (`internal/traystate` reads them, `internal/trayicon` draws the dots from `icon.ico`);
pause and resume are the page's own `POST /renders/pause` and `/renders/resume`. The render
line is the game's of the window in front (`/games/<id>/renders`; none while the games window
is in front, the server keeping no open game); other games' work is said only in `/busy`'s words. `--no-browser`, which the start-at-sign-in shortcut passes, starts the window hidden in
the tray. Anything else on the command line (a workspace folder) goes on to the server.

`--open <folder> --find <res:// path>`, in either order and `--find` left out at will, shows the
game of a Godot project: what the Godot addon starts the program with, whether or not it runs
already (`open.go`). The game's window shows, or, when it has none, the games window becomes it
(unless that holds unsaved work), or a new one is made, at `/games/<id>/#/game?tab=godot&find=<path>`.
A page that runs is told its new hash by script, never loaded again, so what it has not saved
stays, and hears `hashchange` for the same file asked twice too. The game is found by
`GET /projects/godot/link`; a folder not listed is listed (`POST /projects/add`) when it holds
`project.godot`, its `.gitignore` left alone since nobody was asked; for any other folder the window
last in front shows. Before the server answers, the ask waits for it. The two are read strictly
(`internal/launch`): a `--find` that is not `res://…` is dropped, neither reaches the server, and
the only address made of them is the server's own.

The server's output goes to the home's `logs\desktop.log`; past 1 MB a start begins it afresh
and keeps the last one as `desktop.log.1`. The window's own crash (a panic in any goroutine) is
written to `logs\desktop-shell-crash.log` (`debug.SetCrashOutput`): a windowsgui exe has no
console.

WebView2 keeps its data in the home's `webview\`, which an uninstall leaves. Its browser keys
(F5, Ctrl+R, Ctrl+P, Ctrl+F, zoom, back), its status bar and swipes are off (Wails 3.1 sets them),
and a crashed renderer or browser process is reloaded or rebuilt by Wails, a few tries at most.
Its right-click menu and stray file drops are the page's to refuse (`lib/window_guards.ts`).

## Layout

| path                 | holds                                                                                           |
|----------------------|-------------------------------------------------------------------------------------------------|
| `main.go`            | the app and its first window                                                                    |
| `window.go`          | a window per game and the games window: making, showing, closing them, the game messages        |
| `window_windows.go`  | what a window asks of Wails on Windows: WebView2's data, DevTools port, title bar theme         |
| `window_linux.go`    | the same on Linux: the app's id, WebKitGTK's version, the window as `placement` asks it          |
| `shell.go`           | starting, watching and stopping the server; closing                                             |
| `build_dev.go`       | the dev build's keys and single-instance id; `build_production.go` the release's                |
| `failed.go`          | a start that failed: its page, its buttons, trying again                                        |
| `place.go`           | putting the window where it last was, keeping where it is                                       |
| `pick.go`            | the system's own file window, and telling the page something                                    |
| `open.go`            | a Godot project's game shown from outside: `--open`, `--find`, a second start                   |
| `tray.go`            | the tray icon, its menu, and asking the server what runs                                        |
| `splash.html`        | what the window shows until the server answers                                                  |
| `failed.html`        | what the window shows when the server could not start                                           |
| `internal/appfile`   | `desktop-app.json`: where the program is, for the Godot addon                                   |
| `internal/godot`     | a Godot project's folder, and the page's place that finds a file of it                          |
| `internal/launch`    | the command line                                                                                |
| `internal/sidecar`   | the server's command line, the job object, its log, `/health`, `/busy`, `/renders`, `/quit`     |
| `internal/page`      | what the page posts (the game messages too), and from which origin it is heard (`origin_*.go`)  |
| `internal/frame`     | the caption's asks (`window:*`) and starting the system's own move or size                      |
| `internal/answer`    | the button pressed in a system dialog ("Quit?"), as each system reports it                      |
| `internal/pick`      | a folder or file the page asks for, and the script that answers it                              |
| `internal/placement` | each window's place, by game: kept in the home, read back, whether it is on a screen now        |
| `internal/windows`   | which window shows which game, what follows a close, and `windows.json` for workbench-mcp       |
| `internal/look`      | the theme: read from the page, kept in the home, painted on the frame                           |
| `internal/failure`   | the failed start's report: the log's tail, its details, its page                                |
| `internal/traystate` | what the tray says: `/busy`, the render line and a silent server read as tone and words         |
| `internal/trayicon`  | the tray icon with a coloured dot, drawn from the app's `.ico` (one PNG off Windows)            |
| `internal/update`    | the pending setup: which names it starts, and how                                               |
| `internal/home`      | the home folder, as the server's `settings.home()` finds it                                     |
| `internal/desktop`   | the system outside the window: a folder opened, a file revealed, menu words, the Python, a tray |
| `linux/`             | the `.desktop` file and hicolor icons a Linux package installs                                  |
| `cmd/winres`         | writes the `.syso`: icon, version, manifest                                                     |

## Build and test

On Windows, needs Go alone (any host Go: the build is `GOARCH=amd64`, `CGO_ENABLED=0`). On Linux the
window is GTK's, reached through C: `gcc`, `pkg-config` and the headers of GTK 4 (4.14 or newer) and
WebKitGTK 6.0 (`libgtk-4-dev libwebkitgtk-6.0-dev` on Debian and Ubuntu). The first build there takes
some minutes. The tasks are the same on both.

```powershell
task shell:build                                  # Smidja Studio.exe here (smidja-studio on Linux), version from the app's pyproject (also -X main.version)
task run                                          # from the root: the checkout's server on a free port, in the dev window
task shell:build:dev                              # "Smidja Studio (dev).exe" (smidja-studio-dev): F12 opens DevTools, F5 and Ctrl+R reload
task shell:attach -- http://127.0.0.1:8765        # the window on a server running from a checkout
task shell:test                                   # go test ./internal/...
task shell:check                                  # the window itself, in Windows Sandbox (on Linux, as below)
task shell:check:linux                            # the Linux window, in Docker, from any system
```

`--attach <address>` shows a server that is already running (`uv run asset-workbench --port 8765`)
instead of starting the bundled one, and leaves it running on quit: the way to work on the window
from a checkout. The build passes `-tags production`, which turns WebView2's DevTools off. The development build
(`build:dev`, no tag) keeps them and binds F12 to them and F5 and Ctrl+R to a reload
(`build_dev.go`), since Wails turns the browser's own keys off: the window to work on the page in.
Its single-instance id is its own, so it runs beside an installed Smidja Studio.
`SMIDJA_DEVTOOLS_PORT=<port>` in the window's environment opens WebView2's DevTools port all the
same (`window_windows.go` `devtools`): the guide's recorder (`demo-record`'s `--window`) drives the page over
it. Nobody else sets it, so a person's window has none.

The tests cover `internal/`, which is everything but the window. The Docker runner runs them on
Linux through `test.sh`, which also vets the whole window for Windows and for Linux. The installer's smoke test starts the staged exe hidden, finds its server
through `desktop.lock` and quits it through `/quit`.

### Per-OS files

What the window asks of the operating system sits only in files of its own, with the same functions
in each, chosen when built. `x_windows.go` is Windows' adapter. Where Linux has its own way, it is in
`x_linux.go`, and `x_other.go` (`//go:build !windows && !linux`) stands in elsewhere, so the window
still builds on macOS: `window_*.go` (Wails' options, the page-loaded event, the webview's version,
the window as `placement` asks it), `internal/desktop` (the file manager, menu words, a file window's
filter, the bundled Python, the tray) and `internal/placement`. Where Linux and macOS answer alike,
`x_other.go` (`//go:build !windows`) is both: `internal/home`, `internal/frame`, `internal/look`,
`internal/update`, `internal/page` (`origin_*`), `internal/answer`, `internal/trayicon` (`system_*`)
and `internal/sidecar` (`job_*`; `deathsig_linux.go` is Linux's part of it).

`placement`, `look` and `frame` take the window as a small `Window` interface of what they need of it
there (its HWND on Windows, its bounds on Linux), never an HWND from their caller. Everything else is
plain Go, and the main package and every internal one build for every system:
`GOOS=linux CGO_ENABLED=0 go vet -tags purego ./...` (Wails' cgo-free backend; without cgo or that
tag its Linux build stops by design).

### Linux

Built and checked in a container (*Checking the window*), not yet packaged nor updated. What differs
there:

- **Messages.** WebKitGTK names no frame: Wails fills only `OriginInfo.Origin`, the address the
  window shows, so `page.Sources` takes it as both the sender and the top. The page posts through
  `webkit.messageHandlers.external` from its top document only (`lib/window_host.ts`; Wails'
  injected guard keeps child frames off `wails:` messages, but a same-origin child frame could
  still reach the top's handler). The shell's own pages are loaded by Wails as `wails://`
  (`webkit_web_view_load_alternate_html`), not `about:blank`. `splash.html` and `failed.html`
  find their host as the page does (`post()`).
- **Drag and resize** go through Wails' own `HandleMessage("wails:drag")` and
  `"wails:resize:<edge>-resize"`, which start GTK's move or resize from the press it last saw
  (`internal/frame`, which takes the window, not an HWND).
- **"Quit?"**: Wails' `MessageDialog.Show` returns at once on Linux and its button answers later
  from another goroutine; the buttons answer on a channel (`internal/answer`). Escape or closing
  the dialog answers its cancel button.
- **The server** starts in a process group of its own with `Pdeathsig: SIGKILL`, from a goroutine
  that keeps its OS thread for the life of the process (the signal follows the thread). A restart
  or a failed start ends the group (SIGTERM, SIGKILL after 5 s, `sidecar.Stop`); quitting kills
  what is left of it (`sidecar.EndAll`), as Windows' job does. Editors the server opens start a
  session of their own and live on. A killed window takes Python with it, not what Python started.
- **The tray** is a StatusNotifierItem (Wails), given one PNG (`trayicon.System`). Closing hides
  into it only while `org.kde.StatusNotifierWatcher` has an owner on the session bus
  (`desktop.HasTray`); without one (GNOME with no AppIndicator extension) closing quits, asking
  first, and `--no-browser` shows the window all the same.
- **Names.** `LinuxOptions{ApplicationID, ProgramName}` are `studio.smidja.Studio`
  (`studio.smidja.Studio.Dev` in the development build), which is GTK's application id, the
  Wayland app_id and WM_CLASS; it differs from `uniqueID`, the single-instance lock's bus name.
  `linux/studio.smidja.Studio.desktop` and `linux/icons/hicolor/<size>/apps/` (the `.ico`'s PNGs
  and the SVG) are what a package installs under `share/applications` and `share/icons`; GTK4
  takes the window's and the dock's icon from them, not from bytes. Its `Exec` names
  `smidja-studio`, which packaging decides (later).
- **The window's place.** GTK gives a hidden window no position, so the size is given before it shows
  and the position after (`placement.Put`, `Shown`). X11 has both; on Wayland a program is told no
  position and may ask for none, so the size and whether it was maximised come back and the
  compositor places it. A maximised window does not say what it goes back to: the size from before is
  kept.
- **Files.** A file is shown selected through `org.freedesktop.FileManager1` (Nautilus, Dolphin, Nemo,
  Thunar), its folder through `xdg-open` where nothing answers. A file window's filter names each
  ending in lower and upper case, since GTK tells them apart; `"*"` is any file, for a program.
- **Signals.** SIGTERM, SIGINT and SIGHUP (a logout, a kill, Ctrl+C) stop the server and quit,
  asking nothing (`endSignals`; none on Windows).
- **Titles.** Wails gives a frameless window none on Linux, and GTK then shows the application id;
  `title_linux.go` sets it (the one cgo file of ours, left out of the `purego` vet).
- **Downloads** (`<a download>`, `saveBlob`) are WebKit's own: into the desktop's Downloads folder.
- **The splash.** A page loaded before the splash has finished loading is lost under it, which a
  server that answers at once would do: the window waits for the splash first (`splashLoaded`).
- **Not there:** a DevTools port; WebKit's inspector answers on
  `WEBKIT_INSPECTOR_HTTP_SERVER=127.0.0.1:<port>` in the development build.

### Checking the window

`task shell:check` (`scripts/window-check.py`) checks the window as a person meets it, Windows' own
dialogs included, inside Windows Sandbox: a throwaway Windows with its own desktop, keyboard and
mouse, so nothing lands on the desktop someone is working on. Never drive the window there. The
sandbox's own window opens once, and stays open (not minimised) while it runs, about a minute.

It builds the window of this checkout and shares, read only, the code, its `.venv`, Python and the
WebView2 runtime; there is no network. The steps are `livecheck/checks.ps1`, what they are made of
`livecheck/screen.ps1` (controls by their accessible names, through UI Automation). What a page would post (a game's window to open, a window to close) is said in that page over
the window's DevTools port (`Invoke-InPage`), since the page has no button for it yet. The results are
under `build/livecheck/<time>/out`: `steps.log`, a picture per step, what was on the screen at a
failure, the logs. `-- --keep` leaves the sandbox open at the end. Windows runs one sandbox at a
time, so it waits for another program's, and stops when that stays open.

`task shell:check:linux` (`scripts/window-check-linux.py`), from any system with Docker, does the same
for Linux: it builds the window in a container (`docker/window/Dockerfile`: the test runner's image with
GTK, WebKitGTK and Xvfb) and runs `livecheck/linux/checks.py` on a virtual X11 display, with the mouse
and keyboard of `xdotool` and the page read through WebKit's inspector (`inspector.py`). The window
starts its own server there, as an installed one does. The image takes some 5 GB and the first build
some minutes; it waits its turn with the test runs. The results are under
`build/livecheck/linux-<time>`. Wayland, a tray and a portal's file window stay a hand check.
