"""Whether each connection still answers (checks/, docs/spec/checks.md): the generic registry and
scheduler with a kind of their own, and the workbench's checks through their routes."""

from __future__ import annotations

import asyncio
import threading

import pytest
from conftest import FakeComfyClient, FakeCompleter, get_json, post_json, put_json, until

from asset_workbench.checks import Check, CheckRegistry, Outcome, Scheduler
from asset_workbench.checks.kinds import app_checks
from asset_workbench.services.feature_service import FeatureService
from asset_workbench.services.llm_service import LlmService
from asset_workbench.services.settings_service import SettingsService
from asset_workbench.services.voice_server import VoiceServer
from asset_workbench.web import app as web_app


class Clock:
    """A monotonic clock a test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class Service:
    """A service of a kind the workbench never had: it answers while ``up``."""

    def __init__(self) -> None:
        self.up = True
        self.asked = 0

    def run(self) -> Outcome:
        self.asked += 1
        if not self.up:
            raise ConnectionError("the kettle is cold")
        return Outcome(True, "boiling")


def _scheduler(*checks: Check, clock: Clock, every=None, heard=None) -> Scheduler:
    registry = CheckRegistry()
    registry.add(lambda: checks)
    return Scheduler(
        registry,
        every,
        clock=clock,
        now=lambda: "2026-11-16T10:00:00+00:00",
        on_answer=(lambda check, answer: heard.append((check.id, answer.ok)))
        if heard is not None
        else None,
    )


def _run(go) -> None:
    """Run a test's coroutine on a loop of its own, in a thread: a browser test before it may
    have left a loop running on this one."""
    failed: list[BaseException] = []

    def main() -> None:
        try:
            asyncio.run(go())
        except BaseException as exc:  # noqa: BLE001 -- raised again in the test's thread
            failed.append(exc)

    thread = threading.Thread(target=main)
    thread.start()
    thread.join(30)
    if failed:
        raise failed[0]


async def _settle(scheduler: Scheduler) -> None:
    """Wait for the runs the last tick started."""
    for _ in range(200):
        if not any(scheduler.is_running(c.id) for c in scheduler.registry.checks()):
            return
        await asyncio.sleep(0.01)


def test_a_new_kind_is_a_provider_and_runs_at_its_interval_from_the_start():
    service, clock = Service(), Clock()
    kettle = Check("kettle", "teapot", "the kettle", service.run, every=5)
    scheduler = _scheduler(kettle, clock=clock)

    async def go():
        assert await scheduler.tick() == []  # not at once: one interval in
        clock.now = 4 * 60
        assert await scheduler.tick() == []
        clock.now = 5 * 60
        assert await scheduler.tick() == ["kettle"]
        await _settle(scheduler)
        assert await scheduler.tick() == []  # counted from that run
        clock.now = 10 * 60
        assert await scheduler.tick() == ["kettle"]
        await _settle(scheduler)

    _run(go)
    assert service.asked == 2
    last = scheduler.last("kettle")
    assert last is not None and last.ok and last.message == "boiling"
    assert last.at == "2026-11-16T10:00:00+00:00" and last.latency_ms >= 0


def test_the_start_asks_each_one_set_up_once_whatever_its_interval():
    asked, bare, broken, clock = Service(), Service(), Service(), Clock()

    def cannot_tell() -> bool:
        raise OSError("the keyring is locked")

    scheduler = _scheduler(
        Check("kettle", "teapot", "the kettle", asked.run),  # no interval: only now
        Check("bare", "teapot", "no key yet", bare.run, every=5, is_set_up=lambda: False),
        Check("locked", "teapot", "no telling", broken.run, is_set_up=cannot_tell),
        clock=clock,
    )

    async def go():
        assert await scheduler.ask_at_start() == ["kettle"]
        await _settle(scheduler)
        assert await scheduler.ask_at_start() == []  # asked already
        clock.now = 5 * 60
        assert await scheduler.tick() == ["bare"]  # its interval runs all the same
        await _settle(scheduler)

    _run(go)
    assert (asked.asked, bare.asked, broken.asked) == (1, 1, 0)


def test_an_interval_of_0_runs_only_when_asked_and_the_chosen_one_wins_over_the_default():
    service, clock = Service(), Clock()
    kettle = Check("kettle", "teapot", "the kettle", service.run, every=5)
    chosen = {"kettle": 0}
    scheduler = _scheduler(kettle, clock=clock, every=lambda check: chosen[check.id])

    async def go():
        clock.now = 3600
        assert await scheduler.tick() == []
        answer = await scheduler.run_now("kettle")
        assert answer.ok
        chosen["kettle"] = 1
        clock.now += 60
        assert await scheduler.tick() == ["kettle"]
        await _settle(scheduler)

    _run(go)
    assert service.asked == 2


def test_a_failure_is_its_answer_and_a_recovery_follows_it_in_the_history():
    service, clock, heard = Service(), Clock(), []
    kettle = Check("kettle", "teapot", "the kettle", service.run, every=1)
    scheduler = _scheduler(kettle, clock=clock, heard=heard)

    async def go():
        service.up = False
        failed = await scheduler.run_now("kettle")
        assert not failed.ok and failed.message == "the kettle is cold"
        service.up = True
        assert (await scheduler.run_now("kettle")).ok

    _run(go)
    assert [a.ok for a in scheduler.answers("kettle")] == [False, True]
    assert heard == [("kettle", False), ("kettle", True)]


def test_a_run_that_does_not_answer_in_time_is_no_answer_and_is_not_started_again_meanwhile():
    clock, release = Clock(), threading.Event()

    def hangs() -> Outcome:
        release.wait(5)
        return Outcome(True, "late")

    slow = Check("slow", "teapot", "slow", hangs, every=1, timeout_s=0.05)
    scheduler = _scheduler(slow, clock=clock)

    async def go():
        answer = await scheduler.run_now("slow")
        assert not answer.ok and "no answer within 0.05 s" in answer.message
        # Its thread still runs: the next tick leaves it alone.
        clock.now = 600
        assert scheduler.is_running("slow")
        assert await scheduler.tick() == []
        release.set()
        await _settle(scheduler)
        assert await scheduler.tick() == ["slow"]
        await _settle(scheduler)

    _run(go)
    assert [a.ok for a in scheduler.answers("slow")] == [False, True]


def test_one_run_at_a_time_and_only_the_last_ten_answers_are_kept():
    service, clock = Service(), Clock()
    kettle = Check("kettle", "teapot", "the kettle", service.run)
    scheduler = _scheduler(kettle, clock=clock)

    async def go():
        both = await asyncio.gather(scheduler.run_now("kettle"), scheduler.run_now("kettle"))
        assert both[0] is both[1]
        for _ in range(12):
            await scheduler.run_now("kettle")

    _run(go)
    assert service.asked == 13
    assert len(scheduler.answers("kettle")) == 10


def test_a_provider_that_fails_hides_only_its_own_checks():
    service = Service()
    registry = CheckRegistry()

    def broken():
        raise RuntimeError("no")

    registry.add(broken)
    registry.add(lambda: [Check("kettle", "teapot", "the kettle", service.run)])
    assert [c.id for c in registry.checks()] == ["kettle"]


# -- the workbench's checks, through their routes --------------------------------------------


class _Down(FakeCompleter):
    def complete(self, messages):
        raise ConnectionError("the model is not there")


def _by_id(base):
    return {c["id"]: c for c in get_json(base, "/checks")["checks"]}


def test_the_workbench_checks_comfyui_and_the_llm_and_web_search_while_it_is_on(workbench):
    answer = get_json(workbench.base, "/checks")
    assert answer["intervals"] == [0, 1, 5, 15, 60]
    checks = {c["id"]: c for c in answer["checks"]}
    assert list(checks) == ["comfyui", "llm"]
    # A local LLM is asked every 5 minutes; nothing was asked since the start.
    assert checks["llm"]["every"] == 5 and checks["llm"]["paid"] is False
    assert checks["comfyui"]["every"] == 1
    assert checks["llm"]["last"] is None and checks["llm"]["history"] == []

    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    web = _by_id(workbench.base)["web_search"]
    # Tavily, the default, is a hosted search: only when asked.
    assert web["kind"] == "websearch" and web["every"] == 0


@pytest.fixture
def asks_at_start(monkeypatch):
    """The server asks its connections as it starts, as it does outside the tests."""
    monkeypatch.setattr(web_app, "CHECKS_AT_START", True)


def test_the_connections_are_asked_as_the_server_starts(asks_at_start, workbench):
    answered = until(lambda: _by_id(workbench.base)["llm"]["last"])
    assert answered["ok"] is True
    assert until(lambda: _by_id(workbench.base)["comfyui"]["last"])["ok"] is True


def test_the_start_leaves_alone_an_llm_or_a_search_with_no_key(workbench):
    settings = SettingsService(workbench.home / "start.json", workbench.key_store)
    settings.update({"llm_provider": "deepseek", "llm_model": "deepseek-chat"})
    features = FeatureService(settings)
    features.change({"web-search": True})
    llm = LlmService(settings, None)
    registry = app_checks(settings, llm, None, features, VoiceServer(settings))

    def set_up():
        return {c.id for c in registry.checks() if c.id != "comfyui" and c.is_set_up()}

    assert set_up() == set()
    settings.update({"llm_provider": "deepseek", "llm_api_key": "sk-1"})
    assert set_up() == {"llm"}
    settings.update({"search_provider": "smidja-search"})  # an address, no key
    assert set_up() == {"llm", "web_search"}


def test_a_hosted_llm_is_not_asked_by_itself(workbench):
    post_json(workbench.base, "/settings", {"llm_provider": "deepseek"})
    llm = _by_id(workbench.base)["llm"]
    assert llm["every"] == 0 and llm["paid"] is True and llm["default_every"] == 0


def test_a_custom_llm_asked_with_a_key_is_not_asked_by_itself(workbench):
    address = {"llm_provider": "custom", "llm_base_url": "https://one.example/v1"}
    post_json(workbench.base, "/settings", address)
    llm = _by_id(workbench.base)["llm"]
    assert llm["paid"] is False and llm["default_every"] == 5
    post_json(workbench.base, "/settings", {**address, "llm_api_key": "sk-1"})
    llm = _by_id(workbench.base)["llm"]
    assert llm["paid"] is True and llm["default_every"] == 0


def test_check_now_asks_the_llm_keeps_its_test_and_a_recovery_clears_the_failure(workbench):
    status, llm = post_json(workbench.base, "/checks/llm/run", {})
    assert status == 200 and llm["last"]["ok"] is True and llm["last"]["message"] == "stub-model"

    workbench.fakes.llm = _Down
    status, llm = post_json(workbench.base, "/checks/llm/run", {})
    assert status == 200 and llm["last"]["ok"] is False
    assert "the model is not there" in llm["last"]["message"]
    assert llm["last"]["error"]["code"] == "upstream.llm"
    # What it found is kept as the settings' test is: the model's state reads it.
    assert get_json(workbench.base, "/settings.json")["llm_tested"]["local"]["ok"] is False

    workbench.fakes.llm = FakeCompleter
    status, llm = post_json(workbench.base, "/checks/llm/run", {})
    assert [a["ok"] for a in llm["history"]] == [True, False, True]
    assert get_json(workbench.base, "/settings.json")["llm_tested"]["local"]["ok"] is True


def test_check_now_asks_comfyui_afresh(workbench):
    class Down(FakeComfyClient):
        down = True

    workbench.fakes.comfy = lambda: Down()
    status, comfy = post_json(workbench.base, "/checks/comfyui/run", {})
    assert status == 200 and comfy["last"]["ok"] is False
    assert comfy["last"]["error"]["code"] == "upstream.comfy"
    assert get_json(workbench.base, "/comfy/health")["ok"] is False


def test_an_interval_is_kept_in_the_settings_only_while_it_differs_from_the_default(workbench):
    status, llm = put_json(workbench.base, "/checks/llm", {"every": 15})
    assert status == 200 and llm["every"] == 15 and llm["default_every"] == 5
    assert get_json(workbench.base, "/settings.json")["check_every"] == {"llm": 15}
    assert _by_id(workbench.base)["llm"]["every"] == 15

    put_json(workbench.base, "/checks/llm", {"every": 5})
    assert get_json(workbench.base, "/settings.json")["check_every"] == {}


def test_an_unknown_check_or_interval_is_refused_by_code(workbench):
    status, refused = put_json(workbench.base, "/checks/llm", {"every": 7})
    assert status == 400 and refused["code"] == "check.every_unknown"
    assert refused["params"] == {"allowed": "0, 1, 5, 15, 60"}
    status, refused = post_json(workbench.base, "/checks/kettle/run", {})
    assert status == 404 and refused["code"] == "check.unknown"
    status, refused = put_json(workbench.base, "/checks/kettle", {"every": 5})
    assert status == 404 and refused["params"] == {"id": "kettle"}
    # Web search has no check while its feature is off.
    status, refused = post_json(workbench.base, "/checks/web_search/run", {})
    assert status == 404
