import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pytest
from conftest import SRC, get_bytes, get_json, open_url, post_json, put_json, raw_status, render

from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.ui.pagebuild import module_source
from sprite_workbench.web.errors import Invalid


def test_settings_are_served_redacted(workbench):
    data = get_json(workbench.base, "/settings.json")
    assert data["llm_model"] == "stub-model"
    assert "llm_api_key" not in data  # the key is never echoed, in any form
    assert data["keys_set"]["local"] is False  # nothing stored yet
    assert any(p["id"] == "openai" for p in data["providers"])


def test_a_key_is_stored_per_provider_and_never_hits_disk(workbench):
    status, data = post_json(
        workbench.base,
        "/settings",
        {
            "llm_provider": "openai",
            "llm_base_url": "https://api.openai.com/v1",
            "llm_api_key": "sk-secret",
        },
    )
    assert status == 200, data
    assert data["keys_set"]["openai"] is True
    assert data["keys_set"]["local"] is False
    assert "llm_api_key" not in data

    # The key is in the keyring, not the settings file.
    assert workbench.key_store.get("llm:openai") == "sk-secret"
    on_disk = (workbench.home / "settings.json").read_text(encoding="utf-8")
    assert "sk-secret" not in on_disk


def test_a_failed_key_write_leaves_the_other_settings_untouched(workbench, monkeypatch):
    def refuse(provider, key):
        raise Invalid(
            "settings.keyring_store",
            "could not store the key in the OS keyring: {reason}",
            reason="no backend",
        )

    monkeypatch.setattr(workbench.key_store, "set", refuse)
    before = get_json(workbench.base, "/settings.json")["llm_model"]

    status, data = post_json(
        workbench.base, "/settings", {"llm_model": "changed", "llm_api_key": "sk-secret"}
    )

    assert status == 400
    assert "keyring" in data["message"]
    assert get_json(workbench.base, "/settings.json")["llm_model"] == before


def test_a_stored_key_can_be_cleared(workbench):
    post_json(workbench.base, "/settings", {"llm_provider": "openai", "llm_api_key": "sk-secret"})

    status, data = post_json(workbench.base, "/settings/clear-key", {"provider": "openai"})

    assert status == 200, data
    assert data["keys_set"]["openai"] is False
    assert workbench.key_store.get("llm:openai") is None


@pytest.mark.parametrize(
    "path, body, field",
    [
        ("/settings/clear-key", {"provider": "dalle"}, "provider"),
        ("/settings", {"llm_provider": "dalle"}, "llm_provider"),
    ],
)
def test_an_unknown_provider_is_refused(workbench, path, body, field):
    status, data = post_json(workbench.base, path, body)
    assert status == 400
    assert field in data["message"]


def test_the_llm_connection_test_reaches_the_backend(workbench):
    # The fake completer answers, so a test against the saved settings succeeds.
    status, data = post_json(workbench.base, "/settings/test", {})
    assert status == 200, data
    assert data["ok"] is True
    assert data["model"] == "stub-model"
    assert "ms" in data


def test_state_reports_the_open_project(workbench):
    data = get_json(workbench.base, "/state.json")
    assert set(data["stages"]) == {"prompts", "generate"}


def test_the_prompts_stage_generates_and_saves(workbench):
    status, data = post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    assert status == 200, data
    assert data["count"] == 8

    status, saved = post_json(workbench.base, "/prompts/save", {})
    assert status == 200
    assert (workbench.project / ".asset-workbench" / "prompts.json").is_file()


def test_the_prompts_export_downloads_the_saved_batch_as_prompts_json(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    with urllib.request.urlopen(workbench.base + "/prompts/export") as response:
        disposition = response.headers["Content-Disposition"]
        body = json.loads(response.read())

    assert disposition == 'attachment; filename="prompts.json"'
    assert body["count"] == len(body["prompts"]) > 0


def test_exporting_with_no_prompts_is_refused(workbench):
    with pytest.raises(urllib.error.HTTPError) as refused:
        open_url(workbench.base + "/prompts/export")

    assert refused.value.code == 400


def test_generating_with_existing_prompts_adds_after_them(workbench):
    existing = [{"label": "Old", "prompt": "an old prompt", "axes": []}]

    status, data = post_json(
        workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8, "existing": existing}
    )

    assert status == 200, data
    assert data["added"] == 8 and data["count"] == 9
    assert data["prompts"][0]["prompt"] == "an old prompt"


