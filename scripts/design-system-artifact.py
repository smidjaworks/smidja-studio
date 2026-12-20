#!/usr/bin/env python3
"""Write the Claude Design system's generated files from the stylesheets.

The Smidja Studio design system (docs/design/README.md, Where the truth lives) is a
Design System artifact whose content sits in files under `project/`. Two of them are
the stylesheets' to say, and this script writes them into a folder for a publish:

    project/tokens.json            the tokens, in the artifact's list shape
    project/components/bundle.css  style.css and build.css without their token blocks

    python scripts/design-system-artifact.py OUT [--previous tokens.json] [--ref main@abc1234]

`--previous` is the artifact's tokens.json as it stands (read it from the artifact first):
each token keeps its usage note, and the families the stylesheets do not hold (type
styles, spacing, sizes, the z ladder) are carried over whole. A token new to the
artifact takes its note from foundations/colour.md's role tables. A value the artifact
cannot read (a gradient, a var()) is left out and named on stderr. The README, the
patterns and the component previews are written by hand. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "apps/asset-workbench/src/asset_workbench/ui/static"
TOKENS = ROOT / "docs/design/tokens.json"
COLOUR_DOC = ROOT / "docs/design/foundations/colour.md"
SCOPECSS = ROOT / "apps/asset-workbench/src/asset_workbench/web/scopecss.py"
NAME = "Smidja Studio"
THEMES = [("dusk", "Plum dusk"), ("dark", "Dark"), ("light", "Light")]
TOKEN_BLOCK = re.compile(
    r':root(?:\[data-theme="\w+"\])?(?:\s*,\s*\[data-theme="\w+"\])?\s*\{[^}]*\}\s*'
)
UNREADABLE = re.compile(r"var\(|gradient\(|color-mix\(")


def role_notes() -> dict[str, str]:
    """`--name` -> what colour.md's role tables say it is, as a sentence."""
    notes = {}
    for name, what in re.findall(
        r"^\| `--([\w-]+)`\s*\| ([^|`][^|]*?)\s*\|\s*$",
        COLOUR_DOC.read_text(encoding="utf-8"),
        re.M,
    ):
        notes.setdefault(name, what[0].upper() + what[1:].rstrip(".") + ".")
    return notes


def by_theme(tokens: dict, name: str) -> dict[str, str]:
    for part in ("shared", "stage"):
        if name in tokens[part]["dusk"]:
            return {theme: tokens[part][theme][name] for theme, _ in THEMES}
    raise KeyError(name)


def colour_family(tokens: dict, previous: dict, notes: dict, skipped: list[str]) -> dict:
    kept = {t["name"]: t for t in previous.get("color", {}).get("tokens", [])}
    names = [n for part in ("shared", "stage") for n in tokens[part]["dusk"]]
    out = []
    for css_name in names:
        name = css_name[2:]
        if name.startswith(("font-", "radius-", "shadow-")):
            continue
        values = by_theme(tokens, css_name)
        if any(UNREADABLE.search(v) for v in values.values()):
            skipped.append(name)
            continue
        usage = kept.get(name, {}).get("usage") or notes.get(name, "")
        out.append({"name": name, "value": values, "usage": usage})
    return {"themes": [{"id": i, "name": n} for i, n in THEMES], "tokens": out}


def with_values(family: dict, tokens: dict) -> dict:
    """A carried-over family (shadow, radius) with each token's value read again."""
    for token in family.get("tokens", []):
        try:
            values = by_theme(tokens, "--" + token["name"])
        except KeyError:
            continue
        same = len(set(values.values())) == 1
        token["value"] = next(iter(values.values())) if same else values
    return family


def tokens_json(previous: dict, ref: str, skipped: list[str]) -> dict:
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    out = dict(previous)
    out["name"] = NAME
    out["version"] = previous.get("version", 1)
    out["meta"] = {
        **previous.get("meta", {}),
        "ref": ref,
        "synced": datetime.date.today().isoformat(),
        "paths": {
            "tokens": [
                "apps/asset-workbench/src/asset_workbench/ui/static/style.css",
                "apps/asset-workbench/src/asset_workbench/ui/static/build.css",
                "docs/design/tokens.json",
            ],
            "docs": ["docs/design/"],
        },
    }
    out["color"] = colour_family(tokens, previous, role_notes(), skipped)
    for family in ("shadow", "radius"):
        if family in previous:
            out[family] = with_values(previous[family], tokens)
    if "type" in previous:
        families = previous["type"].setdefault("families", {})
        families["ui"] = by_theme(tokens, "--font-ui")["dusk"]
        families["mono"] = by_theme(tokens, "--font-mono")["dusk"]
    return out


def bundle_css() -> str:
    spec = importlib.util.spec_from_file_location("scopecss", SCOPECSS)
    scopecss = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scopecss)
    app = TOKEN_BLOCK.sub("", (STATIC / "style.css").read_text(encoding="utf-8"))
    build = TOKEN_BLOCK.sub("", (STATIC / "build.css").read_text(encoding="utf-8"))
    head = f"/* {NAME}: the page's style.css and, under .build-scope, the build steps' build.css, without their token blocks */\n"
    return head + app + "\n" + scopecss.scope(build)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("out", type=Path, help="the folder to write project/ into")
    parser.add_argument("--previous", type=Path, help="the artifact's tokens.json as it stands")
    parser.add_argument("--ref", default="main", help="the commit the files are built from")
    args = parser.parse_args()
    previous = json.loads(args.previous.read_text(encoding="utf-8")) if args.previous else {}
    skipped: list[str] = []
    project = args.out / "project"
    (project / "components").mkdir(parents=True, exist_ok=True)
    data = tokens_json(previous, args.ref, skipped)
    (project / "tokens.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    (project / "components" / "bundle.css").write_text(bundle_css(), encoding="utf-8", newline="\n")
    if skipped:
        print("left out, a value the artifact cannot read: " + ", ".join(skipped), file=sys.stderr)
    print(f"wrote {project / 'tokens.json'} and {project / 'components' / 'bundle.css'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
