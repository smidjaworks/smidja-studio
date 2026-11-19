"""The audit trail: what lands in audit.sqlite3, how the log dock reads it, and the file itself."""

from __future__ import annotations

import json
import threading
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import get_json, post_json, render, until

from asset_workbench.audit import AuditLog
from asset_workbench.audit.schema import entries, metadata
from asset_workbench.services.catalog_database import CatalogDatabase
from workbench_audit import AuditEntry


def trail(workbench, **params) -> list[dict]:
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return get_json(workbench.base, "/audit.json" + (f"?{query}" if query else ""))["entries"]


def trail_until(workbench, check, seconds: float = 5.0, **params) -> list[dict]:
    """The trail once ``check(entries)`` holds (the writer batches every fifth of a second)."""

    def held():
        found = trail(workbench, **params)
        return found if check(found) else None

    return until(held, seconds)


def test_a_change_is_one_entry_and_a_read_none(workbench):
    get_json(workbench.base, "/prompts.json")
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    found = trail_until(
        workbench, lambda es: any(e["source"] == "request" for e in es), source="request"
    )
    assert [e["action"] for e in found] == ["POST /prompts/generate"]
    [entry] = found
    assert entry["status"] == "200" and entry["project"] == str(workbench.project)
    assert '"anchor": "a deer"' in entry["detail"]["body"]


def test_every_post_that_only_previews_is_a_post_route():
    # Read off the routers as create_app mounts them, not /openapi.json: a fresh app builds the
    # whole schema on that request, which under load took long enough for the connection to drop.
    from asset_workbench.web.app import NOT_CHANGES, ROUTERS
    from sprite_workbench import STAGE_ROUTERS

    def posts(routers, prefix=""):
        return {
            prefix + r.path
            for router in routers
            for r in router.routes
            if "POST" in getattr(r, "methods", ())
        }

    mounted = posts(ROUTERS) | posts(STAGE_ROUTERS, "/build")
    assert set(NOT_CHANGES) - mounted == set()


def test_the_log_spec_names_every_post_that_only_previews():
    # docs/spec/sections/log.md lists them; a new one there keeps the list true.
    from asset_workbench.web.app import NOT_CHANGES

    spec = Path(__file__).resolve().parents[4] / "docs" / "spec" / "sections" / "log.md"
    text = spec.read_text(encoding="utf-8")
    assert [path for path in NOT_CHANGES if f"`{path}`" not in text] == []


def test_a_post_that_only_previews_is_not_logged(workbench):
    post_json(workbench.base, "/settings/test", {})
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 1})
    found = trail_until(
        workbench, lambda es: any(e["source"] == "request" for e in es), source="request"
    )
    assert [e["action"] for e in found] == ["POST /prompts/generate"]


