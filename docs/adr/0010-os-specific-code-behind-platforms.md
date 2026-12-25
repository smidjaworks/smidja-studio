# ADR 0010: what is particular to an operating system sits behind one seam per project

- **Status:** accepted (2026-12-20), amended (2026-12-23: what systems differ in about files moved to
  `workbench-fs`, and `platforms/` answers behind three interfaces, `programs`, `processes` and
  `install`, [ADR 0011](0011-files-behind-workbench-fs.md))
- **Deciders:** ppincak
- **Touches:** `apps/asset-workbench` (a new base package `platforms/`; `features/core/editors.py`,
  `services/about.py`, `services/updates.py`; the page's `lib/shell.ts` and a new
  `lib/window_host.ts`), `apps/desktop-shell` (per-OS files in every package, a new
  `internal/desktop`)
- **Related:** [ADR 0008](0008-desktop-window-wails-shell.md) (the window, which stays Windows-only
  in what it ships), [installer](../../apps/asset-workbench/installer/README.md) ("Not covered:
  macOS and Linux")

## Context

Smidja Studio is meant to run on Linux too. The server, the tools and the page already do: the
whole suite runs in a Linux container. What does not is the installed app, and the Windows calls
behind it were spread through the code. The server asked `sys.platform` in `editors.py` (Explorer,
the registry's App Paths, Program Files, the job a started editor leaves, the `.exe` a picked
program must be), in `about.py` (`os.startfile`) and in `updates.py` (the embeddable Python's
`._pth`, `K32EnumProcesses`). Every file of the window's main package carried `//go:build windows`
and called Explorer, DWM, `user32` and WebView2's own events directly. The page found the window
only through WebView2's `chrome.webview`.

Porting that to Linux in place would add a second branch to each of those spots and leave nothing
to stop a third. So first the seams, with Windows unchanged; Linux then fills them in.

## Decision

One seam per project, and nothing outside it asks which system it runs on.

**The server: `asset_workbench.platforms`** (base). `Platform` is a `Protocol` of what differs:
`open_folder`, `reveal_command`, `launch_detached`, `program_roots`, `recorded_program`,
`is_program`, `is_setup_install` and `copies_running_from`. `windows.py` and `posix.py` answer them,
and `current()` picks one once from `sys.platform`; `for_name()` gives any. The system calls
(`winreg`, `kernel32`) are imported where they are used, so every module loads on every system and
a test checks the Windows answers in the Linux container. `posix.py` keeps what the server did off
Windows before; the Linux answers proper (Flatpak and Steam roots, the executable bit, a Linux
install) come with Linux support. Callers keep their names (`editors.launch`, `editors.find`,
`about.open_folder`, `updates.install_kind`, `updates.other_copies`) and ask `current()` inside;
`find` takes a `platform` for its tests.

`tests/core/test_platforms.py` holds the rule: outside `platforms/`, no module reads
`sys.platform` or `os.name`, calls `os.startfile` or `ctypes.windll`/`WinDLL`, imports `winreg`,
`msvcrt`, `_winapi`, `fcntl` or `termios`, or passes `creationflags`, `start_new_session` or
`preexec_fn`.

**The window: per-OS files** (Go's own way, chosen when it is built, not an interface at run
time). A function particular to a system has the same signature in `x_windows.go` and
`x_other.go` (`//go:build !windows`), as `internal/sidecar/job_*.go` already had: `internal/frame`,
`internal/look`, `internal/placement`, `internal/update`, `internal/home`, and a new
`internal/desktop` (show a folder or a file, a menu item's text, the bundled Python's path). The
main package's Windows parts (Wails' Windows options, WebView2's navigation event and version) are
in `window_windows.go`, so the main package carries no build constraint and type-checks for every
system. Since 2026-12-23 what is Linux's alone has a `x_linux.go` (`window`, `internal/desktop`,
`internal/placement`), with `x_other.go` standing in elsewhere (macOS); `x_other.go` is still both
where they answer alike. What needs the window itself takes an interface of its own (`Window`), not
an HWND.

**The page: `lib/window_host.ts`.** One finder per window engine; `lib/shell.ts` speaks to
whichever host is found and knows no engine: WebView2's and WebKitGTK's. What the page has to know
of the *server's* system (how paths compare, what a program's file is called) it reads once from
`GET /system.json` through `lib/system.ts`, never from the browser, which may be on another one.

## Not decided here

How Linux is packaged (AppImage, a `.deb`, Flatpak), its Python (python-build-standalone), how it
updates, the tray where GNOME has none, and WebKitGTK's message host and origins. Those come with
Linux support, each filling a seam this record made. The update feed's setup name
(`updates.SETUP`) stays Windows' until a Linux release has its own.

## Costs

- One more hop to read: a Windows call is in `platforms/windows.py` or a `_windows.go` file, not
  beside its caller.
- The `_other` stand-ins are code no shipped build runs until Linux support lands.
- The boundary test refuses a quick `sys.platform` check anywhere else, by design.
