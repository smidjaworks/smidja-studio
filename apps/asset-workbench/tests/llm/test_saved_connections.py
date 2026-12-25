"""Saved ComfyUI hosts and LLM connections, one of each in use (saved_connections.py; the routes
in features/core/routes/saved_connections.py; canvas Fn4GGNfo, H1)."""

import json

import pytest
from conftest import as_model, get_json, post_json, put_json, refused

from asset_workbench import saved_connections as saved
from asset_workbench import settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.llm_service import LlmService
from asset_workbench.services.settings_service import SettingsService

LOCAL = "http://127.0.0.1:1234/v1"


def _written(path, **values):
    """A settings.json as a person's older app wrote it: only the flat values, no lists."""
    path.write_text(json.dumps(values), encoding="utf-8")
    return settings.load(path)


# -- seeded from an older file


def test_an_older_file_seeds_one_host_from_its_comfy_host(tmp_path):
    loaded = _written(tmp_path / "settings.json", comfy_host="http://192.168.1.20:8188")

    assert loaded["comfy_hosts"] == [
        {"id": saved.FIRST_HOST, "name": "192.168.1.20:8188", "url": "http://192.168.1.20:8188"}
    ]
    assert loaded["comfy_host_id"] == saved.FIRST_HOST
    assert loaded["comfy_host"] == "http://192.168.1.20:8188"


def test_a_host_on_this_pc_is_named_so():
    assert saved.host_name("http://127.0.0.1:8188") == "this PC"
    assert saved.host_name("https://cloud.comfy.org") == "Comfy Cloud"


def test_an_older_file_seeds_the_connection_in_use_and_each_provider_it_tested(tmp_path):
    loaded = _written(
        tmp_path / "settings.json",
        llm_provider="local",
        llm_base_url=LOCAL,
        llm_model="qwen3",
        llm_tested={
            "local": {
                "ok": True,
                "at": "2026-11-01T08:00:00+00:00",
                "model": "qwen3",
                "base_url": LOCAL,
            },
            "deepseek": {
                "ok": True,
                "at": "2026-11-02T08:00:00+00:00",
                "model": "deepseek-chat",
                "base_url": "https://api.deepseek.com/v1",
            },
            "skynet": {"ok": True},  # no such provider: not seeded
        },
    )

    by_id = {c["id"]: c for c in loaded["llm_connections"]}
    assert set(by_id) == {"local", "deepseek"}
    local = by_id["local"]
    assert (local["provider"], local["base_url"], local["model"]) == ("local", LOCAL, "qwen3")
    assert by_id["deepseek"]["model"] == "deepseek-chat"
    assert by_id["deepseek"]["base_url"] == "https://api.deepseek.com/v1"
    assert loaded["llm_connection_id"] == "local"
    # The old records are keyed by provider, which is the seeded connection's id.
    assert saved.tested_key(loaded, "deepseek") == "deepseek"


def test_the_defaults_hold_one_host_and_one_connection_in_use():
    assert len(settings.DEFAULTS["comfy_hosts"]) == 1
    assert settings.DEFAULTS["comfy_host_id"] == saved.FIRST_HOST
    assert [c["provider"] for c in settings.DEFAULTS["llm_connections"]] == [
        settings.DEFAULTS["llm_provider"]
    ]


def test_hand_edited_entries_that_are_not_whole_are_dropped(tmp_path):
    loaded = _written(
        tmp_path / "settings.json",
        comfy_host="http://a:8188",
        comfy_hosts=[
            {"id": "a", "name": "A", "url": "http://a:8188"},
            {"id": "b", "name": "B"},  # no url
            {"id": "a", "name": "again", "url": "http://c:8188"},  # the same id twice
            "nonsense",
        ],
        comfy_host_id="gone",
    )

    assert [h["id"] for h in loaded["comfy_hosts"]] == ["a"]
    assert loaded["comfy_host_id"] == "a"  # an in-use id not saved falls to the first


# -- the flat settings stay what everything reads


