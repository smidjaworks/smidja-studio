# Linux support: what is left (audit 2026-12-20)

Four read-only audits after the OS seams landed ([ADR 0010](../adr/0010-os-specific-code-behind-platforms.md)):
the server and libs, the tools and export adapters, the page, and the Go projects (Wails v3.1.0
read from its source, nothing run on Linux yet). The suite already passes in the Linux container;
this is what it does not catch. Each item says where the fix goes: a **seam** (`platforms/`, a
`_windows.go`/`_other.go` pair, `lib/window_host.ts`) or **shared** code that is wrong on any
case-sensitive, `/`-only system. Take an item out when it is built.

## 1. The window does not work at all on Linux (desktop-shell, page)

| # | What | Where | Fix | Goes in |
|---|---|---|---|---|
| W1 | Every page message is dropped. On Linux Wails fills only `OriginInfo.Origin` (the full URL); `TopOrigin` is empty, so `page.Heard`/`page.Frame` (`fromServer(topOrigin)`) refuse all. The own pages load from `wails://`, not `about:blank`. | `internal/page/page.go:60,100,118,130`; wails `linux_cgo.go:1694-1713` | An OS adapter turning `OriginInfo` into (sender, top); on Linux top = Origin. The own-page origin per OS. | seam (Go) |
| W2 | The page cannot post. Only `chrome.webview` is known; `splash.html` and `failed.html` call it directly. | `lib/window_host.ts`, `splash.html:25-27`, `failed.html:43-56` | A WebKit finder: `window.webkit.messageHandlers.external`, answering only when `window === window.top` (WebKitGTK gives no frame info). The two own pages through the same finder. | seam (page) |
| W3 | Drag and resize do nothing (`start_other.go` is a no-op; the seam takes an `hwnd`). | `internal/frame` | Wails does it: `HandleMessage("wails:drag")`, `"wails:resize:<edge>-resize"`. Change the seam to take the window. Check on GNOME Wayland: the page's drag threshold uses `screenX` and posts after a mousemove, maybe too late. | seam (Go) + `lib/window_frame.ts` |
| W4 | "Quit?" never quits: `MessageDialog.Show` returns at once on Linux (GTK dispatch on a goroutine), so `confirmQuit` is always false. | `shell.go:302-311` | Wait on a channel the buttons answer. | shared (Go) |
| W5 | The server outlives the window (no job objects). `Process.Kill` reaches Python only. | `internal/sidecar/job_other.go`, `shell.go:314-342`, `failed.go:32` | `SysProcAttr{Setpgid, Pdeathsig: SIGKILL}` from a thread-locked goroutine (or the server watching its parent); stop = kill the group (`-pid`) TERM then KILL. | seam (Go) |
| W6 | Close hides into a tray GNOME does not have: the window is lost. | `shell.go:265-270`, wails `systray_linux.go` | Ask the session bus for `org.kde.StatusNotifierWatcher`; none: close quits (asking first). | seam (Go) |
| W7 | Tray icon must be PNG on Linux (`icon.ico` and the dotted `.ico` today). GTK4 ignores icon bytes: the icon comes from a `.desktop` file. | `tray.go:47-49`, `trayicon` | PNG through `trayicon.PNG`; `LinuxOptions{ApplicationID, ProgramName}`; ship `.desktop` + hicolor PNGs. | seam (Go) + packaging |
| W8 | Signals: a logout or `kill` ends the window with no `/quit`, no kept place. | `main.go` | `signal.Notify(SIGTERM, SIGINT, SIGHUP)` → stop server + quit. workbench-mcp `main.go:41` catches only `os.Interrupt`: add SIGTERM. | shared (Go) |
| W9 | `window.open` (lightbox, pipeline) and `<a download>` rely on the host handling new windows and downloads, which WebView2 does. | `shared/lightbox_tools.tsx:56`, `stages/pipeline.tsx:123`, `lib/download.ts:5-13` | Route `window.open` through `openInBrowser` (`open:`); the Linux window handles WebKit's download signal. | shared (page) + seam (Go) |

## 2. Wrong on Linux (shared code, any case-sensitive system)

