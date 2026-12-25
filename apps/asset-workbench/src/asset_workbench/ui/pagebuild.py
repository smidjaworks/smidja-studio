"""The page's TypeScript, compiled to the JavaScript the browser loads.

The page is migrating from `.js` with JSDoc to `.ts` / `.tsx` one module at a time
(docs/spec/preact-conventions.md, Types). esbuild turns each `.ts` and `.tsx` under
``static/`` into one `.js` under ``compiled/``, at the same relative path, and nothing
else: no bundle, so every module still imports the others by the `.js` URL it always
did, and an untouched `.js` keeps working beside a converted one. The static route
serves a source `.js` first and the compiled one when there is none
(features/core/routes/static.py), so `import { Switch } from "../ui/toggles.js"` reaches
toggles.tsx's output. TSX uses Preact's automatic runtime: esbuild writes
``import { jsx } from "preact/jsx-runtime"``, which index.html's import map resolves to
``vendor/jsx-runtime.module.js``.

``compiled/manifest.json`` records each source's SHA-256 and the recipe (esbuild's
version and flags) it was compiled with. The server checks it on start
(`ensure_built`): when a source changed, a module was added or removed, or the recipe
moved, it compiles again if esbuild can be had (node's npx, or an `esbuild` of the
pinned version on the PATH) and stops with a clear message if it cannot. The installer
compiles before it packs, so an install never needs node.

    uv run asset-workbench-page            # compile what changed (task workbench:page)
    uv run asset-workbench-page --watch    # and again on every save
    uv run asset-workbench-page --check    # exit 1 when out of date

Standard library only; ``compiled/`` is not tracked.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from functools import cache
from pathlib import Path

from asset_workbench.platforms import current as current_platform
from workbench_core.jsonstore import read_json

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
COMPILED = HERE / "compiled"
MANIFEST = "manifest.json"

# Exact, so every machine and the Docker test image compile alike; raise it with the one in
# docker/tests/Dockerfile.
ESBUILD_VERSION = "0.28.2"
FLAGS = (
    "--format=esm",
    "--target=es2022",
    # Keeps a JSON import's `with { type: "json" }`, which the browser needs (lib/nav.ts).
    "--supported:import-attributes=true",
    "--jsx=automatic",
    "--jsx-import-source=preact",
    "--sourcemap=linked",
    "--sources-content=true",
    "--charset=utf8",
    "--log-level=warning",
)
RECIPE = f"esbuild {ESBUILD_VERSION} " + " ".join(FLAGS)
SUFFIXES = (".ts", ".tsx")

# cmd.exe, which runs npx.cmd, takes a line of at most 8191 characters; the entry points go in
# batches that stay well under it.
_LINE = 6000


class PageNotBuilt(RuntimeError):
    """The compiled modules are missing or older than their sources, and esbuild is not here."""


def page_modules(static: Path = STATIC) -> list[Path]:
    """Every module of the page's own, `.js`, `.ts` or `.tsx` (not a declaration, not vendor/):
    what the page's static checks (tests/ui/) read."""
    return sorted(
        path
        for path in static.rglob("*")
        if path.suffix in (".js", *SUFFIXES)
        and not path.name.endswith(".d.ts")
        and path.relative_to(static).parts[0] != "vendor"
        and path.is_file()
    )


def module_source(static: Path, name: str) -> Path | None:
    """The source an import's path names (``ui/toggles.js``): the `.js` itself, or the `.ts` or
    `.tsx` compiled to it; None when there is neither."""
    if not name.endswith(".js"):  # a JSON or CSS import names its file as it is
        return static / name if (static / name).is_file() else None
    stem = name[: -len(".js")]
    for suffix in (".js", *SUFFIXES):
        if (static / (stem + suffix)).is_file():
            return static / (stem + suffix)
    return None


def sources(static: Path = STATIC) -> list[str]:
    """Each `.ts` / `.tsx` module under ``static``, as a POSIX path relative to it."""
    return [
        path.relative_to(static).as_posix()
        for path in page_modules(static)
        if path.suffix in SUFFIXES
    ]


