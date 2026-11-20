"""A hosted ComfyUI (Comfy Cloud) asks for a key: it is kept in the keyring, handed to every
client, and never answered, logged or written to the trail. A host that will not take it is
said as that, by code, not as ComfyUI being offline. The stand-in here is on this machine;
nothing asks the real cloud.

Comfy Cloud is experimental and off until turned on (``comfy-cloud``, settings › features): the
tests of the key turn it on first; those at the end hold that, off, no key goes out and nothing
is said of one."""

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from conftest import FakeComfyClient, features_on, get_json, post_json
from core.test_audit import trail_until

from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services import comfy_service
from asset_workbench.services.comfy_service import ComfyService, comfy_failure
from asset_workbench.services.feature_service import FeatureService
from asset_workbench.services.settings_service import SettingsService
from comfy_batch import ComfyClient, Refused

KEY = "the-stand-in-s-key"
CLOUD = "comfy-cloud"


class Keyed(BaseHTTPRequestHandler):
    """A ComfyUI behind a key: 401 to a request without the right ``X-API-Key``."""

    asked: list[dict] = []

    def do_GET(self):
        Keyed.asked.append({"path": self.path, "key": self.headers.get("X-API-Key")})
        ok = self.headers.get("X-API-Key") == KEY
        body = {"system": {"comfyui_version": "0.9.1"}, "devices": []} if ok else {"code": "no"}
        data = json.dumps(body).encode()
        self.send_response(200 if ok else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def cloud_on(workbench):
    """The workbench with Comfy Cloud turned on, as a person would in settings › features."""
    features_on(workbench.base, CLOUD)
    return workbench


@pytest.fixture
def keyed_host():
    Keyed.asked = []
    server = HTTPServer(("127.0.0.1", 0), Keyed)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def _service(
    tmp_path, host: str, key: str | None = None, factory=None, *, cloud: bool = True
) -> ComfyService:
    settings = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    settings.update({"comfy_host": host, **({"comfy_api_key": key} if key else {})})
    if cloud:
        FeatureService(settings).change({CLOUD: True})
    return ComfyService(settings, factory)


class RefusedKey(FakeComfyClient):
    """A host that would not take the key it was sent."""

    def system_stats(self, timeout=None):
        raise Refused("Comfy Cloud refused the API key", keyed=True)


def test_the_key_goes_to_the_keyring_and_is_never_answered(workbench, cloud_on):
    status, saved = post_json(workbench.base, "/settings", {"comfy_api_key": KEY})

    assert status == 200, saved
    assert saved["comfy_key_set"] is True
    assert workbench.key_store.get(f"comfy:{saved['comfy_host']}") == KEY
    assert KEY not in json.dumps(saved)
    assert KEY not in json.dumps(get_json(workbench.base, "/settings.json"))
    assert KEY not in (workbench.home / "settings.json").read_text(encoding="utf-8")


def test_a_blank_key_keeps_the_stored_one_and_clear_key_removes_it(workbench, cloud_on):
    post_json(workbench.base, "/settings", {"comfy_api_key": KEY})
    _, kept = post_json(workbench.base, "/settings", {"comfy_api_key": ""})
    entry = f"comfy:{kept['comfy_host']}"
    assert workbench.key_store.get(entry) == KEY

    status, cleared = post_json(workbench.base, "/settings/clear-key", {"key": "comfy_api_key"})

    assert status == 200, cleared
    assert cleared["comfy_key_set"] is False
    assert workbench.key_store.get(entry) is None


def test_a_key_is_kept_for_its_host_and_never_sent_to_another(workbench, cloud_on, tmp_path):
    cloud, other = "https://cloud.comfy.org", "http://127.0.0.1:8188"
    _, saved = post_json(workbench.base, "/settings", {"comfy_host": cloud, "comfy_api_key": KEY})
    assert saved["comfy_key_set"] is True

    _, moved = post_json(workbench.base, "/settings", {"comfy_host": other})
    assert moved["comfy_key_set"] is False  # this host has none
    _, back = post_json(workbench.base, "/settings", {"comfy_host": cloud})
    assert back["comfy_key_set"] is True  # and the first one's was kept

    told = []
    service = _service(tmp_path, cloud, KEY, factory=lambda s: told.append(s) or s)
    service.client()
    service._settings.update({"comfy_host": other})
    service.client()
    assert [each["comfy_api_key"] for each in told] == [KEY, ""]


def test_the_key_is_not_in_the_trail(workbench, cloud_on):
    post_json(workbench.base, "/settings", {"comfy_api_key": KEY})

    found = trail_until(workbench, lambda es: bool(es), source="request")

    assert KEY not in json.dumps(found)
    assert '"comfy_api_key": "•••"' in found[0]["detail"]["body"]


def test_the_settings_page_has_a_row_for_the_key(workbench, cloud_on):
    rows = {row["key"]: row for row in get_json(workbench.base, "/settings.json")["described"]}

    assert rows["comfy_api_key"]["section"] == "comfyui"
    assert rows["comfy_api_key"]["kind"] == "secret"
    assert list(rows).index("comfy_api_key") == list(rows).index("comfy_host") + 1
    assert rows["comfy_api_key"]["experimental"] is True
    assert rows["comfy_api_key"]["added_in"] == "1.0.0"
    assert "https://cloud.comfy.org" in rows["comfy_host"]["hint"]


def test_every_client_is_handed_the_stored_key(tmp_path):
    told = []
    service = _service(tmp_path, "http://127.0.0.1:1", KEY, factory=lambda s: told.append(s) or s)

    service.client()

    assert told[0]["comfy_host"] == "http://127.0.0.1:1"
    assert told[0]["comfy_api_key"] == KEY


def test_comfy_cloud_is_told_by_the_host_kept_in_settings():
    cloud = comfy_service._default_factory(
        {"comfy_host": "https://cloud.comfy.org", "comfy_api_key": KEY, "comfy_cloud": True}
    )
    own = comfy_service._default_factory(
        {"comfy_host": "http://127.0.0.1:8188", "comfy_cloud": True}
    )
    off = comfy_service._default_factory(
        {"comfy_host": "https://cloud.comfy.org", "comfy_cloud": False}
    )

    assert isinstance(cloud, ComfyClient) and cloud.cloud
    assert isinstance(own, ComfyClient) and not own.cloud
    assert isinstance(off, ComfyClient) and not off.cloud  # asked as a ComfyUI of one's own


def test_the_stored_key_is_sent_with_the_health_check(tmp_path, keyed_host, caplog):
    with caplog.at_level(logging.DEBUG):
        health = _service(tmp_path, keyed_host, KEY).health()

    assert health["ok"] is True and health["version"] == "0.9.1"
    assert Keyed.asked == [{"path": "/system_stats", "key": KEY}]
    assert KEY not in json.dumps(health)
    assert KEY not in caplog.text


def test_a_refused_key_is_said_by_code_not_as_offline(tmp_path, keyed_host, caplog):
    with caplog.at_level(logging.DEBUG):
        health = _service(tmp_path, keyed_host, "a-wrong-key").health()

    assert health["ok"] is False
    assert health["error"]["code"] == "comfy.key_refused"
    assert health["error"]["message"] == (
        "ComfyUI refused the API key; store a working one in settings › ComfyUI"
    )
    assert "a-wrong-key" not in json.dumps(health) + caplog.text


def test_a_host_that_asks_for_a_key_when_none_is_stored_says_so(tmp_path, keyed_host):
    health = _service(tmp_path, keyed_host).health()

    assert health["ok"] is False
    assert health["error"]["code"] == "comfy.key_needed"
    assert Keyed.asked == [{"path": "/system_stats", "key": None}]


def test_a_key_stored_meanwhile_is_tried_at_once(tmp_path, keyed_host):
    service = _service(tmp_path, keyed_host)
    assert service.health()["ok"] is False

    service._settings.update({"comfy_api_key": KEY})

    assert service.health()["ok"] is True  # not the answer kept for a few seconds


def test_the_page_is_told_the_key_was_refused(workbench, cloud_on):
    workbench.fakes.comfy = RefusedKey

    health = get_json(workbench.base, "/comfy/health")
    assert health["ok"] is False and health["error"]["code"] == "comfy.key_refused"

    status, check = post_json(workbench.base, "/checks/comfyui/run", {})
    assert status == 200 and check["last"]["error"]["code"] == "comfy.key_refused"


def test_a_render_is_refused_with_the_key_s_code(workbench, cloud_on):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})
    workbench.fakes.comfy = RefusedKey

    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})

    assert status == 502
    assert data["code"] == "comfy.key_refused"
    assert get_json(workbench.base, "/renders")["entries"] == []


