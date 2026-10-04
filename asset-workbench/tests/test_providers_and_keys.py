from asset_workbench import providers, settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.llm_service import LlmService
from asset_workbench.services.settings_service import SettingsService


def test_the_registry_lists_the_providers_in_order_with_openai_among_them():
    listed = providers.public_list()
    assert listed[0]["id"] == "local"  # the default stays first
    ids = [p["id"] for p in listed]
    assert "openai" in ids and "deepseek" in ids and "custom" in ids
    assert all({"id", "label", "base_url", "default_model", "needs_key"} <= p.keys() for p in listed)


def test_a_legacy_plaintext_key_is_moved_into_the_keyring_and_stripped(tmp_path):
    path = tmp_path / "settings.json"
    # An old file still carrying the key in the clear, under the default provider.
    settings.save({**settings.DEFAULTS, "llm_api_key": "sk-old"}, path)

    key_store = InMemoryKeyStore()
    settings.migrate_legacy_key(path, key_store)

    assert key_store.get("local") == "sk-old"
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
    service = LlmService(SettingsService(path), InMemoryKeyStore(), factory=_OkCompleter)

    result = service.test()

    assert result["ok"] is True
    assert result["model"] == "stub"
    assert isinstance(result["ms"], int)


def test_a_connection_test_posts_values_win_over_the_saved_ones(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "saved"}, path)
    seen = {}
    service = LlmService(
        SettingsService(path), InMemoryKeyStore(),
        factory=lambda s: seen.update(s) or _OkCompleter(s),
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

    service = LlmService(SettingsService(path), InMemoryKeyStore(), factory=boom)

    result = service.test()

    assert result["ok"] is False
    assert "connection refused" in result["error"]


def test_a_connection_test_needs_a_model(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": ""}, path)
    service = LlmService(SettingsService(path), InMemoryKeyStore(), factory=_OkCompleter)

    result = service.test()

    assert result["ok"] is False
    assert "model" in result["error"]


def test_a_connection_test_prefers_a_typed_key_but_falls_back_to_the_stored_one(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_provider": "openai", "llm_model": "gpt"}, path)
    key_store = InMemoryKeyStore()
    key_store.set("openai", "sk-stored")
    seen = {}
    service = LlmService(
        SettingsService(path), key_store,
        factory=lambda s: seen.update(s) or _OkCompleter(s),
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
    key_store.set("openai", "sk-live")

    seen = {}
    service = LlmService(SettingsService(path), key_store, factory=lambda s: seen.update(s))
    service.completer()

    assert seen["llm_api_key"] == "sk-live"
    assert seen["llm_model"] == "gpt-4o-mini"