def _two_hosts(path):
    service = SettingsService(path, InMemoryKeyStore())
    service.rewrite(lambda s: saved.add_host(s, "the 4090 box", "http://box:8188"))
    return service


def test_using_a_host_writes_comfy_host(tmp_path):
    service = _two_hosts(tmp_path / "settings.json")
    box = next(h for h in service.get()["comfy_hosts"] if h["url"] == "http://box:8188")

    after = service.rewrite(lambda s: saved.use_host(s, box["id"]))

    assert after["comfy_host"] == "http://box:8188"
    assert after["comfy_host_id"] == box["id"]
    assert settings.load(service.path)["comfy_host"] == "http://box:8188"


def test_a_comfy_host_posted_flat_moves_the_one_in_use_to_its_saved_host(tmp_path):
    service = _two_hosts(tmp_path / "settings.json")
    box = next(h for h in service.get()["comfy_hosts"] if h["url"] == "http://box:8188")

    after = service.update({"comfy_host": "http://box:8188"})

    assert after["comfy_host_id"] == box["id"]
    assert len(after["comfy_hosts"]) == 2


def test_a_comfy_host_posted_flat_at_a_new_address_moves_the_host_in_use(tmp_path):
    service = _two_hosts(tmp_path / "settings.json")
    in_use = service.get()["comfy_host_id"]

    after = service.update({"comfy_host": "http://elsewhere:8188"})

    assert after["comfy_host_id"] == in_use
    assert saved.host(after, in_use)["url"] == "http://elsewhere:8188"


