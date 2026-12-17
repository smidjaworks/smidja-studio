"""Check the desktop window inside Windows Sandbox: a throwaway Windows with its own desktop,
keyboard and mouse, so a check that opens Windows' dialogs and presses buttons never lands on the
desktop someone is working on.

    python scripts/window-check.py            # every check in apps/desktop-shell/livecheck/checks.ps1
    python scripts/window-check.py --keep     # leave the sandbox open at the end, to look around

Builds the window, writes a .wsb and opens it. The sandbox sees this checkout's code, its .venv
(synced, its page compiled), Python and WebView2, read only, and one results folder it may write,
apps/desktop-shell/build/livecheck/<time>: steps.log, a picture per step, what UI Automation saw
at a failure, the server's log and done.json. It has no network, no clipboard and no camera. Its
own window opens once, and has to stay open (not minimised) for the pictures.

Exits 0 when every step passed, 1 when one failed, 2 when it could not run. Standard library only.
Windows Sandbox is turned on once, in an administrator's PowerShell, then a restart:
Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
SHELL = ROOT / "apps" / "desktop-shell"
APP = ROOT / "apps" / "asset-workbench"
# An open sandbox's processes, by the system's versions; Windows runs one at a time. The helper
# WindowsSandboxServer.exe is no sign of one: it stays for a while after any `wsb` command.
SANDBOX = ("WindowsSandboxClient.exe", "WindowsSandboxRemoteSession.exe")
WAIT_SECONDS = 300


def sandbox_is_open() -> bool:
    # Bytes: the memory column's thousands separator is in the console's own code page.
    listed = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, check=True)
    return any(f'"{name}"'.lower().encode() in listed.stdout.lower() for name in SANDBOX)


def is_free(seconds: int = 60) -> bool:
    """No sandbox is open, or the one that is closed in time: a run's own takes a moment."""
    until = time.monotonic() + seconds
    while sandbox_is_open():
        if time.monotonic() > until:
            return False
        time.sleep(2)
    return True


def close(config: Path) -> None:
    """Close the sandbox opened with ``config``, and no other."""
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'WindowsSandbox*' -and "
        "$_.CommandLine -and $_.CommandLine.Contains($env:SANDBOX_CONFIG) } | "
        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
    )
    env = {**os.environ, "SANDBOX_CONFIG": str(config)}
    subprocess.run(["powershell", "-NoProfile", "-Command", script], env=env, check=False)


def built(folder: Path) -> Path:
    """The development window of this checkout, in ``folder``."""
    env = {**os.environ, "GOOS": "windows", "GOARCH": "amd64", "CGO_ENABLED": "0"}
    subprocess.run(
        ["go", "build", "-ldflags", "-H windowsgui", "-o", str(folder / "shell.exe"), "."],
        cwd=SHELL,
        env=env,
        check=True,
    )
    return folder


def python_home() -> Path:
    """The Python the app's .venv was made from."""
    config = (APP / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8")
    home = next(line for line in config.splitlines() if line.startswith("home"))
    return Path(home.split("=", 1)[1].strip()).resolve()


def webview_runtime() -> Path:
    """This machine's WebView2 runtime: the sandbox's Windows has Edge, but no runtime."""
    folder = Path(os.environ["PROGRAMFILES(X86)"]) / "Microsoft" / "EdgeWebView" / "Application"
    return max(one for one in folder.iterdir() if (one / "msedgewebview2.exe").is_file())


def wsb(folders: list[tuple[Path, str, bool]]) -> str:
    mapped = "".join(
        f"<MappedFolder><HostFolder>{escape(str(host))}</HostFolder>"
        f"<SandboxFolder>{inside}</SandboxFolder>"
        f"<ReadOnly>{'false' if writes else 'true'}</ReadOnly></MappedFolder>"
        for host, inside, writes in folders
    )
    off = "".join(
        f"<{name}>Disable</{name}>"
        for name in (
            "Networking",
            "ClipboardRedirection",
            "PrinterRedirection",
            "AudioInput",
            "VideoInput",
        )
    )
    return (
        f"<Configuration><vGPU>Enable</vGPU>{off}<MemoryInMB>6144</MemoryInMB>"
        f"<MappedFolders>{mapped}</MappedFolders><LogonCommand><Command>"
        "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\\driver\\run.ps1"
        "</Command></LogonCommand></Configuration>\n"
    )


def run(keep: bool) -> int:
    program = shutil.which("WindowsSandbox")
    if program is None:
        print("window-check: Windows Sandbox is not installed (see --help)", file=sys.stderr)
        return 2
    if not is_free():
        print("window-check: a sandbox is already open; close it first", file=sys.stderr)
        return 2
    subprocess.run(["uv", "sync", "--quiet"], cwd=APP, check=True)
    # The page compiled here: the sandbox reads the code and cannot write to it.
    subprocess.run(["uv", "run", "--quiet", "asset-workbench-page"], cwd=APP, check=True)
    results = SHELL / "build" / "livecheck" / time.strftime("%Y%m%d-%H%M%S")
    window = results / "window"
    window.mkdir(parents=True)
    (results / "out").mkdir()
    (results / "out" / "plan.json").write_text(json.dumps({"keep": keep}), encoding="utf-8")
    config = results / "sandbox.wsb"
    config.write_text(
        wsb(
            [
                (built(window), "C:\\window", False),
                (SHELL / "livecheck", "C:\\driver", False),
                (python_home(), "C:\\python", False),
                (runtime := webview_runtime(), f"C:\\webview2\\{runtime.name}", False),
                (ROOT / "apps" / "asset-workbench", "C:\\repo\\apps\\asset-workbench", False),
                (ROOT / "libs", "C:\\repo\\libs", False),
                (ROOT / "tools", "C:\\repo\\tools", False),
                (ROOT / "docs" / "guide", "C:\\repo\\docs\\guide", False),
                (results / "out", "C:\\results", True),
            ]
        ),
        encoding="utf-8",
    )
    subprocess.Popen([program, str(config)])
    print(f"window-check: running in Windows Sandbox, results in {results / 'out'}", flush=True)
    code = outcome(results / "out")
    if code == 2:
        close(config)
    if not keep:
        is_free()  # the next run, or another program's, finds the sandbox free
        time.sleep(5)  # its session is gone before its Windows is
    return code


def outcome(out: Path) -> int:
    done = out / "done.json"
    until = time.monotonic() + WAIT_SECONDS
    while not done.is_file():
        if time.monotonic() > until:
            print("window-check: no answer from the sandbox", file=sys.stderr)
            return 2
        time.sleep(1)
    time.sleep(0.5)  # written whole
    print((out / "steps.log").read_text(encoding="utf-8-sig"), end="")
    return 0 if json.loads(done.read_text(encoding="utf-8-sig"))["ok"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--keep", action="store_true", help="leave the sandbox open at the end")
    return run(parser.parse_args().keep)


if __name__ == "__main__":
    sys.exit(main())