def output_name(source: str) -> str:
    """The compiled file a source becomes: the same path, ending in `.js`."""
    return source.rsplit(".", 1)[0] + ".js"


def digest(path: Path) -> str:
    """A source's SHA-256, as the manifest keeps it."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(compiled: Path) -> dict:
    return read_json(compiled / MANIFEST)


def stale(static: Path = STATIC, compiled: Path = COMPILED) -> list[str]:
    """Why the compiled output does not match the sources; empty when it does."""
    names = sources(static)
    made = _manifest(compiled)
    if not names and not made.get("sources"):
        return []
    if not made:
        return ["nothing is compiled yet"]
    if made.get("recipe") != RECIPE:
        return [f"compiled with {made.get('recipe')}, not {RECIPE}"]
    kept = made.get("sources", {})
    why = [f"{name} is new" for name in names if name not in kept]
    why += [f"{name} is gone" for name in kept if name not in names]
    for name in (name for name in names if name in kept):
        if kept[name] != digest(static / name):
            why.append(f"{name} changed")
        elif not (compiled / output_name(name)).is_file():
            why.append(f"{output_name(name)} is missing")
    return why


def _version(command: list[str]) -> str | None:
    try:
        done = subprocess.run([*command, "--version"], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


@cache
def _npx_esbuild(npx: str) -> list[str]:
    """The pinned esbuild npx fetches, by its own path when that is found: asked for once a
    process, since each start of npx asks the registry and takes seconds. Else through npx."""
    package = f"esbuild@{ESBUILD_VERSION}"
    look = f"{current_platform().programs.look_up} esbuild"
    try:
        done = subprocess.run(
            [npx, "--yes", f"--package={package}", "-c", look],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return [npx, "--yes", package]
    for line in done.stdout.splitlines():
        # npx puts its .bin folder on the PATH; the program itself sits in the platform's package.
        platforms = Path(line.strip()).parent.parent / "@esbuild"
        for program in (*platforms.glob("*/esbuild.exe"), *platforms.glob("*/bin/esbuild")):
            if _version([str(program)]) == ESBUILD_VERSION:
                return [str(program)]
    return [npx, "--yes", package]


def esbuild_command() -> list[str] | None:
    """How to run the pinned esbuild here: one on the PATH when it is that version (the Docker
    image installs it), else the one npx fetches, else None."""
    found = shutil.which("esbuild")
    if found and _version([found]) == ESBUILD_VERSION:
        return [found]
    npx = shutil.which("npx")
    return _npx_esbuild(npx) if npx else None


def _batches(names: list[str]) -> Iterator[list[str]]:
    batch: list[str] = []
    length = 0
    for name in names:
        if batch and length + len(name) + 1 > _LINE:
            yield batch
            batch, length = [], 0
        batch.append(name)
        length += len(name) + 1
    if batch:
        yield batch


def _replace(made: Path, target: Path) -> None:
    """Move one compiled file into place; a server reading the old one on Windows can hold
    it for a moment, so a refused replace is tried again."""
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(20):
        try:
            os.replace(made, target)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)


def _outdated(digests: dict[str, str], compiled: Path) -> list[str]:
    """The sources to compile: nothing is bundled, so each output is its own source's and the
    recipe's alone."""
    made = _manifest(compiled)
    if made.get("recipe") != RECIPE:
        return list(digests)
    kept = made.get("sources", {})
    return [
        name
        for name, now in digests.items()
        if kept.get(name) != now
        or not (compiled / output_name(name)).is_file()
        or not (compiled / (output_name(name) + ".map")).is_file()
    ]