def test_the_generate_stage_lists_workflows_and_renders(workbench):
    listed = get_json(workbench.base, "/generate/workflows")
    assert listed["workflows"][0]["name"] == "flux.json"

    # Prompts must exist before rendering.
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, data
    assert data["count"] == 8

    image_id = data["images"][0]["id"]
    body, content_type = get_bytes(workbench.base, f"/generate/thumb/{image_id}")
    assert content_type == "image/jpeg"
    assert body[:2] == b"\xff\xd8"


def test_listed_images_carry_the_parameters_they_were_rendered_with(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    image = get_json(workbench.base, "/generate/images.json")["images"][0]
    assert image["params"]["workflow"] == "flux.json"
    assert image["params"]["steps"] == 20
    assert image["params"]["negative"] == "bad"


def test_a_reopened_project_still_lists_and_serves_its_earlier_renders(workbench):
    from asset_workbench.features.make.generate_stage import GenerateStage

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    listed = get_json(workbench.base, "/generate/images.json")["images"]

    restored = GenerateStage(workbench.project).images

    assert [i["id"] for i in restored] == [i["id"] for i in listed]
    assert all(Path(i["file"]).is_file() for i in restored)


def test_keeping_images_saves_them_to_the_library(workbench):
    images = render(workbench, save=False)
    ids = [image["id"] for image in images[:3]]

    status, summary = post_json(workbench.base, "/assets/state", {"ids": ids, "state": "kept"})
    assert status == 200, summary
    assert sorted(summary["changed"]) == sorted(ids)

    library = get_json(workbench.base, "/library.json")
    assert sorted(e["id"] for e in library["entries"]) == sorted(ids)  # the rows keep their ids
    assert workbench.library.is_dir()  # the library folder was created by the keep


def test_renders_kept_one_by_one_are_in_the_library_after_the_server_starts_again(workbench):
    """The TODO of 2026-10-31: kept one at a time (a tile's keep, `k`), *save kept* found
    nothing once the server had started again. There is no save step now: a keep is saved."""
    from asset_workbench.server import studio_server
    from asset_workbench.studio import Studio

    images = render(workbench, save=False)
    ids = [image["id"] for image in images[:3]]
    for image_id in ids:
        status, body = post_json(
            workbench.base, "/assets/state", {"ids": [image_id], "state": "kept"}
        )
        assert status == 200, body
    post_json(workbench.base, "/assets/state", {"ids": [ids[1]], "state": "to_review"})

    # A restart: a new server over the same folder, built as the app builds one.
    again = studio_server(Studio(workbench.project), port=0)
    thread = threading.Thread(target=again.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{again.server_address[1]}/games/cli"
    try:
        listed = get_json(base, "/generate/images.json")
        assert set(listed["kept"]) == {ids[0], ids[2]}
        kept = get_json(base, "/assets.json?rows=full&q=state%3Akept")["entries"]
        assert {e["id"] for e in kept} == {ids[0], ids[2]}
    finally:
        again.request_stop()
        thread.join(timeout=5)
        again.server_close()


def test_two_servers_share_the_built_routes_and_each_answers_from_its_own_services(
    workbench, tmp_path
):
    """The routes are mounted once a process (web/app.py's mounted_routes); the services they
    reach are each app's own."""
    from asset_workbench.server import studio_server
    from asset_workbench.web.app import mounted_routes

    home = tmp_path / "other-files"
    home.mkdir()
    other = studio_server(
        port=0,
        projects_path=home / "projects.json",
        settings_path=home / "settings.json",
        key_store=InMemoryKeyStore(),
    )
    shared = {id(route) for route in mounted_routes()}
    assert shared <= {id(route) for route in other._uvicorn.config.app.router.routes}
    thread = threading.Thread(target=other.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{other.server_address[1]}"
    try:
        assert post_json(base, "/settings", {"llm_model": "the-other"})[0] == 200
        assert get_json(base, "/settings.json")["llm_model"] == "the-other"
        assert get_json(workbench.base, "/settings.json")["llm_model"] == "stub-model"
    finally:
        other.request_stop()
        thread.join(timeout=5)
        other.server_close()


@pytest.mark.parametrize("folder", [True, False], ids=["library folder", "no library folder"])
def test_keeping_the_same_images_again_adds_nothing(workbench, folder):
    if not folder:
        assert post_json(workbench.base, "/settings", {"library_path": ""})[0] == 200
    images = render(workbench, save=False)
    first = [image["id"] for image in images[:3]]
    post_json(workbench.base, "/assets/state", {"ids": first, "state": "kept"})

    _, summary = post_json(
        workbench.base, "/assets/state", {"ids": [i["id"] for i in images[:4]], "state": "kept"}
    )

    assert summary["changed"] == [images[3]["id"]]
    entries = get_json(workbench.base, "/library.json")["entries"]
    assert len(entries) == len({entry["file"] for entry in entries}) == 4


def test_a_watched_keep_counts_each_image(workbench, monkeypatch):
    from asset_workbench.services.progress import Job

    images = render(workbench, save=False)
    seen = []
    counts = Job.counts
    monkeypatch.setattr(
        Job,
        "counts",
        lambda job, done, total=None: (seen.append((done, total)), counts(job, done, total)),
    )

    status, _ = post_json(
        workbench.base,
        "/assets/state",
        {"ids": [image["id"] for image in images[:3]], "state": "kept"},
        headers={"X-Progress-Id": "keep-1"},
    )

    assert status == 200
    assert seen == [(0, 3), (1, 3), (2, 3), (3, 3)]


def test_keeping_the_same_prompt_from_two_runs_saves_both_to_the_library(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    ids = []
    for _ in range(2):  # each run reuses file names like prompt-000_0.png
        _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
        ids.append(rendered["run_image_ids"][0])

    _, summary = post_json(workbench.base, "/assets/state", {"ids": ids, "state": "kept"})

    assert sorted(summary["changed"]) == sorted(ids), summary
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2


def test_the_params_endpoint_describes_the_loaded_workflow(workbench):
    data = get_json(workbench.base, "/generate/params?workflow=flux.json")

    assert data["live"] is True  # the fake ComfyUI answered /object_info
    by_widget = {f["widget"]: f for f in data["fields"]}
    assert "seed" not in by_widget  # the seed strategy drives it, not this panel
    assert by_widget["steps"]["value"] == 20 and by_widget["steps"]["kind"] == "int"
    assert by_widget["sampler_name"]["kind"] == "enum"
    assert by_widget["sampler_name"]["options"] == ["euler", "dpmpp_2m"]
    # the negative prompt is offered as free text, from node 7
    negative = data["fields"][-1]
    assert negative["label"] == "negative" and negative["value"] == "bad"


def test_rendering_applies_overrides_and_reports_the_ones_it_cannot(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})

    # steps exists on the KSampler; guidance does not.
    body = {"workflow": "flux.json", "overrides": {"3": {"steps": 40, "guidance": 3.5}}}
    status, data = post_json(workbench.base, "/generate/queue", body)

    assert status == 200, data
    assert data["count"] == 8
    assert data["skipped"] == ["3.guidance"]


def test_rendering_without_prompts_is_a_clear_error(workbench):
    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 400
    assert "no prompts" in data["message"]


def test_an_unknown_route_answers_with_an_error_shape(workbench):
    status, data = post_json(workbench.base, "/nope", {})
    assert status == 404
    assert {"code", "message", "params", "errors"} <= set(data)


def test_a_corrupt_render_is_refused_by_the_thumbnail_route_not_a_server_error(workbench):
    images = render(workbench, save=False)
    image = images[0]
    Path(image["file"]).write_bytes(b"not an image")

    with pytest.raises(urllib.error.HTTPError) as caught:
        open_url(workbench.base + f"/generate/thumb/{image['id']}")

    assert caught.value.code == 400
    assert "not a readable image" in json.loads(caught.value.read())["message"]


@pytest.mark.parametrize("name", ["../flux.json", "..%2fflux.json", "sub/../../flux.json"])
def test_a_workflow_name_that_climbs_out_of_the_folder_is_refused(workbench, name):
    with pytest.raises(urllib.error.HTTPError) as caught:
        open_url(workbench.base + f"/generate/params?workflow={name}")
    assert caught.value.code == 400
    assert "no such workflow" in json.loads(caught.value.read())["message"]


@pytest.mark.parametrize(
    "path", ["/../../pyproject.toml", "/%2e%2e/%2e%2e/pyproject.toml", "/ui/../../cli.py"]
)
def test_the_static_route_cannot_be_walked_out_of(workbench, path):
    assert raw_status(workbench.base, path) == 404


def test_the_thumbnail_width_is_clamped_rather_than_trusted(workbench):
    images = render(workbench, save=False)
    image_id = images[0]["id"]

    for width in (1, 999999, -5):
        body, content_type = get_bytes(workbench.base, f"/generate/thumb/{image_id}?w={width}")
        assert content_type == "image/jpeg"
        assert body[:2] == b"\xff\xd8"


def test_a_thumbnail_the_browser_holds_is_answered_without_a_body(workbench):
    image_id = render(workbench, save=False)[0]["id"]
    url = workbench.base + f"/generate/thumb/{image_id}?w=200"

    with open_url(url) as first:
        etag, cache = first.headers["ETag"], first.headers["Cache-Control"]
        assert first.read()[:2] == b"\xff\xd8"
    with pytest.raises(urllib.error.HTTPError) as caught:
        open_url(urllib.request.Request(url, headers={"If-None-Match": etag}))

    assert cache == "no-cache" and etag
    assert caught.value.code == 304
    assert caught.value.read() == b""
    with open_url(urllib.request.Request(url, headers={"If-None-Match": '"other"'})) as again:
        assert again.status == 200


@pytest.mark.page
def test_every_module_the_page_imports_is_served(workbench):
    import posixpath
    import re

    static = SRC / "ui" / "static"
    pending, seen = ["app.js"], set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        body, _ = get_bytes(workbench.base, "/" + name)  # a missing module would 404
        here = posixpath.dirname(name)
        for target in re.findall(r'from "(\.\.?/[^"]+\.js)"', body.decode("utf-8")):
            pending.append(posixpath.normpath(posixpath.join(here, target)))
    assert {"panels/settings/settings.js", "lib/api.js", "stages/open.js"} <= seen
    # A .tsx module is served compiled, at the .js path its importers name.
    assert all(module_source(static, name) for name in seen)


def test_the_pages_scripts_are_answered_before_any_route_and_hide_none():
    """static.scripts is mounted ahead of the other routers, so a route of theirs ending in .js
    would never be asked."""
    from asset_workbench.features.core.routes import guide, static
    from asset_workbench.web.app import ROUTERS
    from sprite_workbench import STAGE_ROUTERS

    assert ROUTERS[:2] == (guide.router, static.scripts)
    others = [r for r in (*ROUTERS[2:], *STAGE_ROUTERS) if r is not static.router]
    paths = [route.path for router in others for route in router.routes]
    assert [path for path in paths if path.endswith((".js", ".js.map"))] == []


@pytest.mark.page
@pytest.mark.parametrize("path", ["/nope.js", "/lib/nope.js.map", "/nope.css"])
def test_a_page_file_that_is_not_there_is_no_route(workbench, path):
    with pytest.raises(urllib.error.HTTPError) as caught:
        open_url(workbench.root + path)
    assert caught.value.code == 404
    answer = json.loads(caught.value.read())
    assert answer["code"] == "no_route" and answer["params"] == {"path": path}


def test_marking_renders_stars_and_tags_them_and_the_marks_reach_the_library(workbench):
    held = render(workbench, 3)
    first, second = held[0]["id"], held[1]["id"]

    status, marked = post_json(
        workbench.base,
        "/generate/mark",
        {"ids": [first, second], "starred": True, "add_tags": ["Frost"]},
    )
    assert status == 200
    assert [i["tags"] for i in marked["items"]] == [["frost"], ["frost"]]
    listed = get_json(workbench.base, "/generate/images.json")["images"]
    assert listed[0]["starred"] is True

    post_json(workbench.base, "/assets/state", {"ids": [first], "state": "kept"})
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    assert entry["starred"] is True and entry["tags"] == ["frost"]

    status, marked = post_json(
        workbench.base, "/library/mark", {"ids": [entry["id"]], "remove_tags": ["frost"]}
    )
    assert status == 200 and marked["items"][0]["tags"] == []


def test_marking_an_unknown_image_is_404_and_a_bad_tag_is_400(workbench):
    images = render(workbench, 3)

    status, _ = post_json(workbench.base, "/generate/mark", {"ids": ["nope"], "starred": True})
    assert status == 404
    status, body = post_json(
        workbench.base, "/generate/mark", {"ids": [images[0]["id"]], "add_tags": ["x" * 40]}
    )
    assert status == 400 and "at most" in body["message"]


def test_deleting_renders_drops_them_from_the_renders_and_the_disk(workbench):
    held = render(workbench, 3)
    gone, stays = held[0], held[1]
    post_json(workbench.base, "/assets/state", {"ids": [gone["id"], stays["id"]], "state": "kept"})

    status, body = post_json(workbench.base, "/generate/delete", {"ids": [gone["id"]]})

    assert status == 200
    assert body == {"deleted": 1, "left": [], "in_library": 0}
    listed = {i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert gone["id"] not in listed and stays["id"] in listed
    assert not Path(gone["file"]).exists()


def test_deleting_a_render_leaves_its_file_when_a_library_entry_is_that_file(workbench):
    held = render(workbench, 2)
    saved, plain = held[0], held[1]
    # With no library folder the entry points at the render's own file.
    assert post_json(workbench.base, "/settings", {"library_path": ""})[0] == 200
    keep = {"ids": [saved["id"]], "state": "kept"}
    assert post_json(workbench.base, "/assets/state", keep)[0] == 200

    status, body = post_json(
        workbench.base, "/generate/delete", {"ids": [saved["id"], plain["id"]]}
    )

    assert status == 200 and body["deleted"] == 2 and body["in_library"] == 1
    listed = {i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]}
    assert saved["id"] not in listed
    assert Path(saved["file"]).exists()
    assert not Path(plain["file"]).exists()
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    assert entry["exists"] is True


def test_deleting_an_unknown_render_is_404_and_deletes_nothing(workbench):
    held = render(workbench, 3)

    status, _ = post_json(workbench.base, "/generate/delete", {"ids": [held[0]["id"], "nope"]})

    assert status == 404
    assert len(get_json(workbench.base, "/generate/images.json")["images"]) == len(held)


def test_the_chosen_pipeline_is_saved_with_the_project(workbench):
    assert get_json(workbench.base, "/generate/pipeline") == {"pipeline": None}

    status, data = put_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"})
    assert status == 200, data
    assert get_json(workbench.base, "/generate/pipeline") == {"pipeline": "global:flux.json"}
    assert (workbench.project / ".asset-workbench" / "pipeline.json").is_file()

    status, data = put_json(workbench.base, "/generate/pipeline", {"pipeline": "global:nope.json"})
    assert status == 400 and "no such workflow" in data["message"]


def test_removing_the_chosen_preset_clears_the_projects_choice_but_removing_another_keeps_it(
    workbench, tmp_path
):
    flux = next(
        Path(w["path"])
        for w in get_json(workbench.base, "/generate/workflows")["workflows"]
        if w["name"] == "flux.json"
    )
    for name in ("chosen.json", "other.json"):
        # Two different graphs: the same one twice would be refused (`pipeline.exists`).
        graph = json.loads(flux.read_text(encoding="utf-8"))
        graph["7"]["inputs"]["text"] = name
        (tmp_path / name).write_text(json.dumps(graph), encoding="utf-8")
        post_json(
            workbench.base, "/generate/import", {"path": str(tmp_path / name), "scope": "project"}
        )
    put_json(workbench.base, "/generate/pipeline", {"pipeline": "project:chosen.json"})

    status, data = post_json(
        workbench.base, "/generate/workflows?ref=project:other.json", {}, method="DELETE"
    )
    assert status == 200 and data["pipeline"] == "project:chosen.json"

    status, data = post_json(
        workbench.base, "/generate/workflows?ref=project:chosen.json", {}, method="DELETE"
    )
    assert status == 200 and data["pipeline"] is None
    assert get_json(workbench.base, "/generate/pipeline") == {"pipeline": None}


def test_a_preset_can_be_imported_into_the_project_and_removed(workbench, tmp_path):
    src = tmp_path / "mine.json"
    src.write_text(
        next(
            iter(
                Path(w["path"])
                for w in get_json(workbench.base, "/generate/workflows")["workflows"]
                if w["name"] == "flux.json"
            )
        ).read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(src), "scope": "project"}
    )
    assert status == 200, data
    assert data["imported"]["ref"] == "project:mine.json"
    assert (workbench.project / "pipelines" / "mine.json").is_file()

    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(src), "scope": "nowhere"}
    )
    assert status == 400


