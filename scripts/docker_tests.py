#!/usr/bin/env python3
"""Run one project's tests (or any part of them) in the Docker test runner.

    python scripts/docker_tests.py apps/asset-workbench tests/e2e/frames/test_edit_resize.py -x
    python scripts/docker_tests.py libs/workbench-export
    python scripts/docker_tests.py --host apps/asset-workbench -m ui     # here, not in Docker

Everything after the project goes to `uv run pytest` untouched; a Go project (a go.mod, no
pyproject.toml, such as apps/workbench-mcp) runs its `test.sh` instead, which hands them to
`go test`. The runner is
docker/tests/Dockerfile: built once (with the host's root certificates), then each run is a
fresh container with the working tree streamed in (tracked and untracked files, not ignored
ones), so the host's antivirus never sees what the tests make. Without a Docker engine it runs
here and says so. affected-tests.py runs its plan through the same helpers. Standard library
only.
"""

import hashlib
import io
import shlex
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# The Docker test runner. Its venvs and uv's cache live in volumes, so a run after the first
# only syncs what changed; each project's venv sits at its own path under /venvs. The venvs are
# this checkout's own: worktrees on other lockfiles run at the same time, and one shared venv
# was re-synced under a running suite. uv's cache is shared (uv locks it).
DOCKERFILE = ROOT / "docker" / "tests" / "Dockerfile"
CHECKOUT = hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:10]
VOLUMES = (f"smidja-tests-venvs-{CHECKOUT}:/venvs", "smidja-tests-cache:/cache")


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


def docker_image():
    """The runner's tag, built first when this Dockerfile and these roots have none yet."""
    roots = host_roots()
    # Line endings left out: a checkout may have it in CRLF, the same recipe.
    recipe = DOCKERFILE.read_bytes().replace(b"\r\n", b"\n")
    tag = "smidja-tests:" + hashlib.sha256(recipe + roots.encode()).hexdigest()[:12]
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


def in_docker(image, project, cmd, workers="2"):
    """`cmd` in a fresh runner with the tree unpacked under /repo, run from `project`."""
    script = f"tar -xf - -C /repo && cd /repo/{project} && exec {shlex.join(cmd)}"
    return [
        "docker", "run", "--rm", "-i", "--ipc=host",
        *(arg for volume in VOLUMES for arg in ("-v", volume)),
        "-e", f"UV_PROJECT_ENVIRONMENT=/venvs/{project}",
        "-e", f"AW_TEST_WORKERS={workers}",
        image, "sh", "-c", script,
    ]  # fmt: skip


def test_command(project, args):
    """How `project`'s tests run: pytest for a uv project, its test.sh for a Go one."""
    if (ROOT / project / "pyproject.toml").is_file():
        return ["uv", "run", "pytest", *args]
    if (ROOT / project / "go.mod").is_file() and (ROOT / project / "test.sh").is_file():
        return ["sh", "test.sh", *args]
    raise SystemExit(f"[docker] no project at {project} (a folder like apps/asset-workbench)")


def run(project, args, host=False):
    """`project`'s tests with `args`, in the runner unless `host`; their exit code."""
    cmd = test_command(project, args)
    if not host and not docker_ready():
        print("[docker] no Docker engine answers: the tests run on this machine", flush=True)
        host = True
    if host:
        return subprocess.run(cmd, cwd=ROOT / project).returncode
    image = docker_image()
    return subprocess.run(in_docker(image, project, cmd), input=tree_tar()).returncode


def main(argv):
    host = "--host" in argv[:1]
    rest = argv[1:] if host else argv
    if not rest or rest[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if rest else 2
    return run(rest[0].strip("/\\").replace("\\", "/"), rest[1:], host)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