| # | What | Where | Fix |
|---|---|---|---|
| L1 | Renaming set `Hero` → `hero` skips the "outputs already there" check; `old.rename(new)` then overwrites `sheets/hero.*`, or fails halfway after the set moved. | `services/set_admin.py:369,381` | `samefile` as `frameset.py:447` does. |
| L2 | Stale outputs survive when names differ only by case (`casefold`). | `sprite_workbench/outputs.py:28-31`, `work.py:193-194` | Compare exact names on a case-sensitive system (ask the folder, not the OS: `os.path.normcase` or a probe). |
| L3 | No built-in editor is ever found: every `exe` is a Windows name; `.endswith(".exe")` tests. | `features/core/editors.py:142-210,384,427` | An `exe` per OS in `EditorSpec`; `platforms` gives the roots (Flatpak, `~/.local/bin`, `/opt`, Steam `~/.steam/steam/steamapps/common`, AppImages) and `is_program` = executable bit. |
| L4 | `editors.yaml`'s `search_dirs` expand `%VAR%` only: `~/Applications`, `$HOME/bin` are taken literally. | `editors.py:345-346,409` | `expanduser` + `expandvars` too. |
| L5 | The program picker shows only `*.exe`; the server refuses a non-`.exe` with "(.exe)". | `shared/folder_browser.tsx:34`, `editors.py` `editor.not_a_program` | The page asks the server which kind a program is (an `executable` kind, no extension); the words per OS. Schema change. |
| L6 | Exports into a game folder whose `assets/` is a symlink are held as "outside the folder" (`resolve()` before the containment check). | `workbench_export/names.py:61-63` | Check containment on the lexical path (normpath), resolve only to refuse `..` escapes. |
| L7 | `glob("*.png")`, `glob("*.json")` miss `.PNG`, `.JSON`. | `services/sheets.py:195`, `comfy_service.py:539,725` | `iterdir()` + `suffix.lower()`. |
| L8 | The page compares folders lowercased with `\`→`/`: two games differing in case count as one. | `stages/assets/assets_model.ts:73-77`, `shared/godot_model.ts:75-81` | Compare as the server sends them (or ask the server). |
| L9 | Pasted `file:///home/...` and typed `~/games` are not turned into paths everywhere; `strip()` breaks names ending in a space. | `folder_browser.tsx:66-69`; server routes | One server-side "typed path" reader. |
| L10 | GTK file filters are case-sensitive: `CLIP.MP4` hidden. | `internal/pick/pick.go:57` | Add upper-case forms. |
| L11 | Nine of ten `tools/*/examples/run.sh` are mode 644 in git. | tools | `git update-index --chmod=+x`. |
| L12 | Clipboard image copy awaits before `clipboard.write`: WebKit refuses (no user gesture left). | `stages/build/edit/frame_menu_acts.ts:113-116` | Pass a Promise of the blob to `ClipboardItem`. |

## 3. A home or game folder moved between Windows and Linux

Built: paths are kept by `stored_paths.py` (relative inside their root,
else absolute with `/`; a drive or POSIX path is absolute on every system, so one of another system
reads as missing, never joined under a folder): the library's `file` and `manifest_file`
(`LibraryRepository`), `sources.json`, `projects.json`, the frame-set `folder`, `images.json`, a
set manifest's `source.path`, and sprite-workbench's library sheet `source.dir`. Old values still
read; the next write stores the new form. Left:

- `is_foreign_absolute` exists but nothing tells the person yet ("this was made on another system");
  the "where is this now?" repair is being designed.
- Still native: lineage keys and `prompt_outputs.project_of` (a key, another change), the library's
  `project_path` and `provenance.project_path` (matched as `str(folder.resolve())` in SQL and in
  ~15 places: a key, goes with lineage's), `closed_projects.json`, a folder setting
  (`settings_registry.folder`) and an export's target folder (this machine's own places).
- `services/godot_move.py:161-180` already rewrites path prefixes in JSON and every SQLite text
  column: a "this game moved" repair could reuse it.
- Names that differ only by case (`Hero`, `hero` sets; sheets; animations) collide on Windows:
  refuse them on every system. One shared portable-name function (device names, trailing dot or
  space, control characters, 255 bytes): today `frameset.clean_name` is strict, while
  `sprite_workbench/animate.py:92`, `services/saves.py:42`, `sprite_workbench/services/saves.py:30`
  and `board.py:151` each do less.
- Tools: manifests carry `str()` paths (backslashes, absolute): `frame-picker/pick.py:461,471`,
  `frame-extractor/extract.py:173`, `contact-sheet/sheet.py:279,284`, `comfy-batch/batch.py:392`,
  `cli.py:274`; cross-drive fallbacks `sprite-packer/paths.py:18`, `animation-builder/animate.py:274`.
  `as_posix()` and relative to the manifest. `tools/contact-sheet/examples/result/exported.json`
  holds a `J:\\...` path today.
