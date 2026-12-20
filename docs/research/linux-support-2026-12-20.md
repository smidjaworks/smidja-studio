# Linux support: what is left (audit 2026-12-20)

Four read-only audits after the OS seams landed ([ADR 0010](../adr/0010-os-specific-code-behind-platforms.md)):
the server and libs, the tools and export adapters, the page, and the Go projects (Wails v3.1.0
read from its source, nothing run on Linux yet). The suite already passes in the Linux container;
this is what it does not catch. Each item says where the fix goes: a **seam** (`platforms/`, a
`_windows.go`/`_other.go` pair, `lib/window_host.ts`) or **shared** code that is wrong on any
case-sensitive, `/`-only system. Take an item out when it is built.

## 1. The window on Linux (desktop-shell, page)

Built (W1-W8, and W9's `window.open`, which `lib/shell.ts` already sent to `open:`): what differs is
in apps/desktop-shell's README, *Linux*, and the shell spec's *Starting and quitting*. Nothing of
it has run on a Linux desktop yet. Left:

| # | What | Where | Fix | Goes in |
|---|---|---|---|---|
| W3 | Check on GNOME Wayland that the caption's drag and the rim's resize start: the page posts `window:drag` after a mousemove past its threshold (`screenX`), and GTK's move needs the press still held. | `lib/window_frame.ts`, `internal/frame` | Post on the press when it is late. | hand check |
| W9 | `<a download>` and `saveBlob` rely on the host saving downloads; Wails 3.1.0 exposes no WebKit download signal. | `lib/download.ts:5-13`, the window | Connect WebKit's `download-started` on the view's network session (purego/cgo, outside Wails), or have the page save through the server in the window. | seam (Go) or shared (page) |
| W10 | A same-origin child frame can still reach the top's `webkit.messageHandlers.external` and post a non-`wails:` message, read as the top document's. | Wails' `linux_child_frame_guard.js` | Keep the server's page free of same-origin frames that run others' code, or inject a guard of our own. | note |
| W11 | A killed window takes Python with it (`Pdeathsig`), not what Python started. | `internal/sidecar` | The server watching its parent and ending its own children. | server |

## 2. Wrong on Linux (shared code, any case-sensitive system)

| # | What | Where | Fix |
|---|---|---|---|
| L3 | No built-in editor is ever found: every `exe` is a Windows name; `.endswith(".exe")` tests. | `features/core/editors.py:142-210,384,427` | An `exe` per OS in `EditorSpec`; `platforms` gives the roots (Flatpak, `~/.local/bin`, `/opt`, Steam `~/.steam/steam/steamapps/common`, AppImages) and `is_program` = executable bit. |
| L4 | `editors.yaml`'s `search_dirs` expand `%VAR%` only: `~/Applications`, `$HOME/bin` are taken literally. | `editors.py:345-346,409` | `expanduser` + `expandvars` too. |
| L5 | The program picker shows only `*.exe`; the server refuses a non-`.exe` with "(.exe)". | `shared/folder_browser.tsx:34`, `editors.py` `editor.not_a_program` | The page asks the server which kind a program is (an `executable` kind, no extension); the words per OS. Schema change. |
| L6 | Exports into a game folder whose `assets/` is a symlink are held as "outside the folder" (`resolve()` before the containment check). | `workbench_export/names.py:61-63` | Check containment on the lexical path (normpath), resolve only to refuse `..` escapes. |
| L8 | The page compares folders lowercased with `\`→`/`: two games differing in case count as one. | `stages/assets/assets_model.ts:73-77`, `shared/godot_model.ts:75-81` | Compare as the server sends them (or ask the server). |
| L9 | Pasted `file:///home/...` and typed `~/games` are not turned into paths everywhere; `strip()` breaks names ending in a space. | `folder_browser.tsx:66-69`; server routes | One server-side "typed path" reader. |
| L10 | GTK file filters are case-sensitive: `CLIP.MP4` hidden. | `internal/pick/pick.go:57` | Add upper-case forms. |
| L12 | Clipboard image copy awaits before `clipboard.write`: WebKit refuses (no user gesture left). | `stages/build/edit/frame_menu_acts.ts:113-116` | Pass a Promise of the blob to `ClipboardItem`. |

## 3. A home or game folder moved between Windows and Linux

Built: paths are kept by `stored_paths.py` (relative inside their root,
else absolute with `/`; a drive or POSIX path is absolute on every system, so one of another system
reads as missing, never joined under a folder): the library's `file` and `manifest_file`
(`LibraryRepository`), `sources.json`, `projects.json`, the frame-set `folder`, `images.json`, a
set manifest's `source.path`, and sprite-workbench's library sheet `source.dir`. Old values still
read; the next write stores the new form. The repair is built too (canvas "A game made elsewhere", A;
`services/game_relocate.py`): a listed game or a footage folder not found here is shown missing and
chosen again where it is now, the same game only, and every path kept under its old place follows
(`godot_move.Renamer`, either slash), lineage links that still name the old folder among them.
Left:

- Lineage, the library's `project_path` and the prompt pairings name a game by the id in its folder
  (`game_ids.py`, `game_keys.py`). Still keyed by folder: a reference sidecar's
  `ReferenceOrigin.project_path` (`references.py`). The library's files outside the game are only
  counted missing by the repair, not chosen again.
- Still native: `closed_projects.json`, a folder setting
  (`settings_registry.folder`) and an export's target folder (this machine's own places).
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

1. The window on a Linux desktop (W1-W9 built; try it in Docker with Xvfb, then by hand).
2. The L items left: shared fixes, each testable in the existing Linux suite.
3. Section 3 if moving between systems is in scope; tools' LF and POSIX manifests either way.
4. Packaging (the `.desktop` file and icons are in `apps/desktop-shell/linux/`), updates, the guide.