def test_using_a_connection_writes_the_flat_llm_settings(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    added = {}
    service.rewrite(
        lambda s: added.update(
            saved.add_connection(
                s, "DeepSeek", "deepseek", "https://api.deepseek.com/v1", "deepseek-chat"
            )
        )
    )

    after = service.rewrite(lambda s: saved.use_connection(s, added["id"]))

    assert (after["llm_provider"], after["llm_base_url"], after["llm_model"]) == (
        "deepseek",
        "https://api.deepseek.com/v1",
        "deepseek-chat",
    )
    assert after["llm_connection_id"] == added["id"]


def test_editing_the_connection_in_use_writes_the_flat_llm_settings(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    in_use = service.get()["llm_connection_id"]

    after = service.rewrite(lambda s: saved.edit_connection(s, in_use, {"model": "qwen3-32b"}))

    assert after["llm_model"] == "qwen3-32b"
    assert saved.connection(after, in_use)["model"] == "qwen3-32b"


def test_a_provider_posted_flat_moves_the_connection_in_use_and_its_providers_name(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    in_use = service.get()["llm_connection_id"]

    after = service.update(
        {"llm_provider": "openai", "llm_base_url": "https://api.openai.com/v1", "llm_model": "gpt"}
    )

    moved = saved.connection(after, in_use)
    assert (moved["provider"], moved["name"]) == ("openai", "OpenAI")
    assert len(after["llm_connections"]) == 1


# -- refusals


def test_the_host_in_use_cannot_be_removed(tmp_path):
    current = SettingsService(tmp_path / "settings.json", InMemoryKeyStore()).get()

    said = refused("settings.host_in_use", saved.remove_host, current, current["comfy_host_id"])

    assert said.params == {"name": "this PC"}


def test_the_connection_in_use_cannot_be_removed(tmp_path):
    current = SettingsService(tmp_path / "settings.json", InMemoryKeyStore()).get()

    refused(
        "settings.connection_in_use", saved.remove_connection, current, current["llm_connection_id"]
    )


def test_a_host_saved_twice_an_unknown_one_and_a_blank_name_are_refused(tmp_path):
    current = SettingsService(tmp_path / "settings.json", InMemoryKeyStore()).get()

    refused("settings.host_exists", saved.add_host, current, "again", current["comfy_host"])
    refused("settings.host_unknown", saved.use_host, current, "nope")
    refused("settings.connection_unknown", saved.use_connection, current, "nope")
    refused("settings.name_empty", saved.checked_name, "   ")


# -- a connection's test is its own


class _OkCompleter:
    def __init__(self, settings):
        self.settings = settings

    def complete(self, messages):
        return "pong"


def test_a_saved_connection_is_tested_at_its_own_address_and_kept_under_its_id(tmp_path):
    path = tmp_path / "settings.json"
    service = SettingsService(path, InMemoryKeyStore())
    added = {}
    service.rewrite(
        lambda s: added.update(
            saved.add_connection(s, "the other box", "custom", "http://box:1234/v1", "m")
        )
    )
    seen = {}
    llm = LlmService(service, builder=lambda s: seen.update(s) or as_model(_OkCompleter(s)))

    result = llm.test({"llm_connection": added["id"]})

    assert result["ok"] is True
    assert seen["llm_base_url"] == "http://box:1234/v1"
    assert service.get()["llm_tested"][added["id"]]["ok"] is True
    assert service.get()["llm_provider"] == "local"  # testing one does not put it in use


# -- the routes


def _host_named(answer, name):
    return next(h for h in answer["comfy_hosts"] if h["name"] == name)


def test_a_second_host_added_and_used_is_where_comfyui_is_asked(workbench):
    status, added = post_json(
        workbench.base, "/settings/comfy-hosts", {"name": "box", "url": "http://box:8188"}
    )
    assert status == 200, added
    box = _host_named(added, "box")

    status, used = post_json(workbench.base, f"/settings/comfy-hosts/{box['id']}/use", {})

    assert status == 200, used
    assert used["comfy_host"] == "http://box:8188"
    assert used["comfy_host_id"] == box["id"]
    assert get_json(workbench.base, "/comfy/health")["host"] == "http://box:8188"


def test_a_host_is_edited_and_removed_with_its_key(workbench):
    _, added = post_json(
        workbench.base,
        "/settings/comfy-hosts",
        {"name": "cloud", "url": "https://cloud.comfy.org", "key": "sk-1"},
    )
    cloud = _host_named(added, "cloud")
    assert workbench.key_store.get("comfy:https://cloud.comfy.org") == "sk-1"

    status, edited = put_json(
        workbench.base, f"/settings/comfy-hosts/{cloud['id']}", {"name": "Comfy Cloud"}
    )
    assert status == 200, edited
    assert _host_named(edited, "Comfy Cloud")["url"] == "https://cloud.comfy.org"

    status, removed = post_json(
        workbench.base, f"/settings/comfy-hosts/{cloud['id']}", {}, method="DELETE"
    )
    assert status == 200, removed
    assert all(h["id"] != cloud["id"] for h in removed["comfy_hosts"])
    assert workbench.key_store.get("comfy:https://cloud.comfy.org") is None


@pytest.mark.parametrize(
    ("method", "path", "body", "status", "code"),
    [
        (
            "POST",
            "/settings/comfy-hosts",
            {"name": " ", "url": "http://box:8188"},
            400,
            "settings.name_empty",
        ),
        (
            "POST",
            "/settings/comfy-hosts",
            {"name": "again", "url": "http://fake:8188"},
            409,
            "settings.host_exists",
        ),
        (
            "POST",
            "/settings/comfy-hosts",
            {"name": "x", "url": "ftp://box"},
            400,
            "settings.url_scheme",
        ),
        ("POST", "/settings/comfy-hosts/nope/use", {}, 404, "settings.host_unknown"),
        ("DELETE", "/settings/comfy-hosts/comfy-1", {}, 409, "settings.host_in_use"),
        ("DELETE", "/settings/llm-connections/local", {}, 409, "settings.connection_in_use"),
        (
            "PUT",
            "/settings/llm-connections/nope",
            {"name": "x"},
            404,
            "settings.connection_unknown",
        ),
        (
            "POST",
            "/settings/llm-connections",
            {"name": "x", "provider": "skynet", "base_url": LOCAL},
            400,
            "settings.provider_unknown",
        ),
    ],
)
def test_a_saved_entry_sent_wrong_is_refused_by_its_code(
    workbench, method, path, body, status, code
):
    before = get_json(workbench.base, "/settings.json")

    said_status, said = post_json(workbench.base, path, body, method=method)

    assert (said_status, said["code"]) == (status, code), said
    assert get_json(workbench.base, "/settings.json") == before


def test_a_connection_added_and_used_writes_every_prompt(workbench):
    body = {
        "name": "DeepSeek",
        "provider": "deepseek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "key": "sk-d",
    }
    status, added = post_json(workbench.base, "/settings/llm-connections", body)
    assert status == 200, added
    deepseek = next(c for c in added["llm_connections"] if c["name"] == "DeepSeek")
    assert added["keys_set"]["deepseek"] is True

    status, used = post_json(workbench.base, f"/settings/llm-connections/{deepseek['id']}/use", {})

    assert status == 200, used
    assert (used["llm_provider"], used["llm_model"]) == ("deepseek", "deepseek-chat")
    # The one before is not in use now, so it can go; its provider's key is not touched.
    status, removed = post_json(
        workbench.base, "/settings/llm-connections/local", {}, method="DELETE"
    )
    assert status == 200, removed
    assert [c["id"] for c in removed["llm_connections"]] == [deepseek["id"]]
    assert "local" not in removed["llm_tested"]


def _custom(workbench, name, base_url, key=None):
    """A Custom connection added through the route; it, as the settings answer shows it."""
    body = {"name": name, "provider": "custom", "base_url": base_url, "model": "m", "key": key}
    status, added = post_json(workbench.base, "/settings/llm-connections", body)
    assert status == 200, added
    return next(c for c in added["llm_connections"] if c["name"] == name)


def test_a_custom_connections_key_is_its_addresss_alone(workbench):
    one = _custom(workbench, "one", "https://one.example/v1", "sk-one")
    other = _custom(workbench, "other", "https://other.example/v1")

    assert (one["key_set"], other["key_set"]) == (True, False)
    assert workbench.key_store.get("llm:custom@https://one.example/v1") == "sk-one"
    shown = get_json(workbench.base, "/settings.json")
    assert shown["keys_set"]["custom"] is True and "sk-one" not in str(shown)

    # Moved to another address, the key does not follow.
    status, moved = put_json(
        workbench.base,
        f"/settings/llm-connections/{one['id']}",
        {"base_url": "https://elsewhere.example/v1"},
    )
    assert status == 200, moved
    assert not any(c["key_set"] for c in moved["llm_connections"])


def test_a_custom_key_goes_only_to_the_address_it_was_given_for(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    service.update(
        {
            "llm_provider": "custom",
            "llm_base_url": "https://one.example/v1",
            "llm_model": "m",
            "llm_api_key": "sk-one",
        }
    )
    seen = {}
    llm = LlmService(service, builder=lambda s: seen.update(s) or as_model(_OkCompleter(s)))

    assert llm.test()["ok"] is True
    assert seen["llm_api_key"] == "sk-one"
    llm.test({"llm_base_url": "https://other.example/v1"})
    assert seen["llm_base_url"] == "https://other.example/v1" and seen["llm_api_key"] == ""


def test_a_custom_key_is_cleared_for_its_address_and_goes_with_its_last_connection(workbench):
    first = "https://one.example/v1"
    one = _custom(workbench, "one", first, "sk-one")
    twin = _custom(workbench, "twin", first)
    _custom(workbench, "other", "https://other.example/v1", "sk-other")

    post_json(workbench.base, f"/settings/llm-connections/{one['id']}", {}, method="DELETE")
    assert workbench.key_store.get(f"llm:custom@{first}") == "sk-one"  # its twin still uses it
    post_json(workbench.base, f"/settings/llm-connections/{twin['id']}", {}, method="DELETE")
    assert not workbench.key_store.get(f"llm:custom@{first}")

    status, cleared = post_json(
        workbench.base,
        "/settings/clear-key",
        {"provider": "custom", "base_url": "https://other.example/v1"},
    )
    assert status == 200, cleared
    assert cleared["keys_set"]["custom"] is False
