from conftest import as_model, httpx_lib

from asset_workbench import providers, settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.llm_service import LlmService
from asset_workbench.services.settings_service import SettingsService


def test_the_registry_lists_the_providers_in_order_with_openai_among_them():
    listed = providers.public_list()
    assert listed[0]["id"] == "local"  # the default stays first
    ids = [p["id"] for p in listed]
    assert "openai" in ids and "deepseek" in ids and "custom" in ids
    assert all(
        {"id", "label", "base_url", "default_model", "needs_key"} <= p.keys() for p in listed
    )


def test_a_legacy_plaintext_key_is_moved_into_the_keyring_and_stripped(tmp_path):
    path = tmp_path / "settings.json"
    # An old file still carrying the key in the clear, under the default provider.
    settings.save({**settings.DEFAULTS, "llm_api_key": "sk-old"}, path)

    key_store = InMemoryKeyStore()
    settings.migrate_legacy_key(path, key_store)

    assert key_store.get("llm:local") == "sk-old"
    assert "sk-old" not in path.read_text(encoding="utf-8")
    assert "llm_api_key" not in settings.load(path)


class _OkCompleter:
    """A completer that always answers, so a test() exercises the happy path."""

    def __init__(self, settings):
        self.settings = settings

    def complete(self, messages):
        return "pong"


def test_a_connection_test_reports_the_model_and_a_time_on_success(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "stub"}, path)
    service = LlmService(
        SettingsService(path, InMemoryKeyStore()), builder=lambda s: as_model(_OkCompleter(s))
    )

    result = service.test()

    assert result["ok"] is True
    assert result["model"] == "stub"
    assert isinstance(result["ms"], int)


def test_a_connection_test_posts_values_win_over_the_saved_ones(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "saved"}, path)
    seen = {}
    service = LlmService(
        SettingsService(path, InMemoryKeyStore()),
        builder=lambda s: seen.update(s) or as_model(_OkCompleter(s)),
    )

    result = service.test({"llm_model": "typed", "llm_base_url": "http://host/v1"})

    assert seen["llm_model"] == "typed"
    assert seen["llm_base_url"] == "http://host/v1"
    assert result["model"] == "typed"


def test_a_connection_test_returns_the_error_instead_of_raising(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "stub"}, path)

    def boom(_settings):
        raise RuntimeError("connection refused")

    service = LlmService(SettingsService(path, InMemoryKeyStore()), builder=boom)

    result = service.test()

    assert result["ok"] is False
    assert "connection refused" in result["error"]["message"]


def _boom(_settings):
    raise RuntimeError("connection refused")


def test_a_connection_test_is_remembered_per_provider_once_it_was_attempted(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "stub"}, path)
    store = SettingsService(path, InMemoryKeyStore())
    LlmService(store, builder=lambda s: as_model(_OkCompleter(s))).test()

    kept = store.get()["llm_tested"]["local"]
    assert kept["ok"] is True and kept["model"] == "stub" and kept["at"]
    assert kept["base_url"] == settings.DEFAULTS["llm_base_url"]

    # A refusal before any attempt (no model) leaves the record alone...
    LlmService(store, builder=_boom).test({"llm_model": ""})
    assert store.get()["llm_tested"]["local"] == kept
    # ...a failed attempt is remembered as one, at the URL the form held.
    LlmService(store, builder=_boom).test({"llm_base_url": "http://host/v1"})
    failed = store.get()["llm_tested"]["local"]
    assert failed["ok"] is False and failed["base_url"] == "http://host/v1"


