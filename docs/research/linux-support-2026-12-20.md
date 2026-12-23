# Linux support: what is left (audit 2026-12-20)

Four read-only audits after the OS seams landed ([ADR 0010](../adr/0010-os-specific-code-behind-platforms.md)):
the server and libs, the tools and export adapters, the page, and the Go projects (Wails v3.1.0
read from its source, nothing run on Linux yet). The suite already passes in the Linux container;
this is what it does not catch. Each item says where the fix goes: a **seam** (`platforms/`, a
`_windows.go`/`_other.go` pair, `lib/window_host.ts`) or **shared** code that is wrong on any
case-sensitive, `/`-only system. Take an item out when it is built.

## 1. The window on Linux (desktop-shell, page)

Built (W1-W9), and run: `task shell:check:linux` shows the real window on X11 in Docker (GTK 4.14,
WebKitGTK 2.52) and opens games, picks files, saves a download, drags, restores its place and quits.
What differs is in apps/desktop-shell's README, *Linux*, and the shell spec's *Starting and
quitting*. Left:

| # | What | Where | Fix | Goes in |
|---|---|---|---|---|
| W3 | Check by hand on GNOME and KDE Wayland that the caption's drag and the rim's resize start (X11's drag is checked): GTK's move needs the press still held. | `lib/window_frame.ts`, `internal/frame` | Post on the press when it is late. | hand check |
| W10 | A same-origin child frame can still reach the top's `webkit.messageHandlers.external` and post a non-`wails:` message, read as the top document's. | Wails' `linux_child_frame_guard.js` | Keep the server's page free of same-origin frames that run others' code, or inject a guard of our own. | note |
| W11 | A killed window takes Python with it (`Pdeathsig`), not what Python started. | `internal/sidecar` | The server watching its parent and ending its own children. | server |

## 2. Wrong on Linux (shared code, any case-sensitive system)

Built, all of it: programs per system, typed paths, symlinked folders, GTK's filters, comparing
folders, copying a picture.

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
- GTK 4's WebKit has no GPU policy "on demand"; it decides by itself.
- No DevTools port on WebKitGTK: `SMIDJA_DEVTOOLS_PORT` and demo-record `--window` stay Windows.

## 5. Words, behaviour per OS

- "the Windows setup" (updates).
- Editors installed as Snaps cannot read the hidden home the copy is in; the guide says so.
- Caption buttons are Windows-shaped (`ui/window_controls.tsx`); alt-drag erase and alt-click clash
  with KDE/XFCE window moving.
- keyring needs a Secret Service; without one, refuse with a code and say so.

## 6. Build, packaging, release

- Built and checked from any system with Docker (`docker/window/Dockerfile`); `task shell:build` on
  Linux itself needs the headers its README names. `GOARCH` in `test.sh` and workbench-mcp is amd64.
- `installer/build.ps1` → a `build.sh`:
  python-build-standalone in `runtime/` (`desktop.Python` says `runtime/bin/python3`), the binary,
  PNG icons, `.desktop`; AppImage first. Updates: an AppImage swap after exit 75
  (`internal/update/start_other.go`), the update feed's asset per OS (`updates.SETUP`), install
  kinds beyond `setup|source|package` (schema).
- Home stays `~/.asset-workbench` (Python, desktop-shell, workbench-mcp agree); XDG would move
  all three together.
- The guide: a Linux install page (WebKitGTK, GStreamer plugins, keyring, the GNOME tray).

## Suggested order

1. The window by hand on a real desktop: GNOME and KDE, Wayland, the tray, a portal's file window.
2. Section 3 if moving between systems is in scope; tools' LF and POSIX manifests either way.
3. Packaging (the `.desktop` file and icons are in `apps/desktop-shell/linux/`), updates, the guide.