def test_a_job_that_lost_its_key_says_so_in_the_page_s_words():
    refused = comfy_failure(Refused("Comfy Cloud refused the API key", keyed=True))
    needed = comfy_failure(Refused("Comfy Cloud asks for an API key", keyed=False))

    assert refused is not None and refused["code"] == "comfy.key_refused"
    assert needed is not None and needed["code"] == "comfy.key_needed"


# -- Comfy Cloud off (the default): the key's row, words and header are not there.


def test_while_comfy_cloud_is_off_settings_has_no_key_row_and_the_host_names_no_cloud(workbench):
    rows = {row["key"]: row for row in get_json(workbench.base, "/settings.json")["described"]}

    assert "comfy_api_key" not in rows
    assert rows["comfy_host"]["hint"] == "the address ComfyUI serves on"
    assert "experimental" not in rows["comfy_host"]


def test_while_comfy_cloud_is_off_a_stored_key_is_kept_but_never_sent(tmp_path, keyed_host):
    told = []
    service = _service(tmp_path, keyed_host, KEY, cloud=False)

    health = service.health()

    assert Keyed.asked == [{"path": "/system_stats", "key": None}]
    assert health["ok"] is False
    assert health["error"]["code"] == "upstream.comfy"  # not comfy.key_needed
    assert service._settings.secret("comfy_api_key", keyed_host) == KEY  # still in the keyring
    _service(tmp_path, keyed_host, KEY, lambda s: told.append(s) or s, cloud=False).client()
    assert told[0]["comfy_api_key"] == "" and told[0]["comfy_cloud"] is False


def test_turning_comfy_cloud_on_sends_the_stored_key_at_once(tmp_path, keyed_host):
    service = _service(tmp_path, keyed_host, KEY, cloud=False)
    assert service.health()["ok"] is False

    FeatureService(service._settings).change({CLOUD: True})

    assert service.health()["ok"] is True  # not the answer kept for a few seconds
    assert Keyed.asked[-1] == {"path": "/system_stats", "key": KEY}


def test_while_comfy_cloud_is_off_a_refusal_is_not_said_as_a_key(workbench):
    post_json(workbench.base, "/settings", {"comfy_api_key": KEY})
    workbench.fakes.comfy = RefusedKey

    health = get_json(workbench.base, "/comfy/health?force=true")
    assert health["ok"] is False and health["error"]["code"] == "upstream.comfy"

    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})
    status, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 502 and data["code"] not in ("comfy.key_refused", "comfy.key_needed")
