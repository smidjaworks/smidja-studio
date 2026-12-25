#!/usr/bin/env python3
"""Run one project's tests (or any part of them) in the Docker test runner.

    python scripts/docker_tests.py apps/asset-workbench tests/e2e/frames/test_edit_resize.py -x
    python scripts/docker_tests.py libs/workbench-export
    python scripts/docker_tests.py --host apps/asset-workbench -m ui     # here, not in Docker
    python scripts/docker_tests.py --out out/atlas apps/asset-workbench tests/atlas

    python scripts/docker_tests.py --prune               # the volumes of checkouts that are gone
    python scripts/docker_tests.py --prune --remove      # and remove them

`--out DIR` (first, or after --host) mounts DIR, made if missing, at /out in the container and
names it in AW_ATLAS_OUT: the one way a run hands files back (the design atlas's captures).

Everything after the project goes to `uv run pytest` untouched; a Go project (a go.mod, no
pyproject.toml, such as apps/workbench-mcp) runs its `test.sh` instead, which hands them to
`go test`. The runner is
docker/tests/Dockerfile: built once (with the host's root certificates), then each run is a
fresh container with the working tree streamed in (tracked and untracked files, not ignored
ones), so the host's antivirus never sees what the tests make. Without a Docker engine it runs
nothing and says so; `--host`, first, runs the tests here. affected-tests.py runs its plan through the same helpers. Standard library
only.

A run is kept from taking the machine: its container gets AW_TEST_CPUS cores (3), and one runs
at a time, whichever checkout started it; the next waits and says what for. pytest's cache is
kept per checkout, so `--lf` reruns what failed in the last run.
"""

import hashlib
import io
import os
import shlex
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# The Docker test runner. Its venvs and uv's cache live in volumes, so a run after the first
# only syncs what changed; each project's venv sits at its own path under /venvs. The venvs are
# this checkout's own: worktrees on other lockfiles run at the same time, and one shared venv
# was re-synced under a running suite. uv's cache is shared (uv locks it).
DOCKERFILE = ROOT / "docker" / "tests" / "Dockerfile"
VENVS = "smidja-tests-venvs-"


def venvs_volume(checkout):
    """The volume of the checkout at this path: its name says it only as a hash, its label
    `checkout` in full (label_volume)."""
    return VENVS + hashlib.sha256(str(checkout).lower().encode()).hexdigest()[:10]


VOLUMES = (f"{venvs_volume(ROOT)}:/venvs", "smidja-tests-cache:/cache")


# The runner's image, and the name every run's container takes: Docker gives a name to one
# container at a time, so two runs that both saw none running cannot both start.
IMAGE = "smidja-tests"
CONTAINER = "smidja-tests-run"
# What `docker run` answers when the container could not be started at all.
NOT_STARTED = 125

NO_DOCKER = """
[docker] no Docker engine answers, so nothing was run.
  Start Docker Desktop and run this again, or pass --host (to docker_tests.py, first) to run the
  tests on this machine (slower under an antivirus, and heavy on sockets: close what else is
  running first)."""


def cpus():
    """The cores a run may use at most (AW_TEST_CPUS, 3 by default), never more than there are."""
    return f"{min(float(os.environ.get('AW_TEST_CPUS') or 3), os.cpu_count() or 1):g}"


def docker_ready():
    """Whether a Docker engine answers (the CLI alone is not enough)."""
    if not shutil.which("docker"):
        return False
    probe = subprocess.run(
        ["docker", "info", "--format", "{{.OSType}}"], capture_output=True, text=True
    )
    return probe.returncode == 0 and probe.stdout.strip() == "linux"


def host_roots():
    """The host's trusted root certificates as PEM: on Windows the system store (a
    TLS-inspecting scanner's root lives there only), elsewhere the default bundle."""
    if sys.platform == "win32":
        ders = {der for der, enc, _ in ssl.enum_certificates("ROOT") if enc == "x509_asn"}
        return "".join(ssl.DER_cert_to_PEM_cert(der) for der in sorted(ders))
    cafile = ssl.get_default_verify_paths().cafile
    return Path(cafile).read_text(encoding="ascii") if cafile and Path(cafile).is_file() else ""


def label_volume():
    """Make this checkout's volume with its path on it, so --prune knows whose it is; one that is
    there already stays as it is."""
    made = ["docker", "volume", "create", "--label", f"checkout={ROOT}", venvs_volume(ROOT)]
    subprocess.run(made, capture_output=True)