def test_an_import_of_a_graph_the_scope_holds_already_is_refused_with_its_name(workbench, tmp_path):
    flux = tmp_path / "workflows" / "flux.json"
    graph = json.loads(flux.read_text(encoding="utf-8"))
    # The same graph under another name, its nodes written in another order.
    twin = tmp_path / "twin.json"
    twin.write_text(json.dumps(dict(reversed(list(graph.items())))), encoding="utf-8")

    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(twin), "scope": "global"}
    )
    assert status == 409, data
    assert (data["code"], data["params"]) == ("pipeline.exists", {"name": "flux.json"})
    assert not (tmp_path / "workflows" / "twin.json").exists()

    # The other scope does not hold it, so it can be copied there.
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(flux), "scope": "project"}
    )
    assert status == 200, data
    assert data["imported"]["ref"] == "project:flux.json"

    # A graph that differs in one value is another pipeline.
    graph["7"]["inputs"]["text"] = "something else"
    twin.write_text(json.dumps(graph), encoding="utf-8")
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(twin), "scope": "global"}
    )
    assert status == 200, data
    assert data["imported"]["ref"] == "global:twin.json"


def test_an_empty_canvas_is_refused_with_its_code(workbench, tmp_path):
    ui = tmp_path / "ui.json"
    ui.write_text(json.dumps({"nodes": [], "links": []}), encoding="utf-8")

    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(ui), "scope": "project"}
    )

    assert status == 400, data
    assert data["code"] == "pipeline.not_api_format"
    assert "Save (API Format)" in data["message"]


