"""Turn the two Redocly bundles (build/tools.yaml, build/slice.yaml) into what workbench-mcp
builds from:

- ``tools.json``: each tool of workbench-api's ``schema/agent-tools/tools.yaml`` with its description and its input and output
  schemas, every $ref resolved, as the MCP server hands them to the SDK and a model reads them;
- ``types.schema.json``: one JSON Schema whose ``$defs`` are the tools' inputs and outputs and the
  slice's object components, for go-jsonschema to write Go types from.

A $ref to a component that is not an object (an id's pattern, a note's length) is inlined in both,
so the names the bundler gives such pieces (``id``, ``id-2``) never reach Go or a model.

Run by generate.sh after bundling: ``python generate.py <out dir>``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

PROJECT = Path(__file__).resolve().parent
BUILD = PROJECT / "build"
REF = "#/components/schemas/"
# The tool list and each tool's words, which the server serves too (GET /agent/tools).
LISTED = PROJECT.parent / "workbench-api" / "schema" / "agent-tools"


def components(bundle: Path) -> dict:
    return yaml.safe_load(bundle.read_text(encoding="utf-8"))["components"]["schemas"]


def is_object(schema: dict) -> bool:
    return schema.get("type") == "object" or "properties" in schema or "allOf" in schema


def resolve(node, schemas: dict, *, keep_objects: bool, seen: tuple = ()):
    """``node`` with its $refs inlined; a ref to an object component stays a ref (to ``$defs``)
    when ``keep_objects``."""
    if isinstance(node, list):
        return [resolve(n, schemas, keep_objects=keep_objects, seen=seen) for n in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        name = node["$ref"].removeprefix(REF)
        target = schemas[name]
        siblings = {k: v for k, v in node.items() if k != "$ref"}
        if keep_objects and is_object(target):
            return {"$ref": "#/$defs/" + name, **siblings}
        if name in seen:
            raise ValueError(f"{name} refers to itself; keep it as a $def")
        inlined = resolve(target, schemas, keep_objects=keep_objects, seen=(*seen, name))
        return {**inlined, **siblings}
    return {k: resolve(v, schemas, keep_objects=keep_objects, seen=seen) for k, v in node.items()}


def tools_json(tools: dict) -> list[dict]:
    listed = yaml.safe_load((LISTED / "tools.yaml").read_text(encoding="utf-8"))
    out = []
    for tool in listed:
        words = LISTED / f"{tool['name']}.md"
        out.append(
            {
                "name": tool["name"],
                "description": words.read_text(encoding="utf-8").strip(),
                "inputSchema": resolve(tools[tool["input"]], tools, keep_objects=False),
                "outputSchema": resolve(tools[tool["output"]], tools, keep_objects=False),
            }
        )
    return out


def flattened(schema: dict, schemas: dict) -> dict:
    """An ``allOf`` of objects as the one object it describes (go-jsonschema makes ``allOf`` an
    ``interface{}``): the parts' properties and required, the schema's own words on top."""
    if "allOf" not in schema:
        return schema
    merged = {"type": "object", "properties": {}, "required": []}
    for part in schema["allOf"]:
        if "$ref" in part:
            part = flattened(schemas[part["$ref"].removeprefix(REF)], schemas)
        merged["properties"].update(part.get("properties", {}))
        merged["required"] += [r for r in part.get("required", []) if r not in merged["required"]]
    return {**merged, **{k: v for k, v in schema.items() if k != "allOf"}}


def without_choice(schema: dict) -> dict:
    """``schema`` less a ``oneOf`` that only says which field is required (add_picture's one of
    file, library_id and render_id): a check for the SDK, which go-jsonschema would turn into an
    ``interface{}``; the handler checks it again."""
    branches = schema.get("oneOf")
    if branches and all(set(b) == {"required"} for b in branches):
        return {k: v for k, v in schema.items() if k != "oneOf"}
    return schema


def types_schema(tools: dict, slice_: dict) -> dict:
    defs = {}
    for schemas in (slice_, tools):
        for name, schema in schemas.items():
            if is_object(schema):
                defs[name] = resolve(
                    without_choice(flattened(schema, schemas)), schemas, keep_objects=True
                )
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "Contract",
        "type": "object",
        "description": "Every type workbench-mcp uses; the root only names them, so each is generated.",
        "properties": {name: {"$ref": "#/$defs/" + name} for name in defs},
        "$defs": defs,
    }


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main(out: Path) -> None:
    tools = components(BUILD / "tools.yaml")
    slice_ = components(BUILD / "slice.yaml")
    write(out / "tools.json", tools_json(tools))
    write(BUILD / "contract.schema.json", types_schema(tools, slice_))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
