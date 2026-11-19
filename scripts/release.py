#!/usr/bin/env python3
"""Release Smidja Studio: raise the version, cut the changelog, build the setup, tag and publish.

    python scripts/release.py 1.0.1 --dry-run   # everything up to the tag, then put the files back
    python scripts/release.py 1.0.1             # the release: asks before it tags and publishes

From the repo root, on a clean, pushed main. Standard library only; needs git, uv, PowerShell and
what `apps/asset-workbench/installer/build.ps1` needs, and for publishing an authenticated `gh`.
The notes are the version's CHANGELOG section, which the app's update check shows too. The
steps and why: CONTRIBUTING.md, Releasing.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "apps" / "asset-workbench" / "installer"
BUILD = INSTALLER / "build"
CHANGELOG = "CHANGELOG.md"
TAG_PREFIX = "asset-workbench-v"
# The workbench-mcp binary names its own version. The projects at the app's version move with it;
# a lib that keeps its own (workbench-agent, workbench-llm, workbench-websearch) is left alone.
GO_VERSION = Path("apps/workbench-mcp/cmd/workbench-mcp/main.go")
PROJECT_GLOBS = (
    "apps/*/pyproject.toml",
    "libs/*/pyproject.toml",
    "tools/*/pyproject.toml",
    "schemas/*/pyproject.toml",
)
VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.]+))?$")
LOCAL_PACKAGE = re.compile(
    r'(?P<head>\[\[package\]\]\nname = "(?P<name>[^"]+)"\nversion = ")(?P<version>[^"]+)'
    r'(?P<tail>"\nsource = \{ (?:editable|directory|virtual) = )'
)
HEADING = re.compile(r"^## (.+)$", re.M)
PENDING = "not tagged yet"
NOTES_LIMIT = 120_000  # GitHub refuses a release body over 125,000 characters
# The proxy inspects TLS; git's own OpenSSL does not know its root (memory, release review).
PUSH = ["git", "-c", "http.sslBackend=schannel", "push"]


class Refused(Exception):
    """A release that must not go on, and the sentence that says why."""


def run(args: list[str], cwd: Path = ROOT) -> str:
    done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0:
        raise Refused(f"{' '.join(args)} failed:\n{done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip()


def say(line: str) -> None:
    print(f"-- {line}", flush=True)


# -- the version --------------------------------------------------------------------------


def parse_version(text: str) -> tuple[int, int, int, str]:
    found = VERSION.match(text)
    if not found:
        raise Refused(f"{text!r} is not a version (1.2.3 or 1.2.3-rc.1)")
    major, minor, patch, pre = found.groups()
    return int(major), int(minor), int(patch), pre or ""


def is_prerelease(version: str) -> bool:
    return bool(parse_version(version)[3])


def check_newer(version: str, current: str) -> None:
    """Equal is allowed: the first release ships the version the projects already carry."""
    if parse_version(version)[:3] < parse_version(current)[:3]:
        raise Refused(f"{version} is older than the projects' {current}")


def project_files(root: Path) -> list[Path]:
    return sorted(path for pattern in PROJECT_GLOBS for path in root.glob(pattern))


def current_version(root: Path) -> str:
    return version_of(root / "apps" / "asset-workbench" / "pyproject.toml")


def bump_text(text: str, pattern: str, version: str, where: Path) -> str:
    """Replace the first `<pattern> = "..."` line; a file without one is refused, not skipped."""
    new, count = re.subn(
        rf'^({pattern} = )"[^"]*"', rf'\g<1>"{version}"', text, count=1, flags=re.M
    )
    if count != 1:
        raise Refused(f"{where} has no {pattern} line")
    return new


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def version_of(path: Path, pattern: str = "version") -> str:
    found = re.search(rf'^{pattern} = "([^"]*)"', path.read_text(encoding="utf-8"), re.M)
    if not found:
        raise Refused(f"{path} has no {pattern} line")
    return found.group(1)


def in_step(root: Path, current: str) -> list[Path]:
    """The files that carry the app's version and move with it: projects and the MCP binary."""
    projects = [path for path in project_files(root) if version_of(path) == current]
    go = root / GO_VERSION
    return [*projects, *([go] if version_of(go, "const Version") == current else [])]


def bump(root: Path, version: str, current: str) -> list[Path]:
    """Write the version into every file in step with the app; answer the files written."""
    files = in_step(root, current)
    for path in files:
        pattern = "const Version" if path.suffix == ".go" else "version"
        write(path, bump_text(path.read_text(encoding="utf-8"), pattern, version, path))
    return files


def lock_files(root: Path) -> list[Path]:
    return [
        path.parent / "uv.lock"
        for path in project_files(root)
        if (path.parent / "uv.lock").exists()
    ]


