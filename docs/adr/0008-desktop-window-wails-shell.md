# ADR 0008: the installed app is a window, a Wails shell over the Python server

- **Status:** accepted (2026-12-03), amended (2026-12-19: a window per game,
  [ADR 0009](0009-a-window-per-game.md); 2026-12-20: the window builds on Linux too, its per-system parts in
  files of their own, [ADR 0010](0010-os-specific-code-behind-platforms.md))
- **Deciders:** ppincak
- **Touches:** `apps/desktop-shell` (new: Go, Wails v3), `apps/asset-workbench` (`desktop.py`
  `--shell --port`, `features/core/routes/busy.py` new, the page's `lib/shell.ts` new and
  `app.tsx`), `apps/asset-workbench/installer` (`build.ps1` builds the window in place of the zig
  launcher, `launcher/` removed, `asset-workbench.iss` checks for WebView2), `schemas/workbench-api`
  (`GET /busy`)
- **Related:** `docs/spec/sections/shell.md` (starting and quitting), `installer/README.md`,
  the tag `before-wails` (the last commit with the browser and the C launcher)

## Context

Installed, Smidja Studio was a tray icon: `Smidja Studio.exe`, a small C launcher built with zig,
started the bundled Python on `asset_workbench.desktop`, which served the page and opened it in
the user's browser. The page lived in a browser tab among others, with the browser's chrome,
extensions and shortcuts around it, and closing the tab left the server running. ComfyUI and
InvokeAI went the same way, web app first and a desktop window later.

A rewrite of the server in Go was ruled out on 2026-10-24: the pixel work is numpy, Pillow and
PyAV already, and the slow parts are ComfyUI and the model.

## Decision

`Smidja Studio.exe` is a Wails v3 program (`apps/desktop-shell`) that hosts the page in a WebView2
window, with the Python server as its sidecar:

- It starts `runtime\pythonw.exe -m asset_workbench.desktop --shell --port N` on a free port, in a
  job object that kills it with the window, shows a splash, and loads `http://127.0.0.1:N/` into
  the window once `/health` answers. With `--shell` the server shows no tray and opens no browser.
- The page stays served by Python over plain HTTP. No Wails asset server proxies it: WebView2's
  resource interception holds a response until it is whole, which `/sync/stream`'s server-sent
  events never are. No Go bindings either: Wails injects its runtime into its own pages only.
- The page talks to the window with `chrome.webview.postMessage` (`lib/shell.ts`), plain strings
  that Wails hands to `RawMessageHandler`, from the server's own origin only: `open:<url>` for a
  link meant for a new window (it opens in the user's browser), `unsaved:1` / `unsaved:0`, and
  `theme:<dark|light>:<app>:<bar>:<text>:<border>`, the theme painted: the title bar takes its
  colours through DWM (caption, text and border colours need Windows 11; Windows 10 gets only dark
  or light), and the last one is kept in the home's `window-theme.json` so the splash and the
  frame start in it.
- The window is frameless since 2026-12-04 (desktop look, T5): the page's title bar is the
  caption, and the page posts `window:minimise|maximise|close|drag|resize:<edge>`, heard as the
  other messages are; Go starts Windows' own move or size loop (`WM_NCLBUTTONDOWN` with the
  hit-test code). Wails' own drag (`--wails-draggable`) needs its runtime, which the served page
  does not have, and snap layouts would need composition hosting, which drops OS file drops.
- Closing the window hides it into the tray (2026-12-04, as Docker Desktop does): the server and
  its renders go on, a click on the tray icon brings the window back. Before the page shows (the
  splash, a failed start) closing quits. The tray's *Quit* quits; when the page says it holds
  unsaved work, or `GET /busy` says a render, job or refine loop runs, the window comes back and asks first (a native question, *Quit* or
  *Keep working*). It then posts `/quit` and waits for the server.
- The tray keeps *Open Smidja Studio*, *Open in browser*, *Open data folder* and *Quit*. Wails'
  single-instance lock keeps one copy: a second start shows the first one's window.
  `--no-browser` (the start-at-sign-in shortcut) starts it hidden in the tray.
- The update handoff is the launcher's, ported: the server exits with 75 and names the setup in
  `updates\pending.txt`, and the window starts that setup once it has quit.

## What the spike found (2026-12-03)

A Wails v3.1.0 window pointed at a running server: the page renders, `/sync/stream` keeps the
board live, the clipboard writes, and a blob download saves to Downloads through WebView2's own
download bubble. A `target="_blank"` link opens a bare WebView2 popup unless the page sends it out.
`ExecJS` never runs on a page Wails did not serve, since it waits for Wails' runtime to say it is
ready, so the page has to post the links itself. The page's `beforeunload` is not asked on a window
close. Navigating to `about:blank` on close does show WebView2's *Leave site?*, but the navigation
that follows *Leave* is not reported back, so the window cannot know when to quit. Hence the page
reports its unsaved work instead.

(2026-12-17: the window does answer one message. `pick:<json>` asks for a folder or a file in
Windows' own window, and the path goes back as a `smidja:picked` event through `ExecJS`. The window
says Wails' `wails:runtime:ready` in the page's place first, once, since the page never will;
`pick.go`.)

## How it fits

- The server is the same program from a checkout and installed. `asset-workbench` and
  `asset-workbench-desktop` still serve to a browser, and `task shell:attach -- <address>` shows
  a checkout's server in the window. (2026-12-08: `asset-workbench-desktop`, the tray-and-browser
  mode, is gone; `task run` serves a checkout in the window.)
- `desktop-shell` depends on no project's code, like `workbench-mcp`. Its tests are the packages
  under `internal/`, run by the Docker runner on Linux through `test.sh`. The window itself
  (`main.go`, `shell.go`, `tray.go`) builds on Windows only and is checked by the installer's smoke
  test, which starts the exe hidden and quits it through its server. (2026-12-17: and by
  `task shell:check`, inside Windows Sandbox.)
- WebView2 keeps its data under the home (`webview\`), which an uninstall leaves, as it leaves the
  rest of the home.

## Costs

- The setup needs the Edge WebView2 Runtime. Windows 11 has it, and Windows 10 gets it with its
  updates. Where it is missing the setup stops and points at Microsoft's download.
- The window's own words (the tray, the quit question, the start error) are English only; the
  page's language is the page's.
- Go replaces zig in the build, and the exe grows from a few kilobytes to about 12 MB.
- The exe is unsigned like the rest, and a new unsigned exe may be flagged by antivirus.
- Work only the page holds counts if the page reported it in time. It reports on the user's own
  input at once and every second besides.
