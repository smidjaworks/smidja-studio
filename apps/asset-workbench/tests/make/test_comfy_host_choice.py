"""Which saved ComfyUI a render goes to: the one in use, the one its pipeline runs on, or the one
asked for (services/comfy_service.py ``on`` and ``host_for``; the render line's ``host``). What
says no host goes to the one in use, as everything did before there was a choice."""

from __future__ import annotations

import json

import pytest
from conftest import FakeComfyClient, get_json, post_json, put_json, refused, render, until

from asset_workbench import saved_connections as saved
from asset_workbench import settings
from asset_workbench.services.comfy_service import PROJECT_DIR, ComfyService
from asset_workbench.services.settings_service import SettingsService
from make.test_comfy_health import Down

LOCAL = "http://fake:8188"
CLOUD = "https://cloud.comfy.org"
FLUX = "global:flux.json"


@pytest.fixture
def cloud(workbench):
    """The id of a second saved host, *cloud*, not in use."""
    status, added = post_json(
        workbench.base, "/settings/comfy-hosts", {"name": "cloud", "url": CLOUD}
    )
    assert status == 200, added
    return next(h["id"] for h in added["comfy_hosts"] if h["name"] == "cloud")


def _runs_on(workbench, host, ref=FLUX):
    status, answer = put_json(
        workbench.base, "/generate/workflows/host", {"ref": ref, "host": host}
    )
    assert status == 200, answer
    return answer


def _queue(workbench, **fields):
    body = {"kind": "queue", "body": {"workflow": "flux.json", "images_per_prompt": 1}, **fields}
    return post_json(workbench.base, "/renders", body)


def _ended(workbench, job_id):
    def entry():
        listed = get_json(workbench.base, "/renders")["entries"]
        found = next(e for e in listed if e["id"] == job_id)
        return found if found["state"] in ("done", "failed", "stopped") else None

    return until(entry, seconds=10)


def _rendered_on(workbench):
    """The hosts something was rendered on, in order."""
    return [host for host, client in workbench.fakes.comfy_made if getattr(client, "queued", 0)]


# ---- where a render goes ------------------------------------------------------------------------


def test_with_nothing_said_a_render_goes_to_the_host_in_use_and_says_none(workbench, cloud):
    render(workbench, count=1)

    assert set(_rendered_on(workbench)) == {LOCAL}
    assert all("host" not in e for e in get_json(workbench.base, "/renders")["entries"])


def test_a_render_goes_to_the_host_its_pipeline_runs_on(workbench, cloud):
    render(workbench, count=1)
    workbench.fakes.comfy_made.clear()
    answer = _runs_on(workbench, cloud)
    assert answer["workflow"]["host"] == cloud

    status, asked = _queue(workbench)

    assert status == 200, asked
    assert asked["render"]["host"] == cloud
    assert _ended(workbench, asked["render"]["id"])["state"] == "done"
    assert set(_rendered_on(workbench)) == {CLOUD}
    # The host in use stays the one in use.
    assert get_json(workbench.base, "/settings.json")["comfy_host"] == LOCAL


def test_a_host_asked_for_wins_over_the_pipelines(workbench, cloud):
    render(workbench, count=1)
    _runs_on(workbench, cloud)
    workbench.fakes.comfy_made.clear()

    _, asked = _queue(workbench, host=saved.FIRST_HOST)

    assert asked["render"]["host"] == saved.FIRST_HOST
    _ended(workbench, asked["render"]["id"])
    assert set(_rendered_on(workbench)) == {LOCAL}


def test_more_like_one_follows_the_pipeline_it_was_rendered_with(workbench, cloud):
    image = render(workbench, count=1)[0]
    _runs_on(workbench, cloud)
    workbench.fakes.comfy_made.clear()

    status, more = post_json(
        workbench.base, "/generate/more", {"image_id": image["id"], "count": 1}
    )

    assert status == 200, more
    assert set(_rendered_on(workbench)) == {CLOUD}


def test_a_sweep_and_an_again_take_a_host_too(workbench, cloud):
    image = render(workbench, count=1)[0]

    status, again = post_json(
        workbench.base, "/generate/again", {"render": image["id"], "seed": 5, "host": cloud}
    )
    assert status == 200, again
    assert again["render"]["host"] == cloud

    axes = [{"node": "3", "widget": "steps", "values": [4, 8]}]
    body = {"workflow": "flux.json", "images_per_prompt": 1}
    status, swept = post_json(
        workbench.base, "/renders/sweep", {"body": body, "axes": axes, "host": cloud}
    )
    assert status == 200, swept
    assert [e["host"] for e in swept["renders"]] == [cloud, cloud]