def relock_text(text: str, names: set[str], current: str, version: str) -> str:
    """Raise the version of each local project (editable, directory) a uv.lock names.

    Edited in place rather than by `uv lock`, which rewrites the older locks whole (upload
    times, a revision); `uv lock --check` then says whether uv agrees.
    """

    def raise_one(found: re.Match[str]) -> str:
        if found["name"] not in names or found["version"] != current:
            return found[0]
        return f"{found['head']}{version}{found['tail']}"

    return LOCAL_PACKAGE.sub(raise_one, text)


def relock(root: Path, names: set[str], current: str, version: str) -> list[Path]:
    """Raise the local projects in every uv.lock, check each with uv; answer the locks."""
    locks = lock_files(root)
    for lock in locks:
        write(lock, relock_text(lock.read_text(encoding="utf-8"), names, current, version))
    for lock in locks:
        run(["uv", "lock", "--check", "--quiet"], cwd=lock.parent)
    return locks


def project_name(path: Path) -> str:
    return version_of(path, "name")


# -- the changelog ------------------------------------------------------------------------


def sections(text: str) -> list[tuple[str, int, int, int]]:
    """Each `## ` section: its title, where its heading starts, where its body starts and ends."""
    found = list(HEADING.finditer(text))
    ends = [match.start() for match in found[1:]] + [len(text)]
    return [
        (m.group(1).strip(), m.start(), m.end(), end) for m, end in zip(found, ends, strict=True)
    ]


def find_section(text: str, title: str) -> tuple[str, int, int, int] | None:
    return next((s for s in sections(text) if s[0] == title), None)


def cut_changelog(text: str, version: str, day: str) -> tuple[str, str]:
    """Date the version's section and answer (the new changelog, the release notes).

    A section `## <version> — not tagged yet` written ahead (the first release) is dated as it
    stands, once Unreleased has been folded into it by hand. Otherwise Unreleased becomes the
    version's section and an empty Unreleased goes above it.
    """
    if any(title.split(" ")[0] == version and PENDING not in title for title, *_ in sections(text)):
        raise Refused(f"{CHANGELOG} already has a {version} section")
    unreleased = find_section(text, "Unreleased")
    if unreleased is None:
        raise Refused(f"{CHANGELOG} has no '## Unreleased' section")
    _, head, body, end = unreleased
    waiting = text[body:end].strip()
    pending = find_section(text, f"{version} — {PENDING}")
    if pending is not None:
        if waiting:
            raise Refused(
                f"fold {CHANGELOG}'s Unreleased into its {version} section first, then empty it"
            )
        _, p_head, p_body, p_end = pending
        dated = f"## {version} — {day}"
        return text[:p_head] + dated + text[p_body:], text[p_body:p_end].strip()
    if not waiting:
        raise Refused(f"{CHANGELOG}'s Unreleased is empty: nothing to release")
    cut = f"## Unreleased\n\n## {version} — {day}\n\n{waiting}\n\n"
    return text[:head] + cut + text[end:], waiting


def notes_text(changes: str, version: str) -> str:
    """The release body: what changed, then how to install the setup that is not signed."""
    setup = setup_name(version)
    footer = (
        f"\n\n---\n\n**Install:** download `{setup}` and run it; no admin rights needed. "
        "An installed copy updates itself from settings › updates.\n\n"
        "The setup is not code-signed yet, so Windows SmartScreen says *Windows protected your PC*: "
        "choose *More info*, then *Run anyway*. "
        f"`{setup}.sha256` holds its SHA-256 (`Get-FileHash {setup}`) to check the download."
    )
    notes = changes + footer
    if len(notes) > NOTES_LIMIT:
        raise Refused(f"the {version} notes are {len(notes):,} characters; GitHub takes 125,000")
    return notes


# -- checks before anything is written ----------------------------------------------------


def preflight(version: str, publish: bool) -> None:
    check_newer(version, current_version(ROOT))
    if run(["git", "status", "--porcelain"]):
        raise Refused("the working tree is not clean: commit or put aside what is there")
    tag = TAG_PREFIX + version
    if run(["git", "tag", "--list", tag]):
        raise Refused(f"tag {tag} already exists")
    if not publish:
        return
    if run(["git", "branch", "--show-current"]) != "main":
        raise Refused("a release is made from main")
    run(["git", "-c", "http.sslBackend=schannel", "fetch", "--quiet", "origin", "main", "--tags"])
    if run(["git", "rev-parse", "HEAD"]) != run(["git", "rev-parse", "origin/main"]):
        raise Refused("main and origin/main differ: push or pull first")
    if run(["git", "tag", "--list", tag]):
        raise Refused(f"tag {tag} already exists on origin")
    run(["gh", "auth", "status"])


# -- the build ----------------------------------------------------------------------------


def setup_name(version: str) -> str:
    return f"SmidjaStudio-Setup-{version}.exe"


