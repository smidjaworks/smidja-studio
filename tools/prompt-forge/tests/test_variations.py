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


def test_the_rules_reach_the_model_and_are_recorded_in_the_settings():
    client = FakeClient(REPLY)
    manifest = generate_variations(
        anchor="a deer", count=2, rules="  no wings  ", model="stub", client=client
    )

    assert "no wings" in client.seen[1]["content"]
    assert manifest["settings"]["rules"] == "no wings"


def test_a_dry_run_reports_the_rules_it_would_send():
    manifest = generate_variations(anchor="a deer", rules="no wings", dry_run=True)

    assert manifest["planned_request"]["rules"] == "no wings"


def test_existing_prompts_reach_the_model_and_only_the_new_ones_are_returned():
    client = FakeClient(REPLY)
    manifest = generate_variations(
        anchor="a deer", count=2, existing=["a big moose"], model="stub", client=client
    )

    assert "- a big moose" in client.seen[1]["content"]
    assert [p["prompt"] for p in manifest["prompts"]] == ["a small fawn", "a massive elder stag"]


def test_a_dry_run_counts_the_existing_prompts_it_would_send():
    manifest = generate_variations(anchor="a deer", existing=["a", "b"], dry_run=True)

    assert manifest["planned_request"]["existing_count"] == 2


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


class StreamingClient:
    """Yields the canned reply in small pieces, like a model writing it out."""

    def __init__(self, reply: str, *, fail_after: int | None = None, piece: int = 12) -> None:
        self.reply = reply
        self.fail_after = fail_after
        self.piece = piece

    def stream(self, messages):
        pieces = [self.reply[i : i + self.piece] for i in range(0, len(self.reply), self.piece)]

        def deltas():
            for n, text in enumerate(pieces):
                if self.fail_after is not None and n >= self.fail_after:
                    raise ConnectionError("the connection was closed")
                yield text

        return deltas()


def test_a_streaming_client_reports_each_prompt_as_it_completes():
    seen: list[int] = []
    phases: list[str] = []

    manifest = generate_variations(
        anchor="a deer",
        count=2,
        client=StreamingClient(REPLY),
        on_partial=lambda done, writing: seen.append(len(done)),
        on_phase=phases.append,
    )

    assert manifest["count"] == 2
    assert "incomplete" not in manifest
    assert seen == sorted(seen) and seen[-1] == 2
    assert 1 in seen  # the first prompt was reported before the second finished
    assert phases == ["connecting", "waiting", "writing", "parsing"]


def test_a_completer_that_cannot_stream_still_honours_the_callbacks():
    phases: list[str] = []

    manifest = generate_variations(
        anchor="a deer", count=2, client=FakeClient(REPLY), on_phase=phases.append
    )

    assert manifest["count"] == 2
    assert phases == ["waiting", "parsing"]


def test_stopping_keeps_the_prompts_already_written():
    calls = {"n": 0}

    def stop_after_the_first_prompt():
        calls["n"] += 1
        return calls["n"] >= 8

    manifest = generate_variations(
        anchor="a deer",
        count=2,
        client=StreamingClient(REPLY),
        should_stop=stop_after_the_first_prompt,
    )

    assert manifest["incomplete"] == {"reason": "stopped", "error": None}
    assert [p["label"] for p in manifest["prompts"]] == ["Fawn"]


def test_a_dropped_connection_keeps_what_arrived_and_says_why():
    manifest = generate_variations(
        anchor="a deer",
        count=2,
        client=StreamingClient(REPLY, fail_after=8),
        on_phase=lambda p: None,
    )

    assert manifest["incomplete"]["reason"] == "error"
    assert "connection was closed" in manifest["incomplete"]["error"]
    assert [p["label"] for p in manifest["prompts"]] == ["Fawn"]


def test_a_dropped_connection_before_any_prompt_is_an_error():
    with pytest.raises(ConnectionError):
        generate_variations(
            anchor="a deer",
            count=2,
            client=StreamingClient(REPLY, fail_after=1),
            on_phase=lambda p: None,
        )


@pytest.mark.parametrize("client", [FakeClient, StreamingClient])
def test_a_reply_cut_at_the_token_limit_keeps_the_prompts_shown(client):
    shown: list[int] = []
    manifest = generate_variations(
        anchor="a deer",
        count=2,
        client=client(REPLY[: REPLY.index("elder stag")]),
        on_partial=lambda done, writing: shown.append(len(done)),
    )

    assert [p["label"] for p in manifest["prompts"]] == ["Fawn"]
    assert manifest["incomplete"] == {"reason": "error", "error": None}
    if client is StreamingClient:
        assert shown[-1] == 1
