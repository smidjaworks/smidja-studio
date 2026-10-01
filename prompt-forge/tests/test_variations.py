import json

import pytest

from prompt_forge.variations import generate_variations, write_prompts

REPLY = json.dumps(
    {
        "variations": [
            {"label": "Fawn", "prompt": "a small fawn", "axes": ["size and age"]},
            {"label": "Elder", "prompt": "a massive elder stag", "axes": ["size and age"]},
        ]
    }
)


class FakeClient:
    """A stand-in completer that returns a canned reply and records the request."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.seen: list[dict] | None = None

    def complete(self, messages):
        self.seen = messages
        return self.reply


def test_a_real_run_calls_the_client_and_records_the_prompts():
    client = FakeClient(REPLY)
    manifest = generate_variations(
        anchor="a deer with antlers",
        count=2,
        model="stub-model",
        base_url="http://example/v1",
        client=client,
    )

    assert manifest["count"] == 2
    assert [p["label"] for p in manifest["prompts"]] == ["Fawn", "Elder"]
    assert manifest["settings"]["model"] == "stub-model"
    assert manifest["source"]["anchor"] == "a deer with antlers"
    assert "planned_request" not in manifest
    # the anchor reached the model
    assert "a deer with antlers" in client.seen[1]["content"]


def test_a_dry_run_describes_the_request_and_calls_no_client():
    manifest = generate_variations(
        anchor="a deer",
        count=5,
        model="stub-model",
        base_url="http://example/v1",
        dry_run=True,
    )

    assert manifest["count"] == 0
    assert manifest["prompts"] == []
    planned = manifest["planned_request"]
    assert planned["model"] == "stub-model"
    assert planned["message_count"] == 2
    assert planned["system_chars"] > 0


def test_a_real_run_without_a_client_is_refused():
    with pytest.raises(ValueError, match="client is required"):
        generate_variations(anchor="a deer", model="m", base_url="u")


def test_write_prompts_creates_the_file_and_parent(tmp_path):
    manifest = {"count": 0, "prompts": []}
    out = tmp_path / "nested" / "prompts.json"

    written = write_prompts(manifest, out)

    assert written == out
    assert json.loads(out.read_text(encoding="utf-8")) == manifest
