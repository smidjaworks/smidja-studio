"""The bundled schema: it loads, it matches the routes the app serves, and real answers fit it.

The last two need asset-workbench in ../../apps (as it is in this repository);
they run the app in its own environment through `probe_app.py` and are skipped when
it is not there.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from workbench_api import get_schema_content, get_schema_path

HERE = Path(__file__).resolve().parent
APP = Path(os.environ.get("ASSET_WORKBENCH_PROJECT", HERE.parents[2] / "apps" / "asset-workbench"))
needs_app = pytest.mark.skipif(
    not (APP / "pyproject.toml").is_file() or shutil.which("uv") is None,
    reason="asset-workbench (and uv) not found in ../../apps",
)


@cache
def spec() -> dict:
    return yaml.safe_load(get_schema_content())


@cache
def probe(mode: str) -> str:
    result = subprocess.run(
        ["uv", "run", "--quiet", "--project", str(APP), "python", str(HERE / "probe_app.py"), mode],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=600,
        env={k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"},
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return result.stdout


def deref(node: dict, doc: dict) -> dict:
    while isinstance(node, dict) and "$ref" in node and node["$ref"].startswith("#/"):
        target = doc
        for part in node["$ref"][2:].split("/"):
            target = target[part.replace("~1", "/").replace("~0", "~")]
        node = target
    return node


def fields(schema: dict, doc: dict) -> tuple[set[str], set[str]]:
    """The property names and the required ones of an object schema, through refs and allOf."""
    schema = deref(schema, doc)
    names = set(schema.get("properties", {}))
    required = set(schema.get("required", []))
    for part in schema.get("allOf", []):
        more_names, more_required = fields(part, doc)
        names |= more_names
        required |= more_required
    return names, required


def operations(doc: dict) -> dict[tuple[str, str], dict]:
    return {
        (method.upper(), path): op
        for path, item in doc["paths"].items()
        for method, op in item.items()
        if method in ("get", "post", "put", "delete", "patch")
    }


def escape(path: str) -> str:
    return path.replace("~", "~0").replace("/", "~1")


@pytest.fixture
def shared_operations():
    """The served spec, the bundled one, and each operation both describe.

    The pairs are ``(key, served, described)``. An operation only one side has is
    left out here; the routes test names it.
    """
    app = json.loads(probe("openapi"))
    doc = spec()
    ours = operations(doc)
    pairs = [(key, op, ours[key]) for key, op in operations(app).items() if key in ours]
    return app, doc, pairs


# ---- the package --------------------------------------------------------------


def test_the_schema_file_ships_with_the_package():
    assert get_schema_path().is_file()


def test_the_schema_parses_and_names_itself():
    doc = spec()
    assert doc["openapi"].startswith("3.1")
    assert doc["info"]["title"] == "asset-workbench API"


def test_every_operation_has_an_id_a_tag_and_a_success_answer():
    ids = []
    for (method, path), op in operations(spec()).items():
        assert op.get("operationId"), f"{method} {path}"
        assert op.get("tags"), f"{method} {path}"
        assert "200" in op["responses"], f"{method} {path}"
        ids.append(op["operationId"])
    assert len(ids) == len(set(ids))


def test_every_failure_answer_is_the_one_error_shape():
    doc = spec()
    for (method, path), op in operations(doc).items():
        for status, response in op["responses"].items():
            if status.startswith(("4", "5")):
                schema = deref(response, doc)["content"]["application/json"]["schema"]
                shape = {"code", "message", "params", "errors"}
                assert fields(schema, doc) == (shape, shape), f"{method} {path} {status}"


# ---- against the app ------------------------------------------------------------


@needs_app
def test_the_schema_has_exactly_the_routes_the_app_serves():
    served = set(operations(json.loads(probe("openapi"))))
    described = set(operations(spec()))

    assert sorted(served - described) == [], "served but not described"
    assert sorted(described - served) == [], "described but not served"


@needs_app
def test_each_operation_takes_the_parameters_the_app_reads(shared_operations):
    _, doc, pairs = shared_operations
    for key, op, ours_op in pairs:
        theirs = {(p["in"], p["name"]) for p in op.get("parameters", [])}
        ours = {
            (p["in"], p["name"])
            for p in (deref(p, doc) for p in ours_op.get("parameters", []))
            if p["in"]
            != "header"  # headers the app reads off the request, which FastAPI cannot see
        }
        assert ours == theirs, f"{key[0]} {key[1]}"


@needs_app
def test_each_request_body_has_the_fields_the_app_declares(shared_operations):
    app, doc, pairs = shared_operations
    for key, op, ours in pairs:
        if "requestBody" not in op:
            assert "requestBody" not in ours, f"{key[0]} {key[1]} takes no body"
            continue
        if (
            "application/json" not in op["requestBody"]["content"]
        ):  # a picture or a file, not fields
            assert op["requestBody"]["content"].keys() == ours["requestBody"]["content"].keys(), (
                f"{key[0]} {key[1]}"
            )
            continue
        served = op["requestBody"]["content"]["application/json"]["schema"]
        their_names, their_required = fields(served, app)
        our_names, our_required = fields(
            ours["requestBody"]["content"]["application/json"]["schema"], doc
        )
        # A knob body checks its knobs itself: it declares only what it takes beside them.
        if deref(served, app).get("additionalProperties") is True:
            assert their_names <= our_names, f"{key[0]} {key[1]}"
        elif their_names:
            assert our_names == their_names, f"{key[0]} {key[1]}"
        # The app may require more than pydantic declares (a validator), never less.
        assert their_required <= our_required, f"{key[0]} {key[1]}"


@needs_app
def test_real_answers_fit_the_schema():
    doc = spec()
    registry = Registry().with_resource(
        "urn:spec", Resource.from_contents(doc, default_specification=DRAFT202012)
    )
    ops = operations(doc)
    answers = [json.loads(line) for line in probe("answers").splitlines() if line.startswith("{")]
    assert len(answers) > 50

    problems = []
    for answer in answers:
        key = (answer["method"], answer["path"])
        where = f"{key[0]} {key[1]} -> {answer['status']}"
        response = ops[key]["responses"].get(str(answer["status"]))
        if response is None:
            problems.append(f"{where}: status not described")
            continue
        content = deref(response, doc).get("content", {})
        kind = answer["type"]
        if kind not in content and kind.split("/")[0] + "/*" not in content:
            problems.append(f"{where}: {kind} not described")
            continue
        if answer["body"] is None:
            continue
        pointer = (
            response["$ref"][1:]
            if "$ref" in response
            else (f"/paths/{escape(key[1])}/{key[0].lower()}/responses/{answer['status']}")
        )
        validator = Draft202012Validator(
            {"$ref": f"urn:spec#{pointer}/content/application~1json/schema"}, registry=registry
        )
        for error in validator.iter_errors(answer["body"]):
            path = "/".join(str(p) for p in error.absolute_path) or "<root>"
            problems.append(f"{where} at {path}: {error.message[:200]}")

    assert problems == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
