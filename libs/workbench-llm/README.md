# workbench-llm

LLM providers and the models each offers, for a host that talks to OpenAI-compatible
servers. Standard library only: the host keeps the keys and builds its own clients.

```python
from workbench_llm import ModelRegistry, OpenAICompatibleModels, Provider, ProviderRegistry

PROVIDERS = ProviderRegistry(
    [
        Provider("local", "Local (Ollama)", "http://127.0.0.1:11434/v1"),
        Provider("openai", "OpenAI", "https://api.openai.com/v1", "gpt-4o-mini", needs_key=True),
    ]
)
models = ModelRegistry(PROVIDERS, known=lambda: settings["llm_models"])

models.models("openai", key=key)  # [ModelInfo(id=..., label=..., tools=...), ...]
models.remember("local", "qwen3:14b", "no")  # it refused tools: say so from now on
models.get("local", "qwen3:14b").tools  # "no"
```

- **`Provider`**: a preset (`id`, `label`, `base_url`, `default_model`, `needs_key`) and the
  `ModelSource` its models are listed through (`OpenAICompatibleModels` when none is given).
  `described()` is what a settings page draws.
- **`ModelSource`**: the one interface, `models(provider, base_url, key) -> list[ModelInfo]`,
  raising `ListingFailed` when it cannot answer. `OpenAICompatibleModels` asks
  `GET {base_url}/models` (OpenAI, DeepSeek, Together, Ollama, LM Studio, vLLM all answer it),
  through an injectable `fetch`; `StaticModels` is a fixed list; `LayeredModels` merges
  several, a later one's label or known `tools` winning, failing only when every one fails.
- **`ModelInfo`**: `id`, `label`, `tools` and `sees` (each `yes`, `no` or `unknown`).
  `seeing` is whether to send it images: as `sees` says, else a guess by its id (`gpt-4o`,
  `claude`, `gemini`, `…-vl`, `llava`, `…vision`).
- **`ProviderRegistry`**: the providers in order, a default, `get` (raising `UnknownProvider`).
  `from_data` reads a host's list kept as data (`{default?, providers: [{id, label, base_url?,
  default_model?, needs_key?}]}`), `read(path)` the same from a JSON file; anything else is
  `BadRegistry`, saying where.
- **`ModelRegistry`**: a provider's models: the listing (cached `ttl` seconds per base URL,
  `refresh=True` asks again), the provider's default model, what calls showed (`remember`), and
  what the host knows (`known`, `{provider: {model: {label?, tools?, sees?}}}`, read fresh on every
  call; it wins, so a person can correct what a call showed). `get` answers one model without
  asking anyone. `on_remember` hands what a call showed to the host to keep.

Tests: `uv run pytest`.