@pytest.mark.page
def test_the_logo_is_served_as_an_svg_and_the_page_uses_it_as_its_icon_and_title_mark(workbench):
    body, kind = get_bytes(workbench.base, "/logo.svg")
    assert kind == "image/svg+xml" and body.startswith(b"<svg")

    page, _ = get_bytes(workbench.base, "/")
    assert b'rel="icon" type="image/svg+xml" href="/logo.svg"' in page
    # The title bar is app/title_bar.tsx, served compiled: the mark is an attribute pair there.
    bar, _ = get_bytes(workbench.base, "/app/title_bar.js")
    assert b'class: "app-mark", src: "/logo.svg"' in bar


def _post_for_zip(base, path, payload):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request) as response:
        return response.read(), response.headers


def test_exporting_chosen_renders_downloads_a_zip_with_a_manifest(workbench):
    import io
    import zipfile

    images = render(workbench, 3)
    ids = [images[0]["id"], images[1]["id"]]
    post_json(
        workbench.base, "/generate/mark", {"ids": ids[:1], "starred": True, "add_tags": ["frost"]}
    )

    body, headers = _post_for_zip(workbench.base, "/generate/export", {"ids": ids})

    assert headers["Content-Type"] == "application/zip"
    assert 'filename="renders.zip"' in headers["Content-Disposition"]
    archive = zipfile.ZipFile(io.BytesIO(body))
    manifest = json.loads(archive.read("manifest.json"))
    assert manifest["count"] == 2
    assert manifest["images"][0]["starred"] is True and manifest["images"][0]["tags"] == ["frost"]
    assert all(name in archive.namelist() for name in (i["file"] for i in manifest["images"]))