def test_a_describe_goes_to_its_pipelines_host(workbench, cloud):
    image = render(workbench, count=1)[0]
    described = get_json(workbench.base, "/describe.json")
    ref = next(
        w["ref"]
        for w in get_json(workbench.base, "/generate/workflows")["workflows"]
        if w["type"] == "text"
    )
    assert described
    _runs_on(workbench, cloud, ref)
    workbench.fakes.comfy_made.clear()

    status, said = post_json(
        workbench.base,
        "/prompts/describe",
        {"render_id": image["id"], "question": "what is it", "workflow": ref},
    )

    assert status == 200, said
    assert set(_rendered_on(workbench)) == {CLOUD}


# ---- refused, or gone ---------------------------------------------------------------------------


def test_a_host_that_is_not_saved_is_refused_and_nothing_is_put_in_line(workbench):
    render(workbench, count=1)
    before = len(get_json(workbench.base, "/renders")["entries"])

    status, said = _queue(workbench, host="nope")
    assert (status, said["code"]) == (404, "settings.host_unknown")
    status, said = put_json(
        workbench.base, "/generate/workflows/host", {"ref": FLUX, "host": "nope"}
    )

    assert (status, said["code"]) == (404, "settings.host_unknown")
    assert len(get_json(workbench.base, "/renders")["entries"]) == before


def test_only_the_host_a_render_goes_to_has_to_answer(workbench, cloud):
    render(workbench, count=1)
    made = workbench.fakes.comfy_made

    def answers_but_not_the_cloud():
        return CloudDown()

    class CloudDown(FakeComfyClient):
        def system_stats(self, timeout=None):
            host = next(h for h, client in reversed(made) if client is self)
            return (Down if host == CLOUD else FakeComfyClient)().system_stats(timeout)

    workbench.fakes.comfy = answers_but_not_the_cloud

    status, _ = _queue(workbench, host=cloud)
    assert status == 502
    status, asked = _queue(workbench)
    assert status == 200, asked
    listed = {h["name"]: h for h in get_json(workbench.base, "/comfy/hosts")["hosts"]}
    assert listed["cloud"]["health"]["ok"] is False
    # What runs there is not checked, and only that.
    _runs_on(workbench, cloud)
    compat = get_json(workbench.base, "/generate/compat")
    assert (compat["live"], compat["unchecked"]) == (True, [FLUX])
    assert [h["health"]["ok"] for name, h in listed.items() if name != "cloud"] == [True]


def test_a_job_whose_host_is_no_longer_saved_fails_saying_so(workbench, cloud):
    render(workbench, count=1)
    post_json(workbench.base, "/renders/pause", {})
    _, asked = _queue(workbench, host=cloud)
    status, removed = post_json(
        workbench.base, f"/settings/comfy-hosts/{cloud}", {}, method="DELETE"
    )
    assert status == 200, removed

    post_json(workbench.base, "/renders/resume", {})

    ended = _ended(workbench, asked["render"]["id"])
    assert ended["state"] == "failed"
    assert ended["failure"]["code"] == "comfy.host_gone"


def test_an_agent_reads_which_host_a_render_went_to(workbench, cloud):
    render(workbench, count=1)
    _ended(workbench, _queue(workbench)[1]["render"]["id"])
    _ended(workbench, _queue(workbench, host=cloud)[1]["render"]["id"])

    _, listed = post_json(workbench.base, "/agent/tools/list_renders", {"limit": 2})

    assert [job.get("host") for job in listed["result"]["jobs"]] == ["cloud", None]
    assert "done, on cloud)" in listed["text"]


# ---- the hosts, listed --------------------------------------------------------------------------


def test_the_hosts_are_listed_with_what_runs_on_each(workbench, cloud):
    _runs_on(workbench, cloud)

    listed = get_json(workbench.base, "/comfy/hosts")["hosts"]

    assert [(h["name"], h["url"], h["in_use"], h["pipelines"]) for h in listed] == [
        ("this PC", LOCAL, True, []),
        ("cloud", CLOUD, False, [FLUX]),
    ]
    assert all(h["health"]["ok"] for h in listed)
    assert get_json(workbench.base, f"/comfy/health?host={cloud}")["host"] == CLOUD
    assert get_json(workbench.base, "/comfy/health")["host"] == LOCAL


def test_removing_a_host_or_a_pipeline_lets_go_of_what_ran_there(workbench, cloud):
    _runs_on(workbench, cloud)

    post_json(workbench.base, f"/settings/comfy-hosts/{cloud}", {}, method="DELETE")

    assert get_json(workbench.base, "/settings.json")["pipeline_hosts"] == {}
    listed = get_json(workbench.base, "/generate/workflows")["workflows"]
    assert all(w["host"] is None for w in listed)


