#!/usr/bin/env python3
"""Write the Claude Design system's generated files from the stylesheets.

The Smidja Studio design system (docs/design/README.md, Where the truth lives) is a
Design System artifact whose content sits in files under `project/`. Two of them are
the stylesheets' to say, and this script writes them into a folder for a publish:

    project/tokens.json            the tokens, in the artifact's list shape
    project/components/bundle.css  style.css and build.css without their token blocks

    python scripts/design-system-artifact.py OUT [--previous tokens.json] [--ref main@abc1234]

Every token of docs/design/tokens.json goes into its family each time: `color`, `radius`,
`shadow`, `size` (the control and bar heights) and the two faces of `type.families`, so
the artifact defines each variable bundle.css reads.
`--previous` is the artifact's tokens.json as it stands (read it from the artifact first):
each token keeps its usage note, and what the stylesheets do not hold (type
styles, spacing, the z ladder) is carried over whole. A token new to the
artifact takes its note from foundations/'s role tables. A value the artifact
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
ROLE_DOCS = [ROOT / f"docs/design/foundations/{name}.md" for name in ("colour", "layout")]
SCOPECSS = ROOT / "apps/asset-workbench/src/asset_workbench/web/scopecss.py"
NAME = "Smidja Studio"
LISTED = ("color", "radius", "shadow", "size")
THEMES = [("dusk", "Plum dusk"), ("dark", "Dark"), ("light", "Light")]
TOKEN_BLOCK = re.compile(
    r':root(?:\[data-theme="\w+"\])?(?:\s*,\s*\[data-theme="\w+"\])?\s*\{[^}]*\}\s*'
)
UNREADABLE = re.compile(r"var\(|gradient\(|color-mix\(")
COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}$|(?:rgb|hsl|oklch|oklab|lab|lch|hwb)a?\(")
# A row of a role table: its token, or a run of them (`--id-0` … `--id-5`), and its second column.
ROLE = re.compile(r"^\| `--([\w-]+)`(?: … `--([\w-]+)`)?\s*\|\s*([^|\n]+?)\s*\|", re.M)


def _run(first: str, last: str) -> list[str]:
    """The tokens from `first` to `last`, which end in their numbers: id-0 … id-5."""
    if not last:
        return [first]
    stem, start = first.rsplit("-", 1)
    return [f"{stem}-{n}" for n in range(int(start), int(last.rsplit("-", 1)[1]) + 1)]


def role_notes() -> dict[str, str]:
    """`--name` -> what the foundations' role tables say it is, as a sentence."""
    notes = {}
    for doc in ROLE_DOCS:
        for first, last, what in ROLE.findall(doc.read_text(encoding="utf-8")):
            for name in _run(first, last):
                notes.setdefault(name, what[0].upper() + what[1:].rstrip(".") + ".")
    return notes


def by_theme(tokens: dict, name: str) -> dict[str, str]:
    for part in ("shared", "stage"):
        if name in tokens[part]["dusk"]:
            return {theme: tokens[part][theme][name] for theme, _ in THEMES}
    raise KeyError(name)


def family_of(name: str, values: dict[str, str]) -> str:
    """The family a token goes into: by its name, else a colour when its value reads as one, else
    a size (the control and bar heights)."""
    named = name.split("-")[0]
    if named in ("radius", "shadow", "font"):
        return named
    return "color" if all(COLOUR.match(value) for value in values.values()) else "size"


def families(tokens: dict, previous: dict, notes: dict, skipped: list[str]) -> dict[str, list]:
    """The stylesheets' tokens by family, each with its usage note: the one the artifact has,
    else the role tables'. A value the artifact cannot read is left out, into `skipped`."""
    old = [t for f in LISTED for t in previous.get(f, {}).get("tokens", [])]
    usage = {t["name"]: t["usage"] for t in old if t.get("usage")}
    out: dict[str, list] = {family: [] for family in LISTED}
    for css_name in (n for part in ("shared", "stage") for n in tokens[part]["dusk"]):
        name, values = css_name[2:], by_theme(tokens, css_name)
        if any(UNREADABLE.search(v) for v in values.values()):
            skipped.append(name)
            continue
        family = family_of(name, values)
        if family == "font":
            continue  # type.families
        alike = family != "color" and len(set(values.values())) == 1
        value = values["dusk"] if alike else values
        note = usage.get(name) or notes.get(name, "")
        out[family].append({"name": name, "value": value, "usage": note})
    return out


def with_carried(family: list, before: dict, ours: set[str]) -> dict:
    """The family's tokens, then those the artifact has that no stylesheet holds."""
    carried = [t for t in before.get("tokens", []) if t["name"] not in ours]
    return {**before, "tokens": [*family, *carried]}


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
    made = families(tokens, previous, role_notes(), skipped)
    ours = {token["name"] for family in made.values() for token in family} | set(skipped)
    out["color"] = {"themes": [{"id": i, "name": n} for i, n in THEMES], "tokens": made["color"]}
    for family in ("radius", "shadow", "size"):
        out[family] = with_carried(made[family], previous.get(family, {}), ours)
    faces = {face: by_theme(tokens, f"--font-{face}")["dusk"] for face in ("ui", "mono")}
    before = previous.get("type", {})
    out["type"] = {**before, "families": {**before.get("families", {}), **faces}}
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
