"""Settings › voice server (ADR 0014): its row under connections, why it is down, and starting it."""

from __future__ import annotations

from conftest import features_on
from playwright.sync_api import expect
from workbench_voice import Health

from asset_workbench.services.voice_server import VoiceServer

from .test_shell import connection, open_settings, open_stage


def test_a_voice_server_that_is_down_says_why_and_is_started(workbench, page, monkeypatch):
    stands = [Health("down", "the voice service is not running at http://127.0.0.1:8645")]
    monkeypatch.setattr(VoiceServer, "health", lambda self: stands[-1])

    def start(self) -> Health:
        stands.append(Health("ok"))
        return stands[-1]

    monkeypatch.setattr(VoiceServer, "start", start)
    features_on(workbench.base, "voices")
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "connections")
    row = connection(dialog, "voice server")
    expect(row.locator(".set-row-hint")).to_have_text(
        "makes voices and records lines · http://127.0.0.1:8645"
    )
    row.get_by_role("button", name="check voice server now").click()
    expect(row.locator(".conn")).to_contain_text("no answer")
    row.get_by_role("button", name="set up voice server").click()

    expect(dialog.locator(".set-problem")).to_contain_text("not running at")
    dialog.get_by_role("button", name="start it").click()
    expect(dialog.locator(".set-head-tools .conn")).to_have_text("connected")
    expect(dialog.locator(".set-problem")).to_have_count(0)
    expect(dialog.get_by_role("button", name="start it")).to_have_count(0)


def test_the_voice_server_has_a_section_only_while_voices_are_on(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    expect(dialog.get_by_role("tab", name="web search")).to_have_count(0)
    expect(dialog.get_by_role("tab", name="voice server")).to_have_count(0)