def docker_image():
    """The runner's tag, built first when this Dockerfile and these roots have none yet."""
    label_volume()
    roots = host_roots()
    # Line endings left out: a checkout may have it in CRLF, the same recipe.
    recipe = DOCKERFILE.read_bytes().replace(b"\r\n", b"\n")
    tag = f"{IMAGE}:" + hashlib.sha256(recipe + roots.encode()).hexdigest()[:12]
    if subprocess.run(["docker", "image", "inspect", tag], capture_output=True).returncode == 0:
        return tag
    print(
        f"\n[docker] building {tag} (once per change of {DOCKERFILE.relative_to(ROOT).as_posix()})",
        flush=True,
    )
    with tempfile.TemporaryDirectory() as context:
        shutil.copy(DOCKERFILE, Path(context) / "Dockerfile")
        Path(context, "host-roots.pem").write_text(roots, encoding="ascii", newline="\n")
        if subprocess.run(["docker", "build", "-q", "-t", tag, context]).returncode != 0:
            raise SystemExit("[docker] the test image did not build")
    return tag


def tree_tar():
    """The working tree as a tar: tracked and untracked files, not what .gitignore names."""
    listed = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    names = subprocess.run(listed, cwd=ROOT, capture_output=True, check=True).stdout
    names = names.decode("utf-8").split("\0")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for name in names:
            path = ROOT / name
            if name and path.is_file():  # a deleted but tracked file is not there
                tar.add(path, arcname=name, recursive=False)
    return buffer.getvalue()


def in_docker(image, project, cmd, workers="2", out=None):
    """`cmd` in a fresh runner with the tree unpacked under /repo, run from `project`; `out`, a
    host folder, mounted at /out and named in AW_ATLAS_OUT."""
    # After the tree, stdin stays open while this script lives (run_boxed). When it ends (a run
    # stopped, its window closed) everything in the container is killed, so none runs on unseen
    # and keeps the others waiting.
    script = (
        "tar -xf - -C /repo && exec 3<&0 && { (cat <&3 >/dev/null; kill -9 -1) & } && exec 3<&- &&"
        f" cd /repo/{project} && exec {shlex.join(cmd)} </dev/null"
    )
    mounts = [*VOLUMES, f"{Path(out).resolve()}:/out"] if out else VOLUMES
    return [
        "docker", "run", "--rm", "-i", "--ipc=host", "--name", CONTAINER, "--cpus", cpus(),
        *(arg for volume in mounts for arg in ("-v", volume)),
        *(["-e", "AW_ATLAS_OUT=/out"] if out else []),
        *(["-e", f"AW_ATLAS_ONLY={os.environ['AW_ATLAS_ONLY']}"] if os.environ.get("AW_ATLAS_ONLY") else []),
        "-e", f"UV_PROJECT_ENVIRONMENT=/venvs/{project}",
        "-e", f"AW_TEST_WORKERS={workers}",
        "-e", "AW_TEST_BUNDLE",  # as it is here, when it is set (tests/e2e/page_bundle.py)
        # Outlives the container, in this checkout's volume: what --lf reads.
        "-e", f"PYTEST_ADDOPTS=-o cache_dir=/venvs/.pytest_cache/{project}",
        # So do the compiled modules and pytest's rewritten test files: the tree is unpacked in the
        # same place with its files' own times, so each stays good until its file changes.
        "-e", "PYTHONPYCACHEPREFIX=/venvs/.pycache",
        image, "sh", "-c", script,
    ]  # fmt: skip


def running():
    """The test container that runs now, whichever checkout started it, as `name (Up 5 minutes)`;
    None when there is none."""
    listed = ["docker", "ps", "--format", "{{.Image}}\t{{.Names}} ({{.Status}})"]
    rows = subprocess.run(listed, capture_output=True, text=True).stdout.splitlines()
    return next((row.split("\t")[1] for row in rows if row.startswith(f"{IMAGE}:")), None)


def wait_for_turn(every=5):
    """Return once no test container runs; says once which one is waited for."""
    said = False
    while other := running():
        if not said:
            print(f"[docker] waiting for another test run to end: {other}", flush=True)
            said = True
        time.sleep(every)


def _fed(command, tree):
    """Run `command` with `tree` on its stdin, left open until it ends; its exit code."""
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        try:
            process.stdin.write(tree)
            process.stdin.flush()
        except OSError:
            pass  # it ended before it read the tree: its exit code says why
        code = process.wait()
        try:
            process.stdin.close()
        except OSError:
            pass
    return code