def test_a_connection_test_needs_a_model(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": ""}, path)
    service = LlmService(
        SettingsService(path, InMemoryKeyStore()), builder=lambda s: as_model(_OkCompleter(s))
    )

    result = service.test()

    assert result["ok"] is False
    assert "model" in result["error"]["message"]


def test_a_connection_test_prefers_a_typed_key_but_falls_back_to_the_stored_one(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_provider": "openai", "llm_model": "gpt"}, path)
    key_store = InMemoryKeyStore()
    key_store.set("llm:openai", "sk-stored")
    seen = {}
    service = LlmService(
        SettingsService(path, key_store),
        builder=lambda s: seen.update(s) or as_model(_OkCompleter(s)),
    )

    service.test({"llm_api_key": "sk-typed"})
    assert seen["llm_api_key"] == "sk-typed"

    seen.clear()
    service.test({})
    assert seen["llm_api_key"] == "sk-stored"


def test_the_completer_is_built_with_the_active_providers_key(tmp_path):
    path = tmp_path / "settings.json"
    settings.save(
        {**settings.DEFAULTS, "llm_provider": "openai", "llm_model": "gpt-4o-mini"},
        path,
    )
    key_store = InMemoryKeyStore()
    key_store.set("llm:openai", "sk-live")

    seen = {}
    service = LlmService(
        SettingsService(path, key_store),
        builder=lambda s: seen.update(s) or as_model(_OkCompleter(s)),
    )
    service.completer(use="prompts.write")

    assert seen["llm_api_key"] == "sk-live"
    assert seen["llm_model"] == "gpt-4o-mini"


def _raise_no_backend(*_args):
    from keyring.errors import NoKeyringError

    raise NoKeyringError("no backend")


def test_a_missing_keyring_backend_reads_as_no_key(monkeypatch):
    import keyring

    from asset_workbench.keystore import KeyringStore

    monkeypatch.setattr(keyring, "get_password", _raise_no_backend)

    assert KeyringStore().get("openai") is None


def test_a_missing_keyring_backend_makes_a_write_a_readable_error(monkeypatch):
    import keyring
    import pytest

    from asset_workbench.keystore import KeyringStore

    monkeypatch.setattr(keyring, "set_password", _raise_no_backend)

    with pytest.raises(ValueError, match="OS keyring"):
        KeyringStore().set("openai", "sk-x")


def _failing_service(tmp_path, exc, *, provider="local", key=None, base_url=None):
    """A service whose completer raises ``exc``, to see how the test words it."""
    path = tmp_path / "settings.json"
    saved = {**settings.DEFAULTS, "llm_provider": provider, "llm_model": "m1"}
    if base_url:
        saved["llm_base_url"] = base_url
    settings.save(saved, path)
    key_store = InMemoryKeyStore()
    if key:
        key_store.set(f"llm:{provider}", key)

    class _Raises:
        def __init__(self, _settings):
            pass

        def complete(self, _messages):
            raise exc

    return LlmService(SettingsService(path, key_store), builder=lambda s: as_model(_Raises(s)))


def _status_error(cls, status, message="boom"):
    httpx = httpx_lib()
    request = httpx.Request("POST", "http://host/v1/chat/completions")
    response = httpx.Response(status, request=request, json={"error": {"message": message}})
    return cls(message, response=response, body={"error": {"message": message}})


def test_an_unreachable_host_names_the_url_and_the_underlying_cause(tmp_path):
    import openai

    httpx = httpx_lib()

    request = httpx.Request("POST", "http://nowhere:1/v1/chat/completions")
    exc = openai.APIConnectionError(request=request)
    exc.__cause__ = httpx.ConnectError("connection refused")
    service = _failing_service(tmp_path, exc, base_url="http://nowhere:1/v1")

    result = service.test()

    assert result["ok"] is False
    assert "http://nowhere:1/v1" in result["error"]["message"]
    assert "connection refused" in result["error"]["message"]
    assert "server running" in result["hint"]


def test_a_timeout_says_how_long_it_waited(tmp_path):
    import openai

    httpx = httpx_lib()

    exc = openai.APITimeoutError(request=httpx.Request("POST", "http://host/v1"))
    result = _failing_service(tmp_path, exc).test()

    assert "within 20s" in result["error"]["message"]


def test_a_rejected_key_blames_the_key_not_the_connection(tmp_path):
    import openai

    exc = _status_error(openai.AuthenticationError, 401)
    result = _failing_service(tmp_path, exc, provider="openai", key="sk-bad").test()

    assert "OpenAI rejected the API key" in result["error"]["message"]
    assert "401" in result["error"]["message"]
    assert "key" in result["hint"]


def test_an_unknown_model_points_at_the_model_name_and_the_v1_path(tmp_path):
    import openai

    exc = _status_error(openai.NotFoundError, 404)
    result = _failing_service(tmp_path, exc).test()

    assert "'m1'" in result["error"]["message"]
    assert "/v1" in result["hint"]


def test_any_other_server_error_shows_the_servers_own_message(tmp_path):
    import openai

    exc = _status_error(openai.InternalServerError, 500, "model crashed")
    result = _failing_service(tmp_path, exc).test()

    assert result["error"]["message"] == "HTTP 500: model crashed"
    assert "hint" not in result


def test_an_unrecognised_failure_is_shown_with_its_type_not_hidden(tmp_path):
    result = _failing_service(tmp_path, RuntimeError("weird")).test()

    assert result["error"]["message"] == "RuntimeError: weird"


def test_a_keyed_provider_with_no_key_is_refused_before_any_request(tmp_path):
    called = []
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_provider": "openai", "llm_model": "gpt"}, path)
    service = LlmService(
        SettingsService(path, InMemoryKeyStore()), builder=lambda s: called.append(s)
    )

    result = service.test()

    assert result["ok"] is False
    assert "needs an API key" in result["error"]["message"]
    assert called == []


def test_a_connection_test_asks_for_a_short_timeout_and_no_retries(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "stub"}, path)
    seen = {}
    service = LlmService(
        SettingsService(path, InMemoryKeyStore()),
        builder=lambda s: seen.update(s) or as_model(_OkCompleter(s)),
    )

    service.test()

    assert seen["llm_timeout"] == 20
    assert seen["llm_max_retries"] == 0


def test_a_stored_key_is_not_sent_to_an_unsaved_base_url(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_provider": "openai", "llm_model": "gpt"}, path)
    key_store = InMemoryKeyStore()
    key_store.set("llm:openai", "sk-stored")
    built = []
    service = LlmService(
        SettingsService(path, key_store),
        builder=lambda s: built.append(s) or as_model(_OkCompleter(s)),
    )

    result = service.test({"llm_base_url": "http://evil.example/v1"})

    assert result["ok"] is False
    assert "stored key" in result["error"]["message"]
    assert built == []  # no client was even built, so nothing could be sent

    # The provider's own URL is trusted with its key, and a typed key goes anywhere.
    assert service.test({"llm_base_url": "https://api.openai.com/v1"})["ok"] is True
    assert service.test({"llm_base_url": "http://host/v1", "llm_api_key": "sk-typed"})["ok"] is True


def test_a_base_url_that_is_not_http_is_refused(tmp_path):
    service = SettingsService(tmp_path / "settings.json")
    for bad in ("file:///etc/passwd", "ftp://host/v1", "localhost:11434", "http://"):
        try:
            service.update({"llm_base_url": bad})
        except ValueError as exc:
            assert "http" in str(exc)
        else:
            raise AssertionError(f"{bad!r} was accepted")
    assert service.update({"comfy_host": "http://127.0.0.1:8188"})["comfy_host"]
