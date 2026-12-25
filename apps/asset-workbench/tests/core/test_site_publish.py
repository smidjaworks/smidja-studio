"""scripts/site-publish.py (site/README.md, Publishing): site/ goes onto a remote's gh-pages as
one commit over the last, without its README, with .nojekyll and the domain GitHub wrote; a
dirty checkout and the same site twice push nothing. Run on a throwaway repository and a bare
remote; the guide's own check is build.py's and is left out here."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[4]

if shutil.which("git") is None:
    pytest.skip("git is not on PATH", allow_module_level=True)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "site_publish", REPO / "scripts" / "site-publish.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["site_publish"] = module
    spec.loader.exec_module(module)
    return module


site_publish = _load()


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _commit_all(repo: Path, message: str) -> None:
    _git(repo, "add", "--all")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    _git(tmp_path, "init", "-q", "--bare", str(remote))
    _git(tmp_path, "init", "-q", str(repo))
    _git(repo, "remote", "add", "origin", str(remote))
    (repo / "site" / "assets").mkdir(parents=True)
    (repo / "site" / "index.html").write_text("<!DOCTYPE html>\n", encoding="utf-8")
    (repo / "site" / "assets" / "logo.svg").write_text("<svg/>\n", encoding="utf-8")
    (repo / "site" / "README.md").write_text("# site\n", encoding="utf-8")
    _commit_all(repo, "a site")
    monkeypatch.setattr(site_publish, "check_guide_copy", lambda repo: None)
    monkeypatch.setenv("GIT_COMMITTER_NAME", "t")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "t@t")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "t")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "t@t")
    return repo


def _published(repo: Path) -> list[str]:
    return _git(
        repo,
        "--git-dir",
        str(repo.parent / "remote.git"),
        "ls-tree",
        "-r",
        "--name-only",
        "gh-pages",
    ).split()


def test_the_site_goes_to_gh_pages_without_its_readme(checkout: Path):
    said = site_publish.publish(checkout, "origin", dry_run=False)

    assert said.startswith("published")
    assert _published(checkout) == [".nojekyll", "assets/logo.svg", "index.html"]
    assert _git(checkout, "status", "--porcelain") == ""


def test_the_same_site_again_pushes_nothing(checkout: Path):
    site_publish.publish(checkout, "origin", dry_run=False)

    assert (
        site_publish.publish(checkout, "origin", dry_run=False)
        == "already published, nothing changed"
    )


def test_a_change_is_one_more_commit_over_the_last(checkout: Path):
    site_publish.publish(checkout, "origin", dry_run=False)
    (checkout / "site" / "index.html").write_text("<!DOCTYPE html>\n<p>new</p>\n", encoding="utf-8")
    _commit_all(checkout, "new words")

    site_publish.publish(checkout, "origin", dry_run=False)

    log = _git(
        checkout, "--git-dir", str(checkout.parent / "remote.git"), "log", "--format=%s", "gh-pages"
    )
    assert len(log.splitlines()) == 2


def test_the_domain_github_wrote_is_kept(checkout: Path, tmp_path: Path):
    site_publish.publish(checkout, "origin", dry_run=False)
    other = tmp_path / "other"
    _git(tmp_path, "clone", "-q", "-b", "gh-pages", str(tmp_path / "remote.git"), str(other))
    (other / "CNAME").write_text("smidja.example\n", encoding="utf-8")
    _commit_all(other, "Create CNAME")
    _git(other, "push", "-q", "origin", "gh-pages")
    (checkout / "site" / "index.html").write_text("<!DOCTYPE html>\n<p>new</p>\n", encoding="utf-8")
    _commit_all(checkout, "new words")

    site_publish.publish(checkout, "origin", dry_run=False)

    assert "CNAME" in _published(checkout)


def test_a_dirty_checkout_is_refused(checkout: Path):
    (checkout / "site" / "index.html").write_text("changed\n", encoding="utf-8")

    with pytest.raises(site_publish.Refused, match="commit the changes first"):
        site_publish.publish(checkout, "origin", dry_run=False)


def test_a_change_elsewhere_in_the_checkout_does_not_stop_it(checkout: Path):
    (checkout / "notes.txt").write_text("not the site\n", encoding="utf-8")

    assert site_publish.publish(checkout, "origin", dry_run=False).startswith("published")


def test_what_goes_out_is_the_commit_and_not_what_lies_on_disk(checkout: Path):
    """A checkout with Windows line endings, and a file git ignores beside the site's own."""
    (checkout / ".gitignore").write_text("*.log\n", encoding="utf-8")
    _commit_all(checkout, "ignore logs")
    _git(checkout, "config", "core.autocrlf", "true")
    (checkout / "site" / "index.html").unlink()
    _git(checkout, "checkout", "--", "site/index.html")
    assert b"\r\n" in (checkout / "site" / "index.html").read_bytes()
    (checkout / "site" / "serve.log").write_text("mine\n", encoding="utf-8")

    site_publish.publish(checkout, "origin", dry_run=False)

    assert _published(checkout) == [".nojekyll", "assets/logo.svg", "index.html"]
    remote = str(checkout.parent / "remote.git")
    published = _git(checkout, "--git-dir", remote, "rev-parse", "gh-pages:index.html")
    assert published == _git(checkout, "rev-parse", "HEAD:site/index.html")


def test_a_dry_run_pushes_nothing(checkout: Path):
    said = site_publish.publish(checkout, "origin", dry_run=True)

    assert said.startswith("dry run: would push")
    assert _git(checkout, "ls-remote", "origin", "refs/heads/gh-pages") == ""
