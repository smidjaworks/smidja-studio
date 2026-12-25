#!/usr/bin/env python
"""Write the next schema revision of the catalog (or, with --audit, of the audit file) from what
its entities say now: `task workbench:revision MSG="what changed" [AUDIT=1]`.

Run in asset-workbench's venv. The revision is compared against a database made for it in a temp
folder and brought to the newest revision, numbered after the last one (0006 after 0005), and
formatted with the ruff the repo pins. Read the file it names before committing it: what
autogenerate cannot see (data to move, an index over an expression) is written by hand.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "apps" / "asset-workbench" / "src" / "asset_workbench"


def next_number(versions: Path) -> str:
    """The number after the last revision's: ``0006`` after ``0005_indexes.py``."""
    numbers = [int(m[1]) for f in versions.glob("*.py") if (m := re.match(r"(\d{4})_", f.name))]
    return f"{max(numbers, default=0) + 1:04d}"


def write_revision(message: str, area: str) -> Path:
    from alembic import command
    from alembic.config import Config

    config = Config(str(PACKAGE / area / "alembic.ini"))
    number = next_number(PACKAGE / area / "migrations" / "versions")
    with tempfile.TemporaryDirectory() as folder:
        # Where migrations/env.py looks for the file when the app hands it no connection.
        os.environ["DATABASE_URL"] = f"sqlite:///{Path(folder) / 'scratch.db'}"
        command.upgrade(config, "head")
        made = command.revision(config, message, autogenerate=True, rev_id=number)
    return Path(made.path)


def ruff() -> str:
    pinned = tomllib.loads((ROOT / "ruff.toml").read_text(encoding="utf-8"))["required-version"]
    return "ruff@" + pinned.removeprefix("==")


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the next schema revision.")
    parser.add_argument("message", help="what changed, in a few words: it names the file")
    parser.add_argument("--audit", action="store_true", help="the audit file's, not the catalog's")
    args = parser.parse_args()
    if not args.message.strip():
        parser.error("say what changed")
    written = write_revision(args.message, "audit" if args.audit else "catalog")
    print(f"wrote {written}", flush=True)
    return subprocess.run(["uvx", ruff(), "format", str(written)], check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
