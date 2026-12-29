"""smidja-voice as its contract describes it: every request a test sends and every answer it gives
back is checked against ``smidja-voice.openapi.yaml``, a copy of the service's own file."""

from __future__ import annotations

import io
import json
import re
import urllib.error
from email.message import Message
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from referencing import Registry
from referencing.jsonschema import DRAFT202012

CONTRACT = yaml.safe_load(
    Path(__file__).with_name("smidja-voice.openapi.yaml").read_text(encoding="utf-8")
)
WHOLE = Registry().with_resource("urn:contract", DRAFT202012.create_resource(CONTRACT))
PATHS = {
    re.compile(re.sub(r"\\{\w+\\}", "[^/]+", re.escape(path))): item
    for path, item in CONTRACT["paths"].items()
}


def fits(said, schema):
    """Fails unless ``said`` is what the contract's ``schema`` describes."""
    asked = {"$ref": f"urn:contract#/components/schemas/{schema}"}
    wrong = [one.message for one in Draft202012Validator(asked, registry=WHOLE).iter_errors(said)]
    assert not wrong, f"{schema}: {wrong}"


def named(ref):
    return ref["$ref"].rsplit("/", 1)[1]


class Service:
    """Answers each request from ``answers`` in turn: a dict with 2xx, ``(status, dict)`` as a
    refusal, bytes as they are, an exception raised. ``sent`` keeps every request."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.sent = []

    def __call__(self, method, url, body, headers, timeout):
        path = url.removeprefix("http://127.0.0.1:8645")
        route = next(item for shape, item in PATHS.items() if shape.fullmatch(path))
        does = route[method.lower()]
        said = None if body is None else json.loads(body)
        self.sent.append((method, path, said, headers))
        if said is not None:
            asked = does["requestBody"]["content"]["application/json"]["schema"]
            fits(said, named(asked))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, bytes):
            return answer
        if isinstance(answer, tuple):
            status, refusal = answer
            assert str(status) in does["responses"]
            fits(refusal, "Error")
            raise urllib.error.HTTPError(
                url, status, "no", Message(), io.BytesIO(json.dumps(refusal).encode())
            )
        good = next(said for status, said in does["responses"].items() if status.startswith("2"))
        if "$ref" in good:
            good = CONTRACT["components"]["responses"][named(good)]
        fits(answer, named(good["content"]["application/json"]["schema"]))
        return json.dumps(answer).encode()


@pytest.fixture
def clip():
    return {
        "url": "/v1/jobs/3f2a/clips/0.wav",
        "line": "l7",
        "take": 0,
        "words": "The bridge is out.",
        "checks": {
            "seconds": 1.8,
            "peak_db": -3.1,
            "loudness_db": -21.4,
            "silence": 0.2,
            "likeness": 0.73,
            "heard": "The bridge is out.",
            "words_wrong": 0,
        },
    }


@pytest.fixture
def job(clip):
    return {
        "id": "3f2a",
        "kind": "speak",
        "state": "done",
        "over": True,
        "ahead": 0,
        "total": 1,
        "language": "english",
        "seed": 7,
        "clips": [clip],
        "error": None,
    }


@pytest.fixture
def health():
    return {
        "status": "ok",
        "version": "0.1.0",
        "api": "v1",
        "key": False,
        "engine": "qwen3-tts",
        "missing": [],
        "loaded": None,
        "waiting": 0,
        "languages": ["english", "japanese", "chinese"],
        "speakers": ["serena", "ryan"],
    }