def test_the_writers_call_is_filed_under_the_request_that_made_it(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    found = trail_until(workbench, lambda es: len(es) >= 2)
    llm = next(e for e in found if e["source"] == "llm")
    request = next(e for e in found if e["source"] == "request")
    assert llm["action"] == "request" and llm["target"].startswith("stub-model")
    assert llm["request_id"] == request["request_id"]
    assert llm["status"] == "340 tokens out · no tools"
    assert llm["detail"] == {
        "model": "stub-model",
        "provider": "local",
        "use": "prompts.write",
        "tokens_in": 120,
        "tokens_out": 340,
        "cache_in": 0,
        "searches": 0,
    }


def test_the_use_of_each_call_is_counted(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    trail_until(workbench, lambda es: len(es) >= 1, source="llm")
    used = get_json(workbench.base, "/audit/usage.json?by=use")
    assert [(row["key"], row["calls"]) for row in used["rows"]] == [("prompts.write", 1)]


def test_a_chat_turns_requests_are_filed_under_its_request_with_their_tokens(workbench):
    board_id = get_json(workbench.base, "/board/boards")["active"]
    post_json(workbench.base, f"/board/boards/{board_id}/chat", {"text": "hello"})
    found = trail_until(workbench, lambda es: len(es) >= 1, source="llm")
    llm = found[0]
    assert llm["action"] == "request" and llm["target"].startswith("stub-model")
    assert llm["detail"]["provider"] == "local" and llm["detail"]["tokens_in"] > 0
    counted = get_json(workbench.base, "/audit/tokens.json")
    assert counted["today"]["calls"] == 1


def test_the_tokens_the_writer_used_are_counted_per_day_and_model(workbench):
    for _ in range(2):
        post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    trail_until(workbench, lambda es: len(es) >= 2, source="llm")
    counted = get_json(workbench.base, "/audit/tokens.json")
    assert counted["today"] == {
        "day": counted["today"]["day"],
        "calls": 2,
        "tokens_in": 240,
        "tokens_out": 680,
    }
    assert [(d["model"], d["calls"]) for d in counted["days"]] == [("stub-model", 2)]
    elsewhere = get_json(workbench.base, "/audit/tokens.json?project=elsewhere")
    assert elsewhere["today"]["calls"] == 0 and elsewhere["days"] == []


def test_a_render_is_a_job_with_its_comfy_calls_under_it(workbench):
    made = len(render(workbench))
    found = trail_until(
        workbench, lambda es: any(e["status"] == f"{made} made" for e in es), source="job,comfy"
    )
    job = [e for e in found if e["source"] == "job"]
    assert [e["status"] for e in job] == [f"{made} made", "started"]  # newest first
    job_id = job[0]["job_id"]
    comfy = [e["action"] for e in found if e["source"] == "comfy"]
    assert (
        comfy.count("FakeComfyClient.queue") == made
        and comfy.count("FakeComfyClient.await_prompt") == made
    )
    assert all(e["job_id"] == job_id and e["project"] == str(workbench.project) for e in found)


def test_a_key_sent_to_settings_is_not_in_the_trail(workbench):
    post_json(workbench.base, "/settings", {"llm_provider": "openai", "llm_api_key": "sk-secret-1"})
    found = trail_until(workbench, lambda es: bool(es), source="request")
    assert "sk-secret-1" not in json.dumps(found)
    assert '"llm_api_key": "•••"' in found[0]["detail"]["body"]


def test_a_refusal_is_a_warning_with_its_message(workbench):
    status, _ = post_json(workbench.base, "/settings", {"comfy_host": "nope"})
    assert status == 400
    found = trail_until(workbench, lambda es: bool(es), level="warn")
    assert (found[0]["level"], found[0]["status"]) == ("warn", "400")
    assert found[0]["target"] == "comfy_host must be an http:// or https:// URL"


def test_the_trail_filters_and_refuses_what_it_does_not_know(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox", "count": 1})
    trail_until(workbench, lambda es: len(es) >= 2)
    assert {e["source"] for e in trail(workbench, source="llm")} == {"llm"}
    assert trail(workbench, q="prompts/generate")[0]["action"] == "POST /prompts/generate"
    assert trail(workbench, project="elsewhere") == []
    assert post_json(workbench.base, "/audit.json", {})[0] == 404
    with_bad = urllib.request.Request(workbench.base + "/audit.json?level=loud")
    try:
        urllib.request.urlopen(with_bad)
        raise AssertionError("a level it does not know was taken")
    except urllib.error.HTTPError as error:
        assert error.code == 400


def test_the_stream_sends_what_is_written_after_it_opened(workbench):
    last = get_json(workbench.base, "/audit.json")["last_id"]
    lines: list[str] = []

    def tail():
        with urllib.request.urlopen(
            f"{workbench.base}/audit/stream?after_id={last}", timeout=10
        ) as stream:
            for raw in stream:
                lines.append(raw.decode("utf-8").rstrip("\n"))
                if lines[-1].startswith("data: "):
                    return

    reader = threading.Thread(target=tail, daemon=True)
    reader.start()
    post_json(workbench.base, "/settings", {"show_log": True})
    reader.join(10)
    assert "event: entry" in lines
    entry = json.loads(lines[-1].removeprefix("data: "))
    assert entry["action"] == "POST /settings" and entry["id"] > last


def test_a_reconnecting_stream_goes_on_from_its_last_event_id(workbench):
    # The browser sends Last-Event-ID when it reconnects; it wins over the after_id in the URL.
    post_json(workbench.base, "/settings", {"show_log": True})
    trail_until(workbench, lambda es: bool(es))
    last = get_json(workbench.base, "/audit.json")["last_id"]
    assert last > 0
    first: list[dict] = []

    def tail():
        asked = urllib.request.Request(
            f"{workbench.base}/audit/stream?after_id=0", headers={"Last-Event-ID": str(last)}
        )
        with urllib.request.urlopen(asked, timeout=10) as stream:
            for raw in stream:
                line = raw.decode("utf-8").rstrip("\n")
                if line.startswith("data: "):
                    first.append(json.loads(line.removeprefix("data: ")))
                    return

    reader = threading.Thread(target=tail, daemon=True)
    reader.start()
    post_json(workbench.base, "/settings", {"show_log": False})
    reader.join(10)
    assert first and first[0]["id"] > last


def test_the_log_button_is_off_until_settings_turn_it_on(workbench):
    assert get_json(workbench.base, "/settings.json")["show_log"] is False
    status, saved = post_json(workbench.base, "/settings", {"show_log": True})
    assert status == 200 and saved["show_log"] is True


# ---- the file ----------------------------------------------------------------------------


def test_the_migrations_make_the_table_the_code_describes(tmp_path):
    log = AuditLog(tmp_path / "audit.sqlite3")
    try:
        log.flush()  # the writer opens (and migrates) the file before it answers this
        engine = sa.create_engine(f"sqlite:///{tmp_path / 'audit.sqlite3'}")
        with engine.connect() as connection:
            context = MigrationContext.configure(
                connection, opts={"version_table": "audit_version"}
            )
            assert compare_metadata(context, metadata) == []
        engine.dispose()
    finally:
        log.close()


def test_writes_are_batched_kept_in_order_and_tailed_from_memory(tmp_path):
    log = AuditLog(tmp_path / "audit.sqlite3")
    try:
        for n in range(30):
            log.record(AuditEntry(source="job", action=f"step {n}"))
        log.flush()
        newest = log.query(limit=5)
        assert [e["action"] for e in newest] == [f"step {n}" for n in range(29, 24, -1)]
        assert [e["action"] for e in log.tail(newest[1]["id"])] == ["step 29"]
        assert log.query(before_id=newest[-1]["id"], limit=1)[0]["action"] == "step 24"
    finally:
        log.close()


def test_entries_older_than_a_month_are_dropped_when_the_file_opens(tmp_path):
    path = tmp_path / "audit.sqlite3"
    log = AuditLog(path)
    old = (datetime.now(UTC) - timedelta(days=40)).isoformat()
    log.record(AuditEntry(source="job", action="old", at=old))
    log.record(AuditEntry(source="job", action="new"))
    log.close()
    again = AuditLog(path)
    try:
        assert [e["action"] for e in again.query()] == ["new"]
    finally:
        again.close()


def test_token_counts_add_up_and_outlive_the_entries(tmp_path):
    path = tmp_path / "audit.sqlite3"
    log = AuditLog(path)
    old = (datetime.now(UTC) - timedelta(days=40)).isoformat()
    for at, n in ((old, 5), (None, 7), (None, 11)):
        log.record(
            AuditEntry(
                source="llm",
                action="Client.complete",
                project="p",
                **({"at": at} if at else {}),
                detail={"model": "qwen", "tokens_in": n, "tokens_out": 2 * n},
            )
        )
    log.record(
        AuditEntry(source="llm", action="Client.complete", detail={"model": "qwen"})
    )  # no counts sent
    log.close()
    again = AuditLog(path)
    try:
        counted = again.tokens(days=60)
        assert (
            counted["today"]["calls"],
            counted["today"]["tokens_in"],
            counted["today"]["tokens_out"],
        ) == (2, 18, 36)
        assert [d["tokens_in"] for d in counted["days"]] == [
            18,
            5,
        ]  # the old day's entry is gone, its count is not
    finally:
        again.close()


def test_a_file_that_cannot_be_opened_is_said_once_and_not_tried_again(tmp_path, capsys):
    path = tmp_path / "audit.sqlite3"
    path.write_bytes(b"not a database, " * 64)
    log = AuditLog(path)
    for n in range(3):
        log.record(AuditEntry(source="request", action=f"POST /{n}"))
        log.flush()
    assert log.last_id == 0
    assert capsys.readouterr().err.count("audit trail: could not open") == 1
    log.close()
    assert log.last_id == 0


def test_closing_writes_what_was_still_queued(tmp_path):
    path = tmp_path / "audit.sqlite3"
    log = AuditLog(path)
    for n in range(5):
        log.record(AuditEntry(source="request", action=f"POST /{n}"))
    log.close()
    engine = sa.create_engine(f"sqlite:///{path}")
    with engine.connect() as connection:
        assert connection.execute(sa.select(sa.func.count()).select_from(entries)).scalar() == 5
    engine.dispose()


def test_the_catalog_and_the_trail_can_be_made_at_the_same_moment(tmp_path):
    # Alembic's migration context is process-wide: two files migrated on two threads at once
    # used to run each other's steps (the catalog lost its tables).
    for n in range(5):
        catalog = CatalogDatabase(tmp_path / f"catalog-{n}.sqlite3")
        logs: list[AuditLog] = []
        both = [
            threading.Thread(target=lambda c=catalog: c.writing().__enter__().close()),
            threading.Thread(
                target=lambda n=n, logs=logs: logs.append(AuditLog(tmp_path / f"audit-{n}.sqlite3"))
            ),
        ]
        for thread in both:
            thread.start()
        for thread in both:
            thread.join(30)
        with catalog.reading() as session:
            assert session.execute(sa.text("select count(*) from anim_types")).scalar() >= 0
        catalog.close()
        logs[0].close()