def build(
    command: list[str] | None = None,
    static: Path = STATIC,
    compiled: Path = COMPILED,
    *,
    whole: bool = False,
) -> int:
    """Compile the sources that changed (every one with ``whole``) into ``compiled``, drop what no
    source makes any more, then write the manifest. Answers how many modules were compiled; raises
    CalledProcessError (with esbuild's own words) when one does not compile, leaving the last good
    output."""
    command = command or esbuild_command()
    if command is None:
        raise PageNotBuilt(_NO_ESBUILD)
    # Read before compiling: a source saved meanwhile is then still out of date afterwards.
    digests = {name: digest(static / name) for name in sources(static)}
    changed = list(digests) if whole else _outdated(digests, compiled)
    compiled.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=compiled.parent, prefix=".compiled-") as scratch:
        for batch in _batches(changed):
            done = subprocess.run(
                [*command, *batch, f"--outdir={scratch}", f"--outbase={static}", *FLAGS],
                cwd=static,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if done.returncode != 0:
                raise subprocess.CalledProcessError(
                    done.returncode, done.args, done.stdout, done.stderr
                )
        for name in changed:
            for made in (output_name(name), output_name(name) + ".map"):
                _replace(Path(scratch) / made, compiled / made)
    wanted = {made for name in digests for made in (output_name(name), output_name(name) + ".map")}
    for old in [*compiled.rglob("*.js"), *compiled.rglob("*.js.map")]:
        if old.relative_to(compiled).as_posix() not in wanted:
            old.unlink(missing_ok=True)
    manifest = {"recipe": RECIPE, "sources": digests}
    made = compiled / f".{MANIFEST}.{os.getpid()}"
    made.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    _replace(made, compiled / MANIFEST)
    return len(changed)


_NO_ESBUILD = (
    "the page's TypeScript modules are not compiled, or have changed since they were: compile"
    " them with `task workbench:page` (uv run asset-workbench-page), which"
    f" needs node (npx) or esbuild {ESBUILD_VERSION} on the PATH"
)


def _say(line: str) -> None:
    # stderr, at once: stdout may be a pipe that carries answers (schemas/workbench-api probe_app).
    print(line, file=sys.stderr, flush=True)


def ensure_built(say: Callable[[str], None] = _say) -> None:
    """Compile the page when its output is missing or stale (the server calls this as it
    starts); raises PageNotBuilt when that is needed and esbuild cannot be had."""
    why = stale()
    if not why:
        return
    command = esbuild_command()
    if command is None:
        raise PageNotBuilt(_NO_ESBUILD + f" ({why[0]})")
    say(f"compiling the page's TypeScript ({why[0]})")
    try:
        build(command)
    except subprocess.CalledProcessError as error:
        raise PageNotBuilt(f"the page's TypeScript did not compile:\n{error.stderr}") from error


def watch(say: Callable[[str], None] = _say, every: float = 0.4) -> None:
    """Compile again whenever a source changes, until Ctrl+C. A module that does not compile
    is reported and the last good output kept."""
    command = esbuild_command()
    if command is None:
        raise PageNotBuilt(_NO_ESBUILD)
    say(f"watching {STATIC} (Ctrl+C stops)")
    tried = None
    while True:
        # What the sources look like now; a module that failed is not tried again until it
        # (or another) is saved once more.
        seen = {name: (STATIC / name).stat().st_mtime_ns for name in sources()}
        why = stale() if seen != tried else []
        if why:
            tried = seen
            started = time.perf_counter()
            try:
                count = build(command)
                say(f"{why[0]}: compiled {count} modules in {time.perf_counter() - started:.1f}s")
            except subprocess.CalledProcessError as error:
                say(error.stderr.strip())
        time.sleep(every)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="asset-workbench-page",
        description="Compile the page's .ts and .tsx modules into ui/compiled/.",
    )
    parser.add_argument("--watch", action="store_true", help="compile again on every save")
    parser.add_argument("--check", action="store_true", help="exit 1 when the output is stale")
    parser.add_argument("--force", action="store_true", help="compile every module, changed or not")
    args = parser.parse_args(argv)
    if args.check:
        why = stale()
        for line in why:
            print(line)
        return 1 if why else 0
    try:
        if args.watch:
            try:
                watch()
            except KeyboardInterrupt:
                return 0
        if args.force or stale():
            started = time.perf_counter()
            count = build(whole=args.force)
            print(f"compiled {count} modules in {time.perf_counter() - started:.1f}s")
        else:
            print("the page's compiled modules are up to date")
    except PageNotBuilt as error:
        print(error, file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(error.stderr, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
