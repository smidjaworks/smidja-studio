#!/usr/bin/env python3
"""Publish site/ to the remote's gh-pages branch, which GitHub Pages serves.

    python scripts/site-publish.py            # to origin
    python scripts/site-publish.py --dry-run  # build the tree, say what would be pushed, push nothing
    python scripts/site-publish.py upstream   # another remote

From a clean checkout: what is published is a commit, never what lies on disk. The site has no
build step, so its "build" is a copy of site/ without what a host should not serve (its README,
caches), plus .nojekyll so GitHub serves the files as they are. The copy goes onto gh-pages as one
commit over the last publish, through an index of its own: neither the checkout, its index nor
main is touched, and the same site again pushes nothing. A CNAME file GitHub wrote on the branch
(a custom domain) is carried over. Standard library only; needs git. See site/README.md,
Publishing.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES_BRANCH = "refs/heads/gh-pages"
# What site/ holds that is not the site.
LEFT_OUT = ("README.md", "__pycache__", "*.pyc", ".DS_Store", "Thumbs.db")


class Refused(Exception):
    """A reason to publish nothing, said to whoever ran it."""


def git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    """Run git in a folder and give what it printed; a failure is refused with git's own words."""
    done = subprocess.run(
        ["git", *args],
        cwd=repo,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise Refused(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout.strip()


def check_clean(repo: Path) -> None:
    if git(repo, "status", "--porcelain"):
        raise Refused("commit the changes first; what is published is a commit of the repository")


def check_guide_copy(repo: Path) -> None:
    """site/'s copy of the guide is build.py's; a stale or hand-edited copy is not published."""
    done = subprocess.run(
        [sys.executable, "docs/guide/build.py", "--check"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise Refused(
            f"the guide's copy in site/ is not what build.py writes:\n{done.stdout}{done.stderr}"
        )


def copy_site(site: Path, out: Path) -> None:
    """The folder a host serves: site/ less what is left out, and .nojekyll."""
    shutil.copytree(site, out, ignore=shutil.ignore_patterns(*LEFT_OUT))
    (out / ".nojekyll").write_bytes(b"")


def last_publish(repo: Path, remote: str) -> str:
    """The commit the remote's gh-pages is on, fetched; empty before the first publish."""
    line = git(repo, "ls-remote", remote, PAGES_BRANCH)
    if not line:
        return ""
    git(repo, "fetch", "--quiet", remote, PAGES_BRANCH)
    return line.split()[0]


def keep_domain(repo: Path, out: Path, last: str) -> None:
    """Carry over the CNAME GitHub writes on the branch when Pages is given a domain."""
    if last and git(repo, "ls-tree", "--name-only", last, "CNAME"):
        (out / "CNAME").write_text(git(repo, "show", f"{last}:CNAME") + "\n", encoding="utf-8")


def write_tree(repo: Path, out: Path, index: Path) -> str:
    """Put the folder's files into the repository as a tree, through an index of its own."""
    env = {
        "GIT_DIR": git(repo, "rev-parse", "--absolute-git-dir"),
        "GIT_WORK_TREE": str(out),
        "GIT_INDEX_FILE": str(index),
    }
    git(out, "-c", "core.autocrlf=false", "add", "--all", "--force", ".", env=env)
    return git(out, "write-tree", env=env)


def commit_tree(repo: Path, tree: str, last: str) -> str:
    """The commit to push, named after the one it was built from; empty when nothing changed."""
    if last and git(repo, "rev-parse", f"{last}^{{tree}}") == tree:
        return ""
    source = git(repo, "rev-parse", "--short", "HEAD")
    parent = ["-p", last] if last else []
    return git(repo, "commit-tree", tree, "-m", f"The site from {source}", *parent)


def publish(repo: Path, remote: str, *, dry_run: bool) -> str:
    """Publish site/ and say what happened."""
    check_clean(repo)
    check_guide_copy(repo)
    with tempfile.TemporaryDirectory(prefix="smidja-site-") as tmp:
        out = Path(tmp) / "site"
        copy_site(repo / "site", out)
        last = last_publish(repo, remote)
        keep_domain(repo, out, last)
        commit = commit_tree(repo, write_tree(repo, out, Path(tmp) / "index"), last)
    if not commit:
        return "already published, nothing changed"
    if dry_run:
        return f"dry run: would push {commit[:8]} to {remote} {PAGES_BRANCH}"
    git(repo, "push", remote, f"{commit}:{PAGES_BRANCH}")
    return f"published {commit[:8]} to {remote}, branch gh-pages"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "remote", nargs="?", default="origin", help="the remote to push to (default: origin)"
    )
    parser.add_argument("--dry-run", action="store_true", help="build the commit, push nothing")
    args = parser.parse_args()
    try:
        print(f"site: {publish(ROOT, args.remote, dry_run=args.dry_run)}")
    except Refused as refused:
        print(f"site: {refused}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