- Tools write text with `write_text` and no `newline=` (CRLF on Windows, LF on Linux), including
  the engine exports `sprite-packer/engines.py:82`: `newline="\n"` everywhere, as the goldens are LF.
- Sort ties: `natural_key` lowercases; `Walk_1.png` and `walk_1.png` tie and fall back to
  `iterdir()` order (ext4 hash order). Break ties on the exact name. `prompt-forge/forges.py:211`
  sorts `Path`s (case-insensitive on Windows only): sort by name.
- Sidecars found by exact name (`anchors.json`, the atlas json): fine, but say the name.

## 4. Degrades in a WebKitGTK window

- `ImageDecoder` is missing: animations fall back to `<img>` (no frame sync, onion skin, opaque
  box) in the lineup, reel, scene player, sides (`shared/anim_decode.ts`). Handled, but a decoder
  through the server (frames as a strip) would restore it.
- Media plays through GStreamer: H.264 needs gst-libav/openh264 (not default on Fedora,
  openSUSE), VP9/Matroska plugins-good. The package depends on them; the about page says what
  plays.
- CSS: `field-sizing: content` (`style.css:2773`), `scrollbar-width: none` (`style.css:617`) only
  in recent WebKit. `--font-ui` falls back (widths change). `getCoalescedEvents` guarded.
- Paste and drop from GTK apps may give no `File`; fullscreen needs the window to allow it;
  `window_frame.ts:30` maximised by `outerWidth` vs `screen.avail*` is unreliable on Wayland.
- Window placement: on Wayland only size and maximised can be kept; on X11 all of it. Through
  Wails' `Bounds`/`SetBounds`, not `hwnd`.
- WebView GPU policy defaults to Never on Linux: `OnDemand` for the canvases.
- No DevTools port on WebKitGTK: `SMIDJA_DEVTOOLS_PORT` and demo-record `--window` stay Windows.

## 5. Words, behaviour per OS

- "show in Explorer" (`shared/lightbox_metadata.tsx:48`, `stages/assets/assets_pane.tsx:97`, cs
  `gallery.js:352`) → "show in folder". "the Windows setup", "WebView2 ({browser})" (about,
  updates; cs `updates.js`), ".exe" in errors (cs `errors.js:371,850`).
- Linux reveal selects the file through D-Bus `org.freedesktop.FileManager1.ShowItems`; `xdg-open`
  children are waited on (zombies); menu mnemonics are `_` on Linux (`MenuText` doubles `_`).
- Caption buttons are Windows-shaped (`ui/window_controls.tsx`); alt-drag erase and alt-click clash
  with KDE/XFCE window moving.
- keyring needs a Secret Service; without one, refuse with a code and say so.

## 6. Build, packaging, release

- Wails on Linux: GTK4 + WebKitGTK 6.0 by default (cgo), `-tags gtk3` for webkit2gtk-4.1, or
  experimental `-tags purego` (no cgo). The main package vets today with
  `GOOS=linux CGO_ENABLED=0 go vet -tags purego .`: add it to `test.sh`.
- `apps/desktop-shell/Taskfile.yml`: a `build:linux` (`CGO_ENABLED=1`, no winres, no `-H`);
  `GOARCH: amd64` is hard-coded there, in `test.sh` and workbench-mcp (breaks arm64).
- Docker image: `build-essential pkg-config libgtk-4-dev libwebkitgtk-6.0-dev` to build;
  `xvfb dbus-x11` (or headless weston) to run the window: the Linux `task shell:check`.
- `scripts/run-window.py:26` names the `.exe`; `installer/build.ps1` → a `build.sh`:
  python-build-standalone in `runtime/` (`desktop.Python` says `runtime/bin/python3`), the binary,
  PNG icons, `.desktop`; AppImage first. Updates: an AppImage swap after exit 75
  (`internal/update/start_other.go`), the update feed's asset per OS (`updates.SETUP`), install
  kinds beyond `setup|source|package` (schema).
- Home stays `~/.asset-workbench` (Python, desktop-shell, workbench-mcp agree); XDG would move
  all three together.
- The guide: a Linux install page (WebKitGTK, GStreamer plugins, keyring, the GNOME tray).

## Suggested order

1. W1-W3 + W2's page finder: then the window talks on Linux at all (try it in Docker with Xvfb).
2. W4-W8: it behaves (quit, lifetime, tray, signals).
3. L1-L12: shared fixes, each testable in the existing Linux suite.
4. Section 3 if moving between systems is in scope; tools' LF and POSIX manifests either way.
5. Packaging, updates, the guide.
