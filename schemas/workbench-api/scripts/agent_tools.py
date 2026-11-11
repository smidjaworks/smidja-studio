"""Write asset-workbench's ``agent_tools.json``: the agent tools as a model and an MCP client see
them, from ``schema/agent-tools/tools.yaml`` (which tools, in order), ``<name>.md`` beside it (the
words each is introduced with) and ``components/schemas/agent-tools.yaml`` (inputs and answers).

Each tool is ``{name, description, inputSchema, outputSchema, annotations}`` (an MCP tool), every
``$ref`` inlined, so the server checks arguments with no resolver and a model reads one plain
schema. A ``$ref``'s sibling keys (a description, a tighter limit) are laid over what it names.
Beside those, ``says`` is what a call is called where a person watches (tools.yaml says how), and
``chatOnly`` marks a tool only the board's chat is offered, so workbench-mcp's built-in copy of
this file leaves it out.

The file is tracked, as ``tokens.json`` is: the server reads it at start, and the installed app has
no ``schemas/``. ``tests/test_agent_tools.py`` fails while it is stale.

    uv run python scripts/agent_tools.py            # write it
    uv run python scripts/agent_tools.py --check    # exit 1 when it is stale
"""

from __future__ import annotations

import json
import sys
from functools import cache
from pathlib import Path

import yaml

PROJECT = Path(__file__).resolve().parents[1]
SCHEMA = PROJECT / "schema"
LISTED = SCHEMA / "agent-tools"
COMPONENTS = SCHEMA / "components" / "schemas" / "agent-tools.yaml"
OUT = (
    PROJECT.parents[1] / "apps" / "asset-workbench" / "src" / "asset_workbench" / "agent_tools.json"
)


@cache
def _load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _pointed(doc, pointer: str):
    node = doc
    for part in [p for p in pointer.split("/") if p]:
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def resolve(node, here: Path, seen: tuple = ()):
    """``node`` (read from the file ``here``) with every ``$ref`` inlined."""
    if isinstance(node, list):
        return [resolve(n, here, seen) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        file, _, pointer = node["$ref"].partition("#")
        target_file = (here.parent / file).resolve() if file else here
        key = f"{target_file}#{pointer}"
        if key in seen:
            raise ValueError(f"{node['$ref']} refers to itself")
        target = resolve(_pointed(_load(target_file), pointer), target_file, (*seen, key))
        siblings = {k: resolve(v, here, seen) for k, v in node.items() if k != "$ref"}
        return {**target, **siblings}
    return {k: resolve(v, here, seen) for k, v in node.items()}


def tools() -> list[dict]:
    """Every tool, in the order tools.yaml lists them."""
    components = _load(COMPONENTS)
    out = []
    for tool in _load(LISTED / "tools.yaml"):
        words = (LISTED / f"{tool['name']}.md").read_text(encoding="utf-8").strip()
        out.append(
            {
                "name": tool["name"],
                "description": words,
                "inputSchema": resolve(components[tool["input"]], COMPONENTS),
                "outputSchema": resolve(components[tool["output"]], COMPONENTS),
                "annotations": {"readOnlyHint": tool.get("reads") is True},
                **({"chatOnly": True} if tool.get("chat_only") is True else {}),
                "says": says(tool),
            }
        )
    return out


def says(tool: dict) -> dict:
    """What a call to ``tool`` is called: its lines, what fills their {names}, its small line."""
    said = {"lines": tool["says"], "fills": tool.get("fills", {})}
    if "detail" in tool:
        said["detail"] = tool["detail"]
    return said


def text() -> str:
    return json.dumps({"tools": tools()}, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    wanted = text()
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != wanted:
            print(f"{OUT} is stale: run `uv run python scripts/agent_tools.py`", file=sys.stderr)
            return 1
        return 0
    OUT.write_text(wanted, encoding="utf-8", newline="\n")
    print(f"wrote {OUT} ({len(tools())} tools)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