def test_exporting_an_unknown_render_is_404(workbench):
    status, _ = post_json(workbench.base, "/generate/export", {"ids": ["nope"]})

    assert status == 404


def test_exporting_library_entries_downloads_a_zip(workbench):
    import io
    import zipfile

    images = render(workbench, 3)
    post_json(workbench.base, "/assets/state", {"ids": [images[0]["id"]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    body, headers = _post_for_zip(workbench.base, "/library/export", {"ids": [entry["id"]]})

    assert 'filename="library.zip"' in headers["Content-Disposition"]
    manifest = json.loads(zipfile.ZipFile(io.BytesIO(body)).read("manifest.json"))
    assert manifest["source"] == "library" and manifest["images"][0]["project"]


def test_prompts_saved_to_the_library_can_be_listed_and_removed(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    batch = get_json(workbench.base, "/prompts.json")["prompts"]

    status, saved = post_json(workbench.base, "/prompt-library/add", {"prompts": batch[:2]})
    assert status == 200 and len(saved["added"]) == 2 and saved["already"] == 0

    again = post_json(workbench.base, "/prompt-library/add", {"prompts": batch[:3]})[1]
    assert len(again["added"]) == 1 and again["already"] == 2

    entries = get_json(workbench.base, "/prompt-library.json")["entries"]
    assert len(entries) == 3 and entries[0]["project"]

    status, _ = post_json(workbench.base, "/prompt-library/remove", {"id": entries[0]["id"]})
    assert status == 200
    assert len(get_json(workbench.base, "/prompt-library.json")["entries"]) == 2


def test_exporting_renders_to_a_folder_writes_them_there(workbench, tmp_path):
    images = render(workbench, 3)
    ids = [images[0]["id"], images[1]["id"]]
    target = tmp_path / "exported"

    status, result = post_json(
        workbench.base, "/generate/export-folder", {"ids": ids, "folder": str(target)}
    )

    assert status == 200 and result["written"] == 2
    assert (target / "manifest.json").is_file()
    status, error = post_json(workbench.base, "/generate/export-folder", {"ids": ids, "folder": ""})
    assert status == 400 and "choose a folder" in error["message"]
    assert (
        post_json(
            workbench.base, "/generate/export-folder", {"ids": ["nope"], "folder": str(target)}
        )[0]
        == 404
    )


def test_exporting_library_entries_to_a_folder_writes_them_there(workbench, tmp_path):
    images = render(workbench, 3)
    post_json(workbench.base, "/assets/state", {"ids": [images[0]["id"]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    status, result = post_json(
        workbench.base,
        "/library/export-folder",
        {"ids": [entry["id"]], "folder": str(tmp_path / "lib-out")},
    )

    assert status == 200 and result["written"] == 1


def test_a_saved_prompts_tags_can_be_added_and_removed_over_http(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    batch = get_json(workbench.base, "/prompts.json")["prompts"]
    post_json(workbench.base, "/prompt-library/add", {"prompts": [{**batch[0], "tags": ["Enemy"]}]})
    entry = get_json(workbench.base, "/prompt-library.json")["entries"][0]
    assert entry["tags"] == ["enemy"]

    status, tagged = post_json(
        workbench.base,
        "/prompt-library/tag",
        {"id": entry["id"], "add_tags": ["prop"], "remove_tags": ["enemy"]},
    )
    assert status == 200 and tagged["tags"] == ["prop"]
    assert (
        post_json(workbench.base, "/prompt-library/tag", {"id": "nope", "add_tags": ["x"]})[0]
        == 404
    )
    assert (
        post_json(
            workbench.base, "/prompt-library/tag", {"id": entry["id"], "add_tags": ["x" * 40]}
        )[0]
        == 400
    )


def test_styles_are_saved_listed_replaced_and_removed_over_http(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    status, saved = post_json(
        workbench.base, "/prompt-styles/save", {"name": "Pixel", "line": "pixel art"}
    )
    assert status == 200 and saved["replaced"] is False
    again = post_json(
        workbench.base, "/prompt-styles/save", {"name": "pixel", "line": "pixel art, front"}
    )[1]
    assert again["replaced"] is True

    listed = get_json(workbench.base, "/prompt-styles.json")["styles"]
    assert [s["line"] for s in listed] == ["pixel art, front"]
    assert post_json(workbench.base, "/prompt-styles/save", {"name": "", "line": "x"})[0] == 400

    assert post_json(workbench.base, "/prompt-styles/remove", {"id": listed[0]["id"]})[0] == 200
    assert get_json(workbench.base, "/prompt-styles.json")["styles"] == []


def test_the_library_is_searched_paged_and_summed_up_over_http(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    batch = get_json(workbench.base, "/prompts.json")["prompts"]
    post_json(
        workbench.base,
        "/prompt-library/add",
        {
            "prompts": [
                {**batch[0], "tags": ["Enemy"]},
                {**batch[1], "tags": ["prop"]},
                {**batch[2]},
            ]
        },
    )

    found = get_json(workbench.base, "/prompt-library.json?q=tag%3Aenemy")
    assert found["total"] == 1 and found["entries"][0]["tags"] == ["enemy"]
    page = get_json(workbench.base, "/prompt-library.json?limit=2")
    assert page["total"] == 3 and len(page["entries"]) == 2
    assert get_json(workbench.base, "/prompt-library.json?q=zzzzzz") == {"entries": [], "total": 0}
    facets = get_json(workbench.base, "/prompt-library/facets")
    assert (
        sorted(t for t, _ in facets["tags"]) == ["enemy", "prop"] and facets["projects"][0][1] == 3
    )


def test_searches_are_saved_listed_replaced_and_removed_over_http(workbench):
    status, saved = post_json(
        workbench.base, "/prompt-searches/save", {"name": "Idle", "query": "tag:idle"}
    )
    assert status == 200 and saved["replaced"] is False
    again = post_json(
        workbench.base, "/prompt-searches/save", {"name": "idle", "query": "tag:idle fox"}
    )[1]
    assert again["replaced"] is True

    listed = get_json(workbench.base, "/prompt-searches.json")["searches"]
    assert [s["query"] for s in listed] == ["tag:idle fox"]
    assert post_json(workbench.base, "/prompt-searches/save", {"name": "", "query": "x"})[0] == 400
    assert post_json(workbench.base, "/prompt-searches/save", {"name": "x", "query": " "})[0] == 400

    assert post_json(workbench.base, "/prompt-searches/remove", {"id": listed[0]["id"]})[0] == 200
    assert get_json(workbench.base, "/prompt-searches.json")["searches"] == []


def test_library_collections_are_saved_listed_replaced_and_removed_over_http(workbench):
    status, saved = post_json(
        workbench.base, "/library-collections/save", {"name": "Foxes", "query": "tag:fox"}
    )
    assert status == 200 and saved["replaced"] is False
    again = post_json(
        workbench.base,
        "/library-collections/save",
        {"name": "foxes", "query": "tag:fox starred:yes"},
    )[1]
    assert again["replaced"] is True

    listed = get_json(workbench.base, "/library-collections.json")["collections"]
    assert [c["query"] for c in listed] == ["tag:fox starred:yes"]
    # a collection is not a prompt search: each list keeps to its own
    assert get_json(workbench.base, "/prompt-searches.json")["searches"] == []
    assert (
        post_json(workbench.base, "/library-collections/save", {"name": "", "query": "x"})[0] == 400
    )
    assert (
        post_json(workbench.base, "/library-collections/save", {"name": "x", "query": " "})[0]
        == 400
    )

    assert (
        post_json(workbench.base, "/library-collections/remove", {"id": listed[0]["id"]})[0] == 200
    )
    assert get_json(workbench.base, "/library-collections.json")["collections"] == []


def test_variations_are_filed_under_their_parent_and_moved_over_http(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    batch = get_json(workbench.base, "/prompts.json")["prompts"]
    root = post_json(workbench.base, "/prompt-library/add", {"prompts": [batch[0]]})[1]["added"][0]

    status, saved = post_json(
        workbench.base,
        "/prompt-library/add",
        {
            "prompts": [
                {**batch[1], "parent_id": root["id"]},
                {**batch[2], "parent_id": root["id"]},
            ]
        },
    )
    assert status == 200 and len(saved["ids"]) == 2 and saved["added"][0]["parent_id"] == root["id"]

    roots = get_json(workbench.base, "/prompt-library.json?roots=true")
    assert roots["total"] == 1 and roots["entries"][0]["variations"] == 2
    kids = get_json(workbench.base, f"/prompt-library.json?parent={root['id']}")
    assert kids["total"] == 2
    assert get_json(workbench.base, "/prompt-library.json?q=has%3Avariations")["total"] == 1

    child = kids["entries"][0]["id"]
    status, moved = post_json(
        workbench.base, "/prompt-library/parent", {"id": child, "parent_id": None}
    )
    assert status == 200 and moved["parent_id"] is None
    assert (
        post_json(
            workbench.base, "/prompt-library/parent", {"id": root["id"], "parent_id": root["id"]}
        )[0]
        == 400
    )
    assert (
        post_json(workbench.base, "/prompt-library/parent", {"id": "nope0000", "parent_id": None})[
            0
        ]
        == 404
    )


def test_a_saved_prompt_is_edited_listed_by_version_and_restored_over_http(workbench):
    saved = post_json(workbench.base, "/prompt-library/add", {"prompts": [{"prompt": "a deer"}]})[
        1
    ]["added"][0]

    status, edited = post_json(
        workbench.base, "/prompt-library/edit", {"id": saved["id"], "prompt": "a stag"}
    )
    assert status == 200 and edited["prompt"] == "a stag" and edited["versions"] == 1

    listed = get_json(workbench.base, f"/prompt-library/versions?id={saved['id']}")["versions"]
    assert [v["prompt"] for v in listed] == ["a stag", "a deer"] and listed[0]["current"]

    status, back = post_json(
        workbench.base,
        "/prompt-library/restore",
        {"id": saved["id"], "version_id": listed[1]["id"]},
    )
    assert status == 200 and back["prompt"] == "a deer" and back["versions"] == 2

    assert (
        post_json(workbench.base, "/prompt-library/edit", {"id": saved["id"], "prompt": " "})[0]
        == 400
    )
    assert (
        post_json(workbench.base, "/prompt-library/edit", {"id": "nope0000", "prompt": "a boar"})[0]
        == 404
    )
    assert (
        post_json(
            workbench.base, "/prompt-library/restore", {"id": saved["id"], "version_id": "nope0000"}
        )[0]
        == 404
    )
    with pytest.raises(urllib.error.HTTPError) as gone:
        get_json(workbench.base, "/prompt-library/versions?id=nope0000")
    assert gone.value.code == 404


def test_what_is_written_from_a_library_prompt_is_marked_a_variation_of_it(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    first = get_json(workbench.base, "/prompts.json")["prompts"]

    post_json(
        workbench.base,
        "/prompts/generate",
        {"anchor": "a deer", "count": 2, "existing": first, "parent": "ab12cd34"},
    )

    rows = get_json(workbench.base, "/prompts.json")["prompts"]
    assert len(rows) > len(first)
    assert [r.get("from_library") for r in rows[: len(first)]] == [None] * len(first)
    assert {r.get("from_library") for r in rows[len(first) :]} == {"ab12cd34"}