def build(version: str, reuse: bool) -> tuple[Path, Path]:
    setup = BUILD / setup_name(version)
    digest = setup.with_name(setup.name + ".sha256")
    if not reuse:
        say("building the setup (installer/build.ps1), several minutes")
        script = str(INSTALLER / "build.ps1")
        args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]
        if subprocess.run(args, cwd=INSTALLER).returncode != 0:
            raise Refused("installer/build.ps1 failed")
    check_digest(setup, digest)
    return setup, digest


def check_digest(setup: Path, digest: Path) -> None:
    if not setup.exists() or not digest.exists():
        raise Refused(f"{setup.name} or its .sha256 is missing from {setup.parent}")
    expected = digest.read_text(encoding="ascii").split()[0].lower()
    actual = hashlib.sha256(setup.read_bytes()).hexdigest()
    if actual != expected:
        raise Refused(f"{setup.name} has SHA-256 {actual}, its .sha256 says {expected}")


# -- tag, push, publish, check ------------------------------------------------------------


def confirm(version: str) -> None:
    answer = input(f"Tag {TAG_PREFIX}{version}, push it and publish the release? Type yes: ")
    if answer.strip().lower() != "yes":
        raise Refused(
            "not published; the release commit is on main, unpushed (git reset --hard HEAD~1 undoes it)"
        )


def publish(version: str, setup: Path, digest: Path, notes: Path) -> None:
    tag = TAG_PREFIX + version
    run(["git", "tag", "--annotate", tag, "--message", f"Smidja Studio {version}"])
    say(f"pushing main and {tag}")
    run([*PUSH, "origin", "main", tag])
    args = ["gh", "release", "create", tag, str(setup), str(digest), "--verify-tag"]
    args += ["--title", f"Smidja Studio {version}", "--notes-file", str(notes)]
    if is_prerelease(version):
        args.append("--prerelease")
    say("publishing the GitHub release")
    print(run(args))


def verify(version: str) -> None:
    """What the app's update check needs: the setup and its .sha256 on the release, and latest."""
    tag = TAG_PREFIX + version
    release = json.loads(run(["gh", "release", "view", tag, "--json", "assets"]))
    names = {asset["name"] for asset in release["assets"]}
    wanted = {setup_name(version), setup_name(version) + ".sha256"}
    if not wanted <= names:
        raise Refused(f"the release lacks {', '.join(sorted(wanted - names))}")
    if not is_prerelease(version):
        latest = run(["gh", "api", "repos/{owner}/{repo}/releases/latest", "--jq", ".tag_name"])
        if latest != tag:
            raise Refused(
                f"releases/latest is {latest}, not {tag}: the update check will not offer it"
            )


# -- the run ------------------------------------------------------------------------------


def prepare(version: str, touched: list[Path]) -> str:
    """Raise the version and cut the changelog, adding each file written to `touched` as it
    goes (so a failure halfway can put them back); answer the notes."""
    log = ROOT / CHANGELOG
    day = datetime.date.today().isoformat()
    text, changes = cut_changelog(log.read_text(encoding="utf-8"), version, day)
    notes = notes_text(changes, version)
    current = current_version(ROOT)
    say(f"raising the projects at {current} to {version}")
    moving = in_step(ROOT, current)
    names = {project_name(path) for path in moving if path.suffix == ".toml"}
    touched += [*moving, *lock_files(ROOT)]
    bump(ROOT, version, current)
    say("raising them in every uv.lock (uv lock --check)")
    relock(ROOT, names, current, version)
    touched.append(log)
    write(log, text)
    return notes


def restore(paths: list[Path]) -> None:
    run(["git", "checkout", "--", *(str(path.relative_to(ROOT)) for path in paths)])


def release(version: str, dry_run: bool, reuse: bool) -> None:
    preflight(version, publish=not dry_run)
    touched: list[Path] = []
    try:
        notes = prepare(version, touched)
        BUILD.mkdir(parents=True, exist_ok=True)
        notes_file = BUILD / f"release-notes-{version}.md"
        write(notes_file, notes)
        say(f"notes: {notes_file}")
        setup, digest = build(version, reuse)
    except BaseException:
        restore(touched)
        raise
    if dry_run:
        restore(touched)
        say(f"dry run: {setup.name} ready, notes written; every file is put back")
        return
    run(["git", "add", "--", *(str(path.relative_to(ROOT)) for path in touched)])
    run(["git", "commit", "--quiet", "--message", f"Release {version}"])
    confirm(version)
    publish(version, setup, digest, notes_file)
    verify(version)
    say(f"released {TAG_PREFIX}{version}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("version", help="the new version, e.g. 1.0.1 (1.0.1-rc.1 is a prerelease)")
    parser.add_argument(
        "--dry-run", action="store_true", help="build and write the notes, then put every file back"
    )
    parser.add_argument(
        "--reuse-build", action="store_true", help="use the setup already in installer/build/"
    )
    args = parser.parse_args(argv)
    try:
        release(args.version, args.dry_run, args.reuse_build)
    except Refused as refusal:
        print(f"release refused: {refusal}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
