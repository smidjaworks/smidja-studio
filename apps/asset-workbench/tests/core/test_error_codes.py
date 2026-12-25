"""Every code a failure can carry is in CODES and in the schema's ErrorCode, and every refusal in
the source says a known code with the params its message is built from (docs/spec/errors.md)."""

from __future__ import annotations

import ast
import string
from pathlib import Path

import pytest
import yaml

import animation_builder
import frame_placer
import frame_sequencer
import frame_sizer
import frame_warper
import prompt_forge
import sprite_cleaner
import sprite_packer
import sprite_workbench
from asset_workbench.web.errors import CODES

pytestmark = pytest.mark.guard

APP = Path(__file__).resolve().parents[2]
SOURCES = (
    APP / "src" / "asset_workbench",
    Path(sprite_workbench.__file__).resolve().parent,
    # The tools' coded errors carry codes the workbench answers with: sprite-packer's
    # AnchorError (anchors.*) and ParseError (pack.*), frame-sizer's SizeError (size.*,
    # resize.*), animation-builder's ParseError (animate.resize_*).
    Path(sprite_packer.__file__).resolve().parent,
    Path(frame_sizer.__file__).resolve().parent,
    # frame-placer's PlaceError (place.*), frame-sequencer's SequenceError (sequence.*) and
    # frame-warper's WarpError (warp.*).
    Path(frame_placer.__file__).resolve().parent,
    Path(frame_sequencer.__file__).resolve().parent,
    Path(frame_warper.__file__).resolve().parent,
    # sprite-cleaner's CleanError (clean.*): edit's strays tab.
    Path(sprite_cleaner.__file__).resolve().parent,
    Path(animation_builder.__file__).resolve().parent,
    # prompt-forge's ForgeError (forge.*): a forge file the person imports, refused.
    Path(prompt_forge.__file__).resolve().parent,
)
COMMON = (
    APP.parents[1]
    / "schemas"
    / "workbench-api"
    / "schema"
    / "components"
    / "schemas"
    / "common.yaml"
)

KINDS = {
    "Refusal",
    "Invalid",
    "Missing",
    "Gone",
    "Exists",
    "Conflict",
    "AnchorError",
    "SizeError",
    "CleanError",
    "PlaceError",
    "WarpError",
    "SequenceError",
    "ForgeError",
    "ParseError",
}
BUILDERS = {"error_body": 0, "error_of": 1, "answer": 1, "sub_error": 0}  # where the code is
NOT_PARAMS = {"status", "errors"}


def _name(call: ast.Call) -> str | None:
    func = call.func
    return (
        func.id
        if isinstance(func, ast.Name)
        else func.attr
        if isinstance(func, ast.Attribute)
        else None
    )


def _calls():
    """(where, kind, code node, message node, keyword names) for each refusal or builder in the source."""
    for root in SOURCES:
        for path in sorted(root.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _name(node)
                where = f"{path.relative_to(root.parent)}:{node.lineno}"
                if name in KINDS and node.args:
                    message = node.args[1] if len(node.args) > 1 else None
                    names = {k.arg for k in node.keywords if k.arg and k.arg not in NOT_PARAMS}
                    yield where, name, node.args[0], message, names
                elif name in BUILDERS and len(node.args) > BUILDERS[name]:
                    yield where, name, node.args[BUILDERS[name]], None, None


def _placeholders(node: ast.expr | None) -> set[str] | None:
    if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
        return None
    return {
        field.split(".")[0].split("[")[0]
        for _, field, _, _ in string.Formatter().parse(node.value)
        if field
    }


def test_every_refusal_is_a_known_code_with_the_params_its_message_uses():
    problems = []
    for where, kind, code, message, names in _calls():
        if not (isinstance(code, ast.Constant) and isinstance(code.value, str)):
            # Only the shape's own modules pass a code along; anywhere else it is spelled out.
            if Path(where.split(":")[0]).parts[-2:] not in (
                ("web", "errors.py"),
                ("web", "inside.py"),
                ("sprite_workbench", "refusals.py"),
            ):
                problems.append(f"{where}: {kind}'s code is not a literal")
            continue
        if code.value not in CODES:
            problems.append(f"{where}: {code.value} is not in CODES")
            continue
        if names is None:
            continue
        if names != set(CODES[code.value]):
            problems.append(
                f"{where}: {code.value} takes {sorted(CODES[code.value])}, given {sorted(names)}"
            )
        used = _placeholders(message)
        if used is not None and used != names:
            problems.append(
                f"{where}: {code.value}'s message uses {sorted(used)}, given {sorted(names)}"
            )
    assert not problems, "\n".join(problems)


def test_the_schema_names_every_code():
    if not COMMON.is_file():
        return
    schema = yaml.safe_load(COMMON.read_text(encoding="utf-8"))
    assert sorted(schema["ErrorCode"]["enum"]) == sorted(CODES)
