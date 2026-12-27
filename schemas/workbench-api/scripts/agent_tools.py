"""Write asset-workbench's ``agent_tools.json``: the agent tools as a model and an MCP client see
them, from ``schema/agent-tools/tools.yaml`` (which tools, in order), ``<name>.md`` beside it (the
words each is introduced with) and ``components/schemas/agent-tools.yaml`` (inputs and answers).

Each tool is ``{name, description, inputSchema, outputSchema, annotations}`` (an MCP tool), every
``$ref`` inlined, so the server checks arguments with no resolver and a model reads one plain
schema. A ``$ref``'s sibling keys (a description, a tighter limit) are laid over what it names.
Beside those, ``says`` is what a call is called where a person watches (tools.yaml says how),
``chatOnly`` marks a tool only the board's chat is offered, so workbench-mcp's built-in copy of
this file leaves it out, ``mcpOnly`` one only an agent from outside is, and ``groups`` are the sets
workbench-mcp's ``--tools`` picks from. For smidjactl, ``paths`` names the arguments that are files or
folders on this computer and ``picture`` marks a tool that answers a picture.

Beside ``tools``, the file's ``relay`` describes the tools workbench-mcp has of its own
(``relay.yaml``): the workbench reads ``tools`` alone, so neither it nor its chat offers them.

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
        checked(tool)
        out.append(
            {
                **described(tool, components),
                **({"chatOnly": True} if flag(tool, "chat_only") else {}),
                **({"mcpOnly": True} if flag(tool, "mcp_only") else {}),
                **({"picture": True} if flag(tool, "picture") else {}),
                **({"paths": paths(tool, components)} if "paths" in tool else {}),
                "groups": tool["groups"],
                "says": says(tool),
            }
        )
    return out


def described(tool: dict, components: dict) -> dict:
    """``tool`` as an MCP tool: its words, its schemas whole and its hints."""
    return {
        "name": tool["name"],
        "description": (LISTED / f"{tool['name']}.md").read_text(encoding="utf-8").strip(),
        "inputSchema": resolve(components[tool["input"]], COMPONENTS),
        "outputSchema": resolve(components[tool["output"]], COMPONENTS),
        "annotations": annotations(tool),
    }


def relay() -> list[dict]:
    """The tools workbench-mcp has of its own (relay.yaml), in no group and never the chat's."""
    components = _load(COMPONENTS)
    listed = _load(LISTED / "relay.yaml")
    for tool in listed:
        if unknown := set(tool) - {"name", "input", "output", "reads", "destructive", "open_world"}:
            raise ValueError(
                f"{tool['name']}: {sorted(unknown)} are not keys the relay's tool takes"
            )
    return [described(tool, components) for tool in listed]


def paths(tool: dict, components: dict) -> list[str]:
    """The arguments of ``tool`` that name files or folders here, each one it takes as text."""
    taken = resolve(components[tool["input"]], COMPONENTS)["properties"]
    for name in tool["paths"]:
        asked = taken.get(name, {})
        if "string" not in (asked.get("type"), asked.get("items", {}).get("type")):
            raise ValueError(f"{tool['name']}: paths names {name}, which is no text it takes")
    return tool["paths"]


FLAGS = ("reads", "chat_only", "mcp_only", "destructive", "open_world", "picture")


def flag(tool: dict, name: str) -> bool:
    """``tool``'s flag ``name``: left out is false, anything but a boolean is a mistake."""
    if name not in FLAGS:
        raise ValueError(f"{name} is not a flag a tool takes")
    value = tool.get(name, False)
    if not isinstance(value, bool):
        raise ValueError(f"{tool['name']}: {name} is {value!r}, not true or false")
    return value


KEYS = ("name", "groups", "input", "output", "says", "fills", "detail", "paths", *FLAGS)
# The sets an MCP client may ask for (workbench-mcp --tools); a chat-only tool is in `web` alone.
GROUPS = (
    "board",
    "catalog",
    "tags",
    "recipes",
    "renders",
    "sprites",
    "voices",
    "library",
    "files",
    "web",
)


def checked(tool: dict) -> None:
    """Refuse a tools.yaml entry with a key no tool takes or a flag that is not a boolean."""
    unknown = set(tool) - set(KEYS)
    if unknown:
        raise ValueError(f"{tool['name']}: {sorted(unknown)} are not keys a tool takes")
    for name in FLAGS:
        flag(tool, name)
    groups = tool.get("groups")
    if not isinstance(groups, list) or not groups or set(groups) - set(GROUPS):
        raise ValueError(f"{tool['name']}: groups {groups!r} are not a list of {GROUPS}")
    if flag(tool, "chat_only") != (groups == ["web"]):
        raise ValueError(f"{tool['name']}: a chat-only tool is in `web` alone, and only it is")
    if flag(tool, "chat_only") and flag(tool, "mcp_only"):
        raise ValueError(
            f"{tool['name']}: a tool is the chat's alone or an agent's alone, not both"
        )


def annotations(tool: dict) -> dict:
    """MCP's hints for ``tool``: its title, whether it only reads, whether it may undo what was
    made (only ``destructive: true``, as ``remove``), whether calling it again changes nothing
    more (a read does not), and whether it reaches out of the workbench (``open_world: true``)."""
    reads = flag(tool, "reads")
    return {
        "title": tool["name"].replace("_", " ").capitalize(),
        "readOnlyHint": reads,
        "destructiveHint": flag(tool, "destructive"),
        "idempotentHint": reads,
        "openWorldHint": flag(tool, "open_world"),
    }


def says(tool: dict) -> dict:
    """What a call to ``tool`` is called: its lines, what fills their {names}, its small line."""
    said = {"lines": tool["says"], "fills": tool.get("fills", {})}
    if "detail" in tool:
        said["detail"] = tool["detail"]
    return said


def text() -> str:
    listed = {"tools": tools(), "relay": relay()}
    return json.dumps(listed, indent=2, ensure_ascii=False) + "\n"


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
