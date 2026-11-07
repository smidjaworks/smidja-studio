"""Agent sessions and token use (docs/adr/0001, phase 5): a chat's turns kept as one session until
it is cleared, an MCP agent's calls by client until it is idle, transcripts without a picture's
bytes, sessions and old token counts dropped and carried over, and the routes."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from conftest import ScriptedModel, get_json, post_json
from pydantic_ai.messages import (
    BinaryContent,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)

from asset_workbench.audit import AgentSessions, AuditLog
from asset_workbench.audit import sessions as sessions_module
from asset_workbench.audit.sessions import transcript
from asset_workbench.audit.store import MIGRATIONS, open_engine
from prompt_forge import Reply, ToolCall
from workbench_agent import TurnRecord, Usage
from workbench_audit import AuditEntry


def record(**more) -> TurnRecord:
    fields = {
        "model": "qwen3",
        "provider": "local",
        "calls": [{"id": "c1", "tool": "add_note", "args": {}, "status": "done"}],
        "usage": Usage(requests=2, tokens_in=100, tokens_out=20, cache_in=40, cost=0.001),
        "ms": 1200,
        "ended": "done",
        "text": "I added it.",
    }
    return TurnRecord(**{**fields, **more})


def test_a_chats_turns_are_one_session_with_their_sums(tmp_path):
    log = AuditLog(tmp_path / "audit.sqlite3")
    try:
        kept = AgentSessions(log)
        kept.chat("chat-a", project="p", board="3", line="add moths").turn(record())
        kept.chat("chat-a", project="p", board="3", line="and lanterns").turn(
            record(ended="stopped", usage=Usage(requests=1, tokens_in=50, tokens_out=5))
        )
        log.flush()
        (listed,) = kept.listed()
        assert listed["kind"] == "chat" and listed["title"] == "add moths"
        assert (listed["turns"], listed["calls"], listed["tokens_in"]) == (2, 2, 150)
        assert listed["cost"] == 0.001 and listed["client"] == "chat-3"
        one = kept.one("chat-a")
        assert [t["line"] for t in one["turn_list"]] == ["add moths", "and lanterns"]
        assert one["turn_list"][0]["cache_in"] == 40 and one["turn_list"][1]["cost"] is None
        assert one["turn_list"][0]["calls"][0]["tool"] == "add_note"
        assert kept.listed(kind="mcp") == [] and kept.listed(q="moths") == [listed]
        assert kept.forget("chat-a") and kept.one("chat-a") is None
        assert not kept.forget("chat-a")
    finally:
        log.close()


def test_an_agents_calls_are_one_session_until_it_is_idle(tmp_path, monkeypatch):
    log = AuditLog(tmp_path / "audit.sqlite3")
    times = iter(
        [
            "2026-11-06T10:00:00+00:00",
            "2026-11-06T10:20:00+00:00",
            "2026-11-06T11:00:00+00:00",
        ]
    )
    monkeypatch.setattr(sessions_module, "now", lambda: next(times))
    try:
        kept = AgentSessions(log)
        row = {"id": "x", "tool": "list_boards", "args": {}, "status": "done"}
        for _ in range(3):
            kept.mcp_call("mcp-1f", project="p", row=row, ms=5)
        log.flush()
        found = kept.listed(days=366)
        assert sorted(s["turns"] for s in found) == [1, 2]
        assert all(s["kind"] == "mcp" and s["tokens_in"] == 0 for s in found)
    finally:
        log.close()


def test_a_transcript_says_a_pictures_type_and_size_not_its_bytes():
    picture = BinaryContent(b"PNG-bytes" * 30, media_type="image/png")
    messages = [
        ModelRequest(parts=[UserPromptPart(["look", picture])]),
        ModelResponse(parts=[TextPart("a fox")]),
    ]
    dumped = transcript(messages)
    assert "image/png, about" in dumped and "iVBOR" not in dumped
    assert json.loads(dumped)[1]["parts"][0]["content"] == "a fox"
    assert transcript([]) is None


def test_token_use_is_counted_by_provider_and_use_with_its_cost(tmp_path):
    log = AuditLog(tmp_path / "audit.sqlite3")
    try:
        for use, cost in (("board.chat", 0.002), ("board.chat", None), ("prompts.write", 0.001)):
            detail = {"model": "deepseek-chat", "provider": "deepseek", "use": use}
            detail |= {"tokens_in": 10, "tokens_out": 2, "cache_in": 4}
            if cost is not None:
                detail["cost"] = cost
            log.record(AuditEntry(source="llm", action="request", detail=detail))
        log.flush()
        by_use = log.tokens(by="use")
        assert [(r["key"], r["calls"], r["priced"]) for r in by_use["rows"]] == [
            ("board.chat", 2, 1),
            ("prompts.write", 1, 1),
        ]
        assert by_use["total"]["cache_in"] == 12 and by_use["total"]["cost"] == 0.003
        assert [r["key"] for r in log.tokens(by="provider")["rows"]] == ["deepseek"]
        assert log.tokens()["today"]["calls"] == 3  # the log dock's shape is as it was
    finally:
        log.close()


def test_counts_kept_before_providers_and_uses_carry_over_as_unknown(tmp_path):
    path = tmp_path / "audit.sqlite3"
    engine = open_engine(path)
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "0002")
        connection.execute(
            sa.text("INSERT INTO token_counts VALUES ('2026-11-01', 'qwen', 'p', 3, 30, 9)")
        )
    engine.dispose()
    log = AuditLog(path)
    try:
        rows = log.tokens(days=366, by="provider")["rows"]
        assert [(r["key"], r["calls"], r["tokens_in"]) for r in rows] == [("", 3, 30)]
    finally:
        log.close()


def test_sessions_last_active_a_month_ago_are_dropped_with_the_trail(tmp_path, monkeypatch):
    path = tmp_path / "audit.sqlite3"
    log = AuditLog(path)
    old = (datetime.now(UTC) - timedelta(days=40)).isoformat()
    monkeypatch.setattr(sessions_module, "now", lambda: old)
    AgentSessions(log).chat("chat-old", project="p", board="1", line="hi").turn(record())
    log.close()
    again = AuditLog(path)
    try:
        assert AgentSessions(again).listed(days=366) == []
    finally:
        again.close()


# ---- over HTTP ---------------------------------------------------------------------------------


def until_listed(workbench, path: str, count: int, turns: int = 0) -> list[dict]:
    """The sessions once ``count`` are listed (and the first has ``turns``): the writer batches."""
    end = time.time() + 5
    while True:
        found = get_json(workbench.base, path)["sessions"]
        enough = len(found) >= count and (not turns or found[0]["turns"] >= turns)
        if enough or time.time() > end:
            return found
        time.sleep(0.05)


def test_a_chat_is_a_session_until_it_is_cleared(workbench):
    workbench.fakes.chat = lambda: ScriptedModel(
        Reply("", [ToolCall("c1", "add_note", {"text": "# Moths"}, raw="{}")]), Reply("added.")
    )
    board_id = get_json(workbench.base, "/board/boards")["active"]
    chat = f"/board/boards/{board_id}/chat"
    for line in ("add moths", "again"):
        status, _ = post_json(workbench.base, chat, {"text": line})
        assert status == 200
    (session,) = until_listed(workbench, "/agent/sessions.json?kind=chat", 1, turns=2)
    assert session["board"] == board_id and session["title"] == "add moths"
    one = get_json(workbench.base, f"/agent/sessions/{session['id']}.json")
    assert [t["line"] for t in one["turn_list"]] == ["add moths", "again"]
    assert one["turn_list"][0]["calls"][0]["tool"] == "add_note"
    assert one["turn_list"][0]["transcript"] and one["turn_list"][0]["request_id"]
    assert "session" not in get_json(workbench.base, chat)

    post_json(workbench.base, chat, None, method="DELETE")
    post_json(workbench.base, chat, {"text": "after clearing"})
    assert len(until_listed(workbench, "/agent/sessions.json?kind=chat", 2)) == 2

    path = f"/agent/sessions/{session['id']}"
    status, _ = post_json(workbench.base, path, None, method="DELETE")
    assert status == 200
    status, gone = post_json(workbench.base, path, None, method="DELETE")
    assert status == 404 and gone["code"] == "agent.no_session"


def test_an_agents_calls_are_kept_under_its_client(workbench):
    headers = {"X-Agent-Client": "mcp-test"}
    status, _ = post_json(workbench.base, "/agent/tools/list_boards", {}, headers=headers)
    assert status == 200
    status, refused = post_json(
        workbench.base, "/agent/tools/read_board", {"board": "99"}, headers=headers
    )
    assert status >= 400
    (session,) = until_listed(workbench, "/agent/sessions.json?kind=mcp", 1, turns=2)
    assert session["client"] == "mcp-test"
    one = get_json(workbench.base, f"/agent/sessions/{session['id']}.json")
    assert [t["ended"] for t in one["turn_list"]] == ["done", "refused"]
    assert one["turn_list"][1]["calls"][0]["error"]["code"] == refused["code"]


def test_token_use_by_a_group_over_http(workbench):
    grouped = get_json(workbench.base, "/audit/usage.json?by=use")
    assert grouped["by"] == "use" and grouped["rows"] == []
    assert get_json(workbench.base, "/audit/usage.json")["by"] == "day"
    status, wrong = post_json(workbench.base, "/audit/usage.json?by=colour", None, method="GET")
    assert status == 400 and wrong["code"] == "audit.by_unknown"


def test_a_turn_keeps_no_transcript_while_transcripts_are_off(workbench):
    status, saved = post_json(workbench.base, "/settings", {"keep_transcripts": False})
    assert status == 200 and saved["keep_transcripts"] is False
    workbench.fakes.chat = lambda: ScriptedModel(Reply("hello."))
    board_id = get_json(workbench.base, "/board/boards")["active"]
    post_json(workbench.base, f"/board/boards/{board_id}/chat", {"text": "hi"})
    (session,) = until_listed(workbench, "/agent/sessions.json?kind=chat", 1, turns=1)
    (turn,) = get_json(workbench.base, f"/agent/sessions/{session['id']}.json")["turn_list"]
    # The line, its calls and its tokens are kept; what was said to the model is not.
    assert turn["line"] == "hi" and turn["transcript"] is None


def test_token_use_on_one_day(tmp_path):
    log = AuditLog(tmp_path / "audit.sqlite3")
    try:
        detail = {"model": "qwen3", "provider": "local", "use": "board.chat", "tokens_in": 10}
        log.record(AuditEntry(source="llm", action="request", detail=detail))
        log.flush()
        today = log.tokens()["today"]["day"]
        on_today = log.tokens(by="model", day=today)
        assert on_today["day"] == today and on_today["total"]["tokens_in"] == 10
        assert log.tokens(by="model", day="2001-01-01")["rows"] == []
    finally:
        log.close()


def test_a_day_over_http_must_be_a_date(workbench):
    status, answer = post_json(
        workbench.base, "/audit/usage.json?by=model&day=yesterday", None, method="GET"
    )
    assert status == 400, answer
    assert get_json(workbench.base, "/audit/usage.json?by=model&day=2001-01-01")["rows"] == []