# ---- kept in the settings -----------------------------------------------------------------------


def _service(path):
    return ComfyService(SettingsService(path), factory=lambda s: FakeComfyClient())


def test_a_games_own_pipeline_is_kept_under_the_games_id(tmp_path):
    path = tmp_path / "settings.json"
    hosts = [{"id": "a", "name": "a", "url": LOCAL}, {"id": "b", "name": "b", "url": CLOUD}]
    path.write_text(
        json.dumps({"comfy_host": LOCAL, "comfy_host_id": "a", "comfy_hosts": hosts}),
        encoding="utf-8",
    )
    service = _service(path)
    games = [tmp_path / "one", tmp_path / "two"]
    for game in games:
        (game / PROJECT_DIR).mkdir(parents=True)
        (game / PROJECT_DIR / "own.json").write_text("{}", encoding="utf-8")

    service.set_host("project:own.json", "b", games[0])

    assert service.host_for("project:own.json", games[0]) == "b"
    assert service.host_for("own.json", games[0]) == "b"
    assert service.host_for("project:own.json", games[1]) is None
    service.remove_workflow("project:own.json", games[0])
    assert settings.load(path)["pipeline_hosts"] == {}


def test_a_settings_file_from_before_the_choice_puts_every_pipeline_on_the_host_in_use(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"comfy_host": LOCAL}), encoding="utf-8")

    assert settings.load(path)["pipeline_hosts"] == {}
    assert _service(path).host_for("global:flux.json") is None


def test_a_hand_edited_choice_names_only_saved_hosts(tmp_path):
    path = tmp_path / "settings.json"
    written = {"comfy_host": LOCAL, "pipeline_hosts": {"global:a.json": "gone", "global:b.json": 3}}
    path.write_text(json.dumps(written), encoding="utf-8")

    assert settings.load(path)["pipeline_hosts"] == {}


def test_a_host_is_named_by_its_id_or_its_name():
    kept = {"comfy_hosts": [{"id": "x1", "name": "The Cloud", "url": CLOUD}]}

    assert saved.host_called(kept, "x1")["id"] == "x1"
    assert saved.host_called(kept, " the cloud ")["id"] == "x1"
    refused("settings.host_unknown", saved.host_called, kept, "cloud nine")


def test_a_name_two_hosts_have_is_refused_with_their_ids():
    kept = {
        "comfy_hosts": [
            {"id": "x1", "name": "Cloud", "url": CLOUD},
            {"id": "x2", "name": "cloud", "url": LOCAL},
        ]
    }

    no = refused("settings.host_ambiguous", saved.host_called, kept, "cloud")
    assert no.params == {"name": "cloud", "ids": "x1, x2"}
    assert saved.host_called(kept, "x2")["url"] == LOCAL


def test_a_pipeline_copied_into_the_game_runs_where_the_one_copied_does(workbench, cloud):
    path = _runs_on(workbench, cloud)["workflow"]["path"]

    status, copied = post_json(
        workbench.base, "/generate/import", {"path": path, "scope": "project"}
    )

    assert (status, copied["imported"]["host"]) == (200, cloud)


# ---- the agents ---------------------------------------------------------------------------------


def _tool(workbench, name, args):
    status, answer = post_json(workbench.base, f"/agent/tools/{name}", args)
    assert status == 200, answer
    return answer


def test_an_agent_reads_the_hosts_and_renders_on_one_by_its_name(workbench, cloud):
    render(workbench, count=1)
    _runs_on(workbench, cloud)
    listed = _tool(workbench, "list_pipelines", {})
    assert [(h["name"], h["in_use"], h["answers"]) for h in listed["result"]["hosts"]] == [
        ("this PC", True, True),
        ("cloud", False, True),
    ]
    rows = {row["ref"]: row for row in listed["result"]["pipelines"]}
    assert rows[FLUX]["host"] == "cloud"
    assert "runs on cloud" in listed["text"]

    asked = {"prompt": "a deer", "pipeline": "flux", "host": "This PC"}
    job = _tool(workbench, "generate", asked)["result"]["job_id"]

    entries = get_json(workbench.base, "/renders")["entries"]
    assert next(e for e in entries if e["id"] == job)["host"] == saved.FIRST_HOST


def test_with_one_host_the_agents_are_told_of_none(workbench):
    assert "hosts" not in _tool(workbench, "list_pipelines", {})["result"]