def run_boxed(command, tree, tries=5):
    """Run `in_docker`'s command with the tree on its stdin, when its turn comes; its exit code."""
    while True:
        wait_for_turn()
        code = _fed(command, tree)
        if code != NOT_STARTED:
            return code
        # Another run took the name between the look and the start: wait for that one. One that is
        # still starting or going away holds the name and is not listed as running, so a start
        # that failed with none running is tried again before it counts.
        if not running():
            tries -= 1
            if not tries:
                # A run stopped just as it started leaves its container behind, never started.
                print(
                    f"[docker] no start in {CONTAINER}'s name: when `docker ps -a` shows it as"
                    f" Created and no run is starting, `docker rm {CONTAINER}` frees it",
                    flush=True,
                )
                return code
            time.sleep(2)


def test_command(project, args):
    """How `project`'s tests run: pytest for a uv project, its test.sh for a Go one."""
    if (ROOT / project / "pyproject.toml").is_file():
        return ["uv", "run", "pytest", *args]
    if (ROOT / project / "go.mod").is_file() and (ROOT / project / "test.sh").is_file():
        return ["sh", "test.sh", *args]
    raise SystemExit(f"[docker] no project at {project} (a folder like apps/asset-workbench)")


def run(project, args, host=False, out=None):
    """`project`'s tests with `args`, in the runner unless `host`; their exit code. `out` is a
    host folder the run may write into (AW_ATLAS_OUT)."""
    cmd = test_command(project, args)
    if out:
        Path(out).mkdir(parents=True, exist_ok=True)
    if not host and not docker_ready():
        print(NO_DOCKER, flush=True)
        return 2
    if host:
        env = {**os.environ, "AW_ATLAS_OUT": str(Path(out).resolve())} if out else None
        return subprocess.run(cmd, cwd=ROOT / project, env=env).returncode
    image = docker_image()
    return run_boxed(in_docker(image, project, cmd, out=out), tree_tar())


def _checkouts():
    """This repository's checkouts that are still there: the clone and its worktrees."""
    listed = ["git", "worktree", "list", "--porcelain"]
    rows = subprocess.run(listed, cwd=ROOT, capture_output=True, encoding="utf-8", check=True)
    folders = [r[len("worktree ") :] for r in rows.stdout.splitlines() if r.startswith("worktree ")]
    return [Path(folder).resolve() for folder in folders if Path(folder).is_dir()]


def _venvs_volumes():
    """Every checkout's volume there is, by name, with the path on its label ("" when it was made
    before volumes had one)."""
    listed = ["docker", "volume", "ls", "--format", '{{.Name}}\t{{.Label "checkout"}}']
    rows = subprocess.run(listed, capture_output=True, encoding="utf-8", check=True).stdout
    named = (row.partition("\t") for row in rows.splitlines())
    return {name: label.strip() for name, _, label in named if name.startswith(VENVS)}


def gone_volumes(volumes, checkouts):
    """Those of ``volumes`` ({name: its checkout's path, "" unknown}) whose checkout is gone: none
    of ``checkouts`` is it, and nothing is at the path on its label."""
    kept = {venvs_volume(checkout) for checkout in checkouts}
    return {
        name: path
        for name, path in volumes.items()
        if name.startswith(VENVS) and name not in kept and not (path and Path(path).is_dir())
    }


def prune(remove=False):
    """List the volumes of checkouts that are gone, and with ``remove`` remove them; an exit code.
    Images, the shared cache and every other volume are left alone."""
    if not docker_ready():
        print("[docker] no Docker engine answers: nothing to look through", flush=True)
        return 2
    gone = gone_volumes(_venvs_volumes(), _checkouts())
    for name, path in sorted(gone.items()):
        print(f"{name}  {path or 'made without a label: of no checkout of this clone'}")
    if not gone:
        print("[docker] no test volume is left of a checkout that is gone")
    elif not remove:
        print(f"[docker] {len(gone)} would go: nothing was removed (--prune --remove removes them)")
    if not remove:
        return 0
    # One a container holds is refused by Docker, and said.
    failed = [n for n in sorted(gone) if subprocess.run(["docker", "volume", "rm", n]).returncode]
    return 1 if failed else 0


def main(argv):
    if argv[:1] == ["--prune"]:
        if argv[1:] not in ([], ["--remove"]):
            print("docker_tests.py --prune takes --remove and nothing else", file=sys.stderr)
            return 2
        return prune(remove=argv[1:] == ["--remove"])
    host = "--host" in argv[:1]
    rest = argv[1:] if host else argv
    out = None
    if rest[:1] == ["--out"] and len(rest) > 1:
        out, rest = rest[1], rest[2:]
    if not rest or rest[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if rest else 2
    return run(rest[0].strip("/\\").replace("\\", "/"), rest[1:], host, out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
