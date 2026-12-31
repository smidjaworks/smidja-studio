"""Record a demo scenario of asset-workbench as a captioned mp4.

Starts the app against the real ComfyUI and LLM in an isolated home (the user's
settings copied in, the library pointed into the output folder), drives the
machine's Chrome or Edge through the scenario with Playwright, and writes
<slug>.mp4 with the captions burned in, plus <slug>.vtt, <slug>.srt and a
manifest.json beside it. The video is silent; what the page played meanwhile is in
sounds/, and the manifest says when (page_sounds.py).

Run it with asset-workbench's environment, which has Playwright:

    uv run --project apps/asset-workbench --with pyyaml python \
        .claude/skills/demo-record/scripts/record_demo.py docs/demos/<slug>/scenario.yaml

The scenario format is .claude/skills/demo-scenario/references/scenario-format.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import NamedTuple

from page_sounds import PageSounds

REPO = Path(__file__).resolve().parents[4]

BROWSERS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)

# Injected into every document, so the caption, the card and the cursor survive a
# reload or a goto. The text lives in sessionStorage for the same reason. Inline
# styles only: nothing here may lean on the app's own tokens or be restyled by them.
OVERLAY_JS = r"""
(() => {
  const KEY = "demo:overlay";
  const read = () => { try { return JSON.parse(sessionStorage.getItem(KEY)) || {}; } catch { return {}; } };
  const write = (s) => { try { sessionStorage.setItem(KEY, JSON.stringify(s)); } catch {} };

  function mount() {
    if (document.getElementById("demo-caption")) return;
    const caption = document.createElement("div");
    caption.id = "demo-caption";
    caption.style.cssText = [
      "position:fixed", "left:50%", "bottom:28px", "transform:translateX(-50%)",
      "max-width:78%", "padding:12px 22px", "border-radius:10px",
      "background:rgba(10,10,14,.82)", "color:#fff", "text-align:center",
      "font:500 22px/1.35 system-ui,-apple-system,'Segoe UI',sans-serif",
      "box-shadow:0 6px 24px rgba(0,0,0,.35)", "z-index:2147483646",
      "pointer-events:none", "transition:opacity .25s",
    ].join(";");

    const card = document.createElement("div");
    card.id = "demo-card";
    card.style.cssText = [
      "position:fixed", "inset:0", "display:flex", "flex-direction:column",
      "align-items:center", "justify-content:center", "gap:14px", "padding:0 12%",
      "background:#101015", "color:#fff", "text-align:center",
      "font:600 44px/1.2 system-ui,-apple-system,'Segoe UI',sans-serif",
      "z-index:2147483647", "pointer-events:none", "transition:opacity .35s",
    ].join(";");

    const cursor = document.createElement("div");
    cursor.id = "demo-cursor";
    cursor.style.cssText = [
      "position:fixed", "left:-40px", "top:-40px", "width:22px", "height:22px",
      "margin:-11px 0 0 -11px", "border-radius:50%", "background:rgba(255,255,255,.9)",
      "border:2px solid rgba(20,20,20,.85)", "box-shadow:0 2px 8px rgba(0,0,0,.4)",
      "z-index:2147483647", "pointer-events:none",
      "transition:left .45s ease-in-out,top .45s ease-in-out,transform .12s",
    ].join(";");

    document.documentElement.append(caption, card, cursor);
    paint();
  }

  function paint() {
    const s = read();
    const caption = document.getElementById("demo-caption");
    const card = document.getElementById("demo-card");
    const cursor = document.getElementById("demo-cursor");
    if (!caption) return;
    caption.textContent = s.caption || "";
    caption.style.opacity = s.caption && !s.card ? "1" : "0";
    card.innerHTML = "";
    if (s.card) {
      const [head, ...rest] = String(s.card).split("\n");
      const h = document.createElement("div");
      h.textContent = head;
      card.append(h);
      for (const line of rest) {
        const p = document.createElement("div");
        p.textContent = line;
        p.style.cssText = "font-size:24px;font-weight:400;opacity:.75";
        card.append(p);
      }
    }
    card.style.opacity = s.card ? "1" : "0";
    if (s.x != null) { cursor.style.left = s.x + "px"; cursor.style.top = s.y + "px"; }
  }

  window.__demo = {
    set(patch) { write({ ...read(), ...patch }); paint(); },
    click() {
      const c = document.getElementById("demo-cursor");
      if (!c) return;
      c.style.transform = "scale(.7)";
      setTimeout(() => { c.style.transform = ""; }, 160);
    },
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
"""


class UsageError(Exception):
    pass


class StepError(Exception):
    pass


def build_parser() -> argparse.ArgumentParser:
    return argparse.ArgumentParser(
        prog="record_demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Record an asset-workbench demo scenario as a captioned mp4.",
        epilog="""\
what it talks to
  the real ComfyUI and LLM from ~/.asset-workbench/settings.json (or
  ASSET_WORKBENCH_HOME), copied into an isolated home under the output
  folder, with the library pointed there too. API keys come from the OS
  keyring as usual. The user's own projects and library are not touched.

what it writes
  <slug>.mp4 with the captions burned in, <slug>.vtt and <slug>.srt
  beside it, and manifest.json with one entry per scene. The video is
  silent: a sound the page played is saved in sounds/, and the manifest's
  "sounds" say when. The working state (home, project, library, the raw
  webm) is under run/.

examples
  record_demo.py docs/demos/godot-import/scenario.yaml
  record_demo.py docs/demos/godot-import/scenario.yaml --headed --force
""",
    )


def parse_args(argv):
    parser = build_parser()
    parser.add_argument("scenario", type=Path, help="the scenario.yaml to record")
    parser.add_argument(
        "-o", "--output", type=Path, help="output folder (default: out/ beside the scenario)"
    )
    parser.add_argument("--force", action="store_true", help="overwrite an existing recording")
    parser.add_argument("--headed", action="store_true", help="show the browser while recording")
    parser.add_argument(
        "--keep-webm", action="store_true", help="keep the raw webm Playwright recorded"
    )
    parser.add_argument(
        "--window",
        nargs="?",
        const="",
        metavar="EXE",
        help="film the desktop window (Smidja Studio.exe; default the one `task shell:build` "
        "writes), not a browser: see window_film.py",
    )
    return parser.parse_args(argv)


# ---- scenario ---------------------------------------------------------------


def load_scenario(path: Path) -> dict:
    import yaml

    if not path.is_file():
        raise UsageError(f"no scenario at {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise UsageError(f"{path}: needs a non-empty 'scenes' list")
    for n, scene in enumerate(scenes, 1):
        if not (scene.get("caption") or scene.get("card")):
            raise UsageError(f"{path}: scene {n} has neither a caption nor a card")
        if float(scene.get("speed", 1)) <= 0:
            raise UsageError(f"{path}: scene {n} has a speed that is not positive")
    return data


# ---- environment ------------------------------------------------------------


def find_browser() -> str | None:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    return next((p for p in BROWSERS if Path(p).is_file()), None)


def real_home() -> Path:
    override = os.environ.get("ASSET_WORKBENCH_HOME")
    return Path(override) if override else Path.home() / ".asset-workbench"


def make_home(run: Path, theme: str) -> tuple[Path, dict]:
    """An isolated home that reaches the same backends as the real one."""
    source = real_home() / "settings.json"
    if not source.is_file():
        raise UsageError(
            f"no settings at {source}: open asset-workbench once and set ComfyUI and the LLM"
        )
    settings = json.loads(source.read_text(encoding="utf-8"))
    # Unset, the workflows are looked for under the home, which is about to move.
    settings["workflow_dir"] = settings.get("workflow_dir") or str(real_home() / "workflows")
    settings["library_path"] = str(run / "library")
    settings["open_browser"] = False
    home = run / "home"
    home.mkdir(parents=True)
    (home / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    # The server's preferences decide the look once the page reads them; dark is dark mode
    # over the everyday theme, dusk and light are everyday themes.
    look = {"dark_mode": theme == "dark", "theme": "light" if theme == "light" else "dusk"}
    (home / "preferences.json").write_text(json.dumps(look, indent=2), encoding="utf-8")
    return home, settings


def switch_features(home: Path, settings: dict, features: dict) -> None:
    """The scenario's `features:` over the user's own switches, in the isolated home."""
    settings["features"] = {**(settings.get("features") or {}), **features}
    (home / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")


def check_comfy(host: str) -> None:
    url = host.rstrip("/") + "/system_stats"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            response.read()
    except (urllib.error.URLError, OSError) as error:
        raise UsageError(
            f"ComfyUI does not answer at {host} ({error}); start it and rerun"
        ) from None


def seed_project(spec, run: Path) -> Path:
    """`project:` is empty, a folder to open in place, or {seed: file-or-folder} to copy in."""
    project = run / "project"
    if spec in (None, "empty"):
        project.mkdir()
        return project
    if isinstance(spec, str):
        folder = (REPO / spec).resolve()
        if not folder.is_dir():
            raise UsageError(f"project folder {spec} does not exist")
        return folder
    seed = (REPO / spec["seed"]).resolve()
    if not seed.exists():
        raise UsageError(f"seed {spec['seed']} does not exist")
    project.mkdir()
    if seed.is_dir():
        shutil.copytree(seed, project / seed.name)
    else:
        shutil.copy2(seed, project / seed.name)
    return project


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_app(project: Path, home: Path, run: Path, stage: str | None):
    port = free_port()
    command = [
        sys.executable,
        "-m",
        "asset_workbench",
        str(project),
        "--port",
        str(port),
        "--no-browser",
    ]
    if stage:
        command += ["--stage", stage]
    env = {**os.environ, "ASSET_WORKBENCH_HOME": str(home)}
    log = (run / "app.log").open("w", encoding="utf-8")
    process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(300):
        if process.poll() is not None:
            raise UsageError(
                f"asset-workbench exited with {process.returncode}; see {run / 'app.log'}"
            )
        try:
            urllib.request.urlopen(base + "/settings.json", timeout=1).read()
            return process, base
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    process.terminate()
    raise UsageError(f"asset-workbench did not answer on {base}; see {run / 'app.log'}")


def game_page(base: str) -> str:
    """The recorded game's own address: the one named on the command line is the game "cli"
    (ADR 0009). `start:` and `goto:` are joined to it; the server's root is the games page."""
    return base + "/games/cli"


# ---- driving the page -------------------------------------------------------


def expand(value, context: dict):
    if isinstance(value, str):
        return re.sub(r"\{\{(\w+)\}\}", lambda m: str(context.get(m.group(1), m.group(0))), value)
    if isinstance(value, dict):
        return {k: expand(v, context) for k, v in value.items()}
    if isinstance(value, list):
        return [expand(v, context) for v in value]
    return value


def target(page, spec: dict):
    """`within` scopes the search to another target, as the e2e tests nest locators."""
    root = target(page, spec["within"]) if "within" in spec else page
    exact = spec.get("exact")
    if "name_re" in spec:
        name = re.compile(spec["name_re"])
    else:
        name = spec.get("name")
    if "role" in spec:
        kwargs = {}
        if name is not None:
            kwargs["name"] = name
        if exact is not None:
            kwargs["exact"] = exact
        locator = root.get_by_role(spec["role"], **kwargs)
    elif "label" in spec:
        locator = root.get_by_label(spec["label"], exact=bool(exact))
    elif "text" in spec:
        locator = root.get_by_text(spec["text"], exact=bool(exact))
    elif "css" in spec:
        locator = root.locator(spec["css"])
    else:
        raise StepError(f"no target in {spec}: give role, label, text or css")
    if "has_text" in spec:
        locator = locator.filter(has_text=spec["has_text"])
    nth = spec.get("nth")
    return locator.nth(nth) if nth is not None else locator.first


def point_on(locator, at: dict | None) -> dict | None:
    """Where on the page an action lands: `at` (pixels from the target's top-left) or its middle."""
    box = locator.bounding_box()
    if not box:
        return None
    if at:
        return {"x": box["x"] + float(at["x"]), "y": box["y"] + float(at["y"])}
    return {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}


def move_cursor(page, locator, at: dict | None = None) -> None:
    locator.scroll_into_view_if_needed(timeout=15_000)
    point = point_on(locator, at)
    if point:
        page.evaluate("p => window.__demo && window.__demo.set(p)", point)
        page.wait_for_timeout(550)


def _goto(page, base: str, verb: str, arg, timeout: float) -> None:
    url = arg if arg.startswith("http") else base + ("/" + arg if arg.startswith("#") else arg)
    page.goto(url)


def _reload(page, base: str, verb: str, arg, timeout: float) -> None:
    page.reload()


def _back(page, base: str, verb: str, arg, timeout: float) -> None:
    page.go_back()


def _pause(page, base: str, verb: str, arg, timeout: float) -> None:
    page.wait_for_timeout(float(arg) * 1000)


def _wait_for(page, base: str, verb: str, arg, timeout: float) -> None:
    target(page, arg).wait_for(state=arg.get("state", "visible"), timeout=timeout)


def _pointer(page, base: str, verb: str, arg, timeout: float) -> None:
    locator = target(page, arg)
    locator.wait_for(state="visible", timeout=timeout)
    # `at: {x, y}` lands on one spot of a big target, such as a place on the picture.
    at = arg.get("at")
    move_cursor(page, locator, at)
    where = {"position": at} if at else {}
    if verb == "rightclick":
        page.evaluate("window.__demo && window.__demo.click()")
        locator.click(button="right", timeout=timeout, **where)
    elif verb != "hover":
        page.evaluate("window.__demo && window.__demo.click()")
        # `modifiers: [Shift]` adds to a selection, as a person's shift-click does.
        keys = arg.get("modifiers") or []
        click = locator.dblclick if verb == "dblclick" else locator.click
        click(modifiers=keys, timeout=timeout, **where)


def _drag(page, base: str, verb: str, arg, timeout: float) -> None:
    locator = target(page, arg)
    locator.wait_for(state="visible", timeout=timeout)
    move_cursor(page, locator, arg.get("at"))
    start = point_on(locator, arg.get("at"))
    if not start:
        raise StepError(f"nothing to drag at {arg}")
    x, y = start["x"], start["y"]
    to = {"x": x + float(arg.get("dx", 0)), "y": y + float(arg.get("dy", 0))}
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(to["x"], to["y"], steps=24)
    page.evaluate("p => window.__demo && window.__demo.set(p)", to)
    page.mouse.up()


def _text(page, base: str, verb: str, arg, timeout: float) -> None:
    locator = target(page, arg)
    locator.wait_for(state="visible", timeout=timeout)
    move_cursor(page, locator)
    if verb == "fill":
        locator.fill(str(arg["text"]), timeout=timeout)
    else:
        locator.fill("", timeout=timeout)
        locator.press_sequentially(str(arg["text"]), delay=float(arg.get("delay", 45)))


def _press(page, base: str, verb: str, arg, timeout: float) -> None:
    if "key" not in arg:
        raise StepError(f"press needs a key: {arg}")
    if set(arg) - {"key", "timeout"}:
        target(page, arg).press(arg["key"], timeout=timeout)
    else:
        page.keyboard.press(arg["key"])


def _scroll(page, base: str, verb: str, arg, timeout: float) -> None:
    if isinstance(arg, dict) and set(arg) & {"role", "label", "text", "css"}:
        move_cursor(page, target(page, arg))
    else:
        page.mouse.wheel(0, float(arg.get("y", 400) if isinstance(arg, dict) else arg))


VERBS = {
    "goto": _goto,
    "reload": _reload,
    "back": _back,
    "pause": _pause,
    "wait_for": _wait_for,
    "click": _pointer,
    "dblclick": _pointer,
    "rightclick": _pointer,
    "hover": _pointer,
    "drag": _drag,
    "fill": _text,
    "type": _text,
    "press": _press,
    "scroll": _scroll,
}


def run_action(page, base: str, action: dict) -> None:
    if len(action) != 1:
        raise StepError(f"an action has exactly one verb: {action}")
    verb, arg = next(iter(action.items()))
    timeout = 15_000
    if isinstance(arg, dict) and "timeout" in arg:
        timeout = float(arg["timeout"]) * 1000
    handler = VERBS.get(verb)
    if handler is None:
        raise StepError(f"unknown action '{verb}'")
    handler(page, base, verb, arg, timeout)


# ---- post -------------------------------------------------------------------


def stamp(seconds: float, sep: str) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


def write_subtitles(scenes: list[dict], vtt: Path, srt: Path) -> None:
    cues = [s for s in scenes if s.get("caption")]
    vtt.write_text(
        "WEBVTT\n\n"
        + "".join(
            f"{stamp(s['start'], '.')} --> {stamp(s['end'], '.')}\n{s['caption']}\n\n" for s in cues
        ),
        encoding="utf-8",
    )
    srt.write_text(
        "".join(
            f"{n}\n{stamp(s['start'], ',')} --> {stamp(s['end'], ',')}\n{s['caption']}\n\n"
            for n, s in enumerate(cues, 1)
        ),
        encoding="utf-8",
    )


def encode(
    webm: Path, mp4: Path, segments: list[tuple[float, float, float]], width: int | None = None
) -> None:
    """Cut the recording into scenes, speed up the ones that ask for it, join them; scaled to
    width when given (the window is filmed in physical pixels)."""
    parts = []
    for n, (start, end, speed) in enumerate(segments):
        parts.append(
            f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=(PTS-STARTPTS)/{speed}[v{n}]"
        )
    joined = "".join(f"[v{n}]" for n in range(len(segments)))
    graph = ";".join(parts) + f";{joined}concat=n={len(segments)}:v=1:a=0,fps=30,format=yuv420p,"
    graph += (
        f"scale={width}:-2:flags=lanczos[out]"
        if width
        else "scale=trunc(iw/2)*2:trunc(ih/2)*2[out]"
    )
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(webm),
        "-filter_complex",
        graph,
        "-map",
        "[out]",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-movflags",
        "+faststart",
        "-an",
        str(mp4),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise StepError(f"ffmpeg failed: {result.stderr.strip()}")


def duration(path: Path) -> float | None:
    if not shutil.which("ffprobe"):
        return None
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


# ---- main -------------------------------------------------------------------


class Filmed(NamedTuple):
    """A recording: the raw film, each scene's times in seconds from `t0`, what the page reported,
    why it broke off (None: it did not), and what the page played."""

    film: Path
    timings: list[dict]
    problems: list[str]
    failure: str | None
    sounds: PageSounds
    # The time of day the scenes' times count from.
    t0: float


def record(
    scenario: dict, base: str, browser_exe: str, run: Path, headed: bool, context_vars: dict
) -> Filmed:
    """Drive the page through every scene in a browser, filmed by Playwright."""
    from playwright.sync_api import sync_playwright

    viewport = scenario.get("viewport") or {"width": 1440, "height": 860}
    theme = scenario.get("theme", "dark")
    timings: list[dict] = []
    problems: list[str] = []
    sounds = PageSounds(run.parent)

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=browser_exe, headless=not headed)
        context = browser.new_context(
            viewport=viewport,
            color_scheme="light" if theme == "light" else "dark",
            record_video_dir=str(run / "video"),
            record_video_size=viewport,
        )
        context.add_init_script(f'localStorage.setItem("asset-workbench:theme", "{theme}")')
        context.add_init_script(OVERLAY_JS)
        sounds.watch(context)
        page = context.new_page()
        watch(page, problems)
        t0, t0_of_day = time.monotonic(), time.time()
        sounds.mark(page)
        failure = drive(page, scenario, base, run, context_vars, timings, t0)
        video = page.video
        context.close()
        browser.close()
        webm = Path(video.path())
    return Filmed(webm, timings, problems, failure, sounds, t0_of_day)


def watch(page, problems: list[str]) -> None:
    """What the page reports goes into problems: its errors and failed requests."""
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on(
        "response",
        lambda r: (
            r.status >= 400
            and not r.url.endswith("/favicon.ico")
            and not (r.status == 409 and r.url.endswith("/state.json"))
            and problems.append(f"{r.status} {r.url}")
        ),
    )


def drive(page, scenario: dict, base: str, run: Path, context_vars: dict, timings: list, t0: float):
    """Walk the page through the scenes, timing each from t0; answers the failure, or None."""
    failure = None
    first = scenario["scenes"][0]
    base = game_page(base)
    page.goto(base + scenario.get("start", "/"))
    page.evaluate(
        "s => window.__demo.set(s)",
        {"caption": first.get("caption", ""), "card": first.get("card")},
    )
    page.wait_for_load_state("load")
    for n, scene in enumerate(scenario["scenes"], 1):
        scene = expand(scene, context_vars)
        page.evaluate(
            "s => window.__demo.set(s)",
            {"caption": scene.get("caption", ""), "card": scene.get("card")},
        )
        start = time.monotonic() - t0
        try:
            for action in scene.get("actions") or []:
                run_action(page, base, action)
            page.wait_for_timeout(float(scene.get("hold", 2.5)) * 1000)
        except Exception as error:  # noqa: BLE001 - any Playwright failure ends the run the same way
            shot = run.parent / f"failed-scene-{n}.png"
            page.screenshot(path=str(shot))
            failure = f"scene {n} ({scene.get('caption') or scene.get('card')!r}): {error}\nscreenshot: {shot}"
            timings.append({"start": start, "end": time.monotonic() - t0, "scene": scene})
            break
        timings.append({"start": start, "end": time.monotonic() - t0, "scene": scene})
    return failure


def record_window(
    scenario: dict, base: str, window_exe: str, setup_run: Path, home: Path, context_vars: dict
) -> Filmed:
    """As record, in the desktop window filmed by ffmpeg (window_film.py)."""
    import window_film
    from playwright.sync_api import sync_playwright

    size = scenario.get("viewport") or {"width": 1440, "height": 860}
    theme = scenario.get("theme", "dark")
    timings: list[dict] = []
    problems: list[str] = []
    sounds = PageSounds(setup_run.parent)
    exe = window_film.find_exe(window_exe or None)
    # The window is frameless (its caption is the page's title bar, as in a browser's take): the
    # size asked is the whole window.
    window_film.place(home, size["width"], size["height"])
    window, cdp = window_film.open_window(exe, base, home, setup_run)
    film = window_film.Film(setup_run / "window.mkv", setup_run / "ffmpeg.log", window.pid)
    try:
        with sync_playwright() as p:
            window_film.wait_for_page(cdp, base)
            browser = p.chromium.connect_over_cdp(cdp)
            context, page = window_film.server_page(browser, base)
            context.add_init_script(f'localStorage.setItem("asset-workbench:theme", "{theme}")')
            context.add_init_script(OVERLAY_JS)
            sounds.watch(context)
            watch(page, problems)
            # The init scripts run from the next load: the page is already loaded in the window.
            page.reload(wait_until="load")
            page.wait_for_function("() => !!window.__demo", timeout=15000)
            page.bring_to_front()
            t0 = film.start()
            t0_of_day = time.time() - (time.monotonic() - t0)
            failure = drive(page, scenario, base, setup_run, context_vars, timings, t0)
            film.stop()
            browser.close()
    finally:
        film.stop()
        window.kill()
    return Filmed(film.path, timings, problems, failure, sounds, t0_of_day)


class Setup(NamedTuple):
    """What a recording starts from: the scenario, where it writes, the app's home and project."""

    scenario: dict
    path: Path
    slug: str
    out: Path
    mp4: Path
    run: Path
    home: Path
    settings: dict
    project: Path
    browser: str


def prepare(args) -> Setup:
    """Check what a recording needs and lay its folders out; a UsageError says what is missing."""
    scenario_path = args.scenario.resolve()
    scenario = load_scenario(scenario_path)
    slug = scenario.get("slug") or scenario_path.parent.name
    out = (args.output or scenario_path.parent / "out").resolve()
    mp4 = out / f"{slug}.mp4"
    if mp4.exists() and not args.force:
        raise UsageError(f"{mp4} exists; pass --force to record over it")
    if not shutil.which("ffmpeg"):
        raise UsageError("ffmpeg is not on PATH")
    browser_exe = find_browser()
    if browser_exe is None:
        raise UsageError("no Chrome, Edge or Chromium found; set CHROME to one")

    run = out / "run"
    if run.exists():
        shutil.rmtree(run)
    run.mkdir(parents=True)
    for stale in out.glob("failed-scene-*.png"):
        stale.unlink()
    home, settings = make_home(run, scenario.get("theme", "dark"))
    if scenario.get("features"):
        switch_features(home, settings, scenario["features"])
    if scenario.get("needs_comfy", True):
        check_comfy(settings.get("comfy_host") or "http://127.0.0.1:8188")
    project = seed_project(scenario.get("project"), run)
    return Setup(scenario, scenario_path, slug, out, mp4, run, home, settings, project, browser_exe)


def timeline(timings: list[dict]) -> tuple[list[tuple[float, float, float]], list[dict], float]:
    """The video's cuts, its scenes as they stand in it, and its length."""
    segments, scenes, clock = [], [], 0.0
    for n, timing in enumerate(timings):
        start = timing["start"]
        end = timings[n + 1]["start"] if n + 1 < len(timings) else timing["end"]
        speed = float(timing["scene"].get("speed", 1))
        length = (end - start) / speed
        segments.append((start, end, speed))
        scenes.append(
            {
                "caption": timing["scene"].get("caption"),
                "card": timing["scene"].get("card"),
                "start": round(clock, 3),
                "end": round(clock + length, 3),
                "speed": speed,
                "recorded_seconds": round(end - start, 3),
            }
        )
        clock += length
    return segments, scenes, clock


def manifest_of(
    setup: Setup, scenes: list[dict], sounds: list, problems: list, failure, length
) -> dict:
    mp4 = setup.mp4
    vtt, srt = mp4.with_suffix(".vtt"), mp4.with_suffix(".srt")
    return {
        "source": str(setup.path.relative_to(REPO))
        if setup.path.is_relative_to(REPO)
        else str(setup.path),
        "settings": {
            "viewport": setup.scenario.get("viewport") or {"width": 1440, "height": 860},
            "theme": setup.scenario.get("theme", "dark"),
            "comfy_host": setup.settings.get("comfy_host"),
            "llm_model": setup.settings.get("llm_model"),
            "browser": setup.browser,
        },
        "video": mp4.name,
        "subtitles": [vtt.name, srt.name],
        "duration": length,
        "complete": failure is None,
        "scenes": scenes,
        "sounds": sounds,
        "problems": problems,
    }


def report(setup: Setup, scenes: list[dict], manifest: dict, problems: list) -> None:
    for n, scene in enumerate(scenes, 1):
        speed = f"  x{scene['speed']:g}" if scene["speed"] != 1 else ""
        label = scene["caption"] or scene["card"].splitlines()[0]
        print(
            f"  {n:>2}  {stamp(scene['start'], '.')[3:]}-{stamp(scene['end'], '.')[3:]}{speed}  {label}"
        )
    print(
        f"recorded {len(scenes)} of {len(setup.scenario['scenes'])} scenes, {manifest['duration']:.1f}s"
    )
    for sound in manifest["sounds"]:
        print(f"sound {stamp(sound['at'], '.')[3:]}  {sound['seconds']:.1f}s  {sound['file']}")
    for problem in problems:
        print(f"note: the page reported {problem}")
    print(f"written to {setup.mp4}")


def film(setup: Setup, args) -> Filmed:
    """Start the app, drive the browser through the scenes, stop the app."""
    process, base = start_app(setup.project, setup.home, setup.run, setup.scenario.get("stage"))
    context_vars = {"project": setup.project, "repo": REPO, "base": base}
    try:
        if args.window is not None:
            import window_film

            try:
                return record_window(
                    setup.scenario, base, args.window, setup.run, setup.home, context_vars
                )
            except window_film.WindowError as error:
                raise UsageError(str(error)) from error
        return record(
            setup.scenario,
            base,
            setup.browser,
            setup.run,
            args.headed,
            {"project": setup.project, "repo": REPO, "base": base},
        )
    finally:
        process.terminate()
        process.wait(timeout=10)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        setup = prepare(args)
        webm, timings, problems, failure, heard, t0 = film(setup, args)
    except UsageError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if not timings:
        print(f"error: {failure or 'nothing was recorded'}", file=sys.stderr)
        return 1

    # The video starts where the first scene does: before that is a blank page loading.
    segments, scenes, clock = timeline(timings)
    try:
        width = (setup.scenario.get("viewport") or {"width": 1440})["width"]
        encode(webm, setup.mp4, segments, width if args.window is not None else None)
    except StepError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    mp4 = setup.mp4
    write_subtitles(scenes, mp4.with_suffix(".vtt"), mp4.with_suffix(".srt"))
    if args.keep_webm:
        shutil.copy2(webm, setup.out / f"{setup.slug}.webm")

    sounds = heard.place(webm, segments, t0)
    problems += heard.problems
    real = duration(mp4)
    manifest = manifest_of(
        setup, scenes, sounds, problems, failure, real if real is not None else round(clock, 3)
    )
    (setup.out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    report(setup, scenes, manifest, problems)
    if failure:
        print(f"error: {failure}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
