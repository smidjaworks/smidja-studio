# workbench-llm

LLM providers, the models each offers and what each model can do, for a host that talks to
OpenAI-compatible servers and to Anthropic. Standard library only: the host keeps the keys and
builds its own clients.

```python
from workbench_llm import ModelCatalog, ModelRegistry, Provider, ProviderRegistry

PROVIDERS = ProviderRegistry(
    [
        Provider("local", "Local (Ollama)", "http://127.0.0.1:11434/v1"),
        Provider("openai", "OpenAI", "https://api.openai.com/v1", "gpt-4o-mini", needs_key=True),
        Provider(
            "anthropic",
            "Anthropic",
            "https://api.anthropic.com",
            "claude-opus-5-5",
            needs_key=True,
            api="anthropic",
        ),
    ]
)
models = ModelRegistry(
    PROVIDERS,
    catalog=ModelCatalog.read("model_catalog.json"),
    known=lambda: settings["llm_models"],
)

models.models("anthropic", key=key)  # [ModelInfo(id=..., label=..., sees="yes", context=...), ...]
models.remember("local", "qwen3:14b", "no")  # it refused tools: say so from now on
models.get("local", "qwen3:14b").tools  # "no"
models.get("openai", "o3").sampling  # False: send it no temperature
```

- **`Provider`**: a preset (`id`, `label`, `base_url`, `default_model`, `needs_key`, `takes_key`,
  `api`) and the `ModelSource` its models are listed through (by its `api` when none is given).
  `needs_key` says it cannot be asked without a key, `takes_key` that it may be given one (an
  address of the person's own, which may ask for one).
  `api` is the wire format, `openai` (chat completions: OpenAI, DeepSeek, Together, Ollama,
  LM Studio, vLLM) or `anthropic` (Anthropic's messages); the host builds the client for it.
  `described()` is what a settings page draws.
- **`ModelSource`**: the one interface, `models(provider, base_url, key) -> list[ModelInfo]`,
  raising `ListingFailed` when it cannot answer.
  - `OpenAICompatibleModels` asks `GET {base_url}/models`.
  - `AnthropicModels` asks `GET {base_url}/v1/models` (`x-api-key`, `anthropic-version`), page
    by page, and reads what each model can do from the answer: its label, window
    (`max_input_tokens`), longest answer (`max_tokens`), and whether it sees images and thinks.
  - `StaticModels` is a fixed list; `LayeredModels` merges several, a later one's words winning,
    failing only when every one fails. `source_for(api)` is the default source of an API.

  Each fetches through an injectable `fetch`.
- **`ModelInfo`**: `id`, `label`, and what the model can do. `tools`, `sees`, `temperature`
  (takes sampling settings) and `thinking` are each `yes`, `no` or `unknown`; `context` and
  `max_output` are tokens or `None`. `seeing` (send it images) is true only on a `sees: yes`;
  `sampling` (send it a temperature) is false only on a `temperature: no`. `over(under)` lays one
  model's words on another's. `model_from(id, words)` reads a host's words leniently.
- **`ModelCatalog`**: a host's written-down knowledge of model families, as data
  (`{read, models: [{match, provider?, label?, tools?, sees?, temperature?, thinking?, context?,
  max_output?, note?, source?}]}`). `match` is a regex searched in the id, case aside, and
  `provider` limits an entry to one provider. `lookup(provider, id)` lays every matching entry
  together, the provider's own and earlier ones winning. `from_data` and `read(path)` raise
  `BadRegistry` saying where.
- **`ProviderRegistry`**: the providers in order, a default, `get` (raising `UnknownProvider`).
  `from_data` reads a host's list kept as data (`{default?, providers: [{id, label, api?,
  base_url?, default_model?, needs_key?, takes_key?}]}`), and `read(path)` reads the same from a JSON file.
  Anything else is `BadRegistry`, saying where.
- **`ModelRegistry`**: a provider's models, laid from the bottom up:
  1. the catalog (`catalog`);
  2. the listing (cached `ttl` seconds per base URL; `refresh=True` asks again);
  3. the provider's default model;
  4. what calls showed (`remember`);
  5. what the host knows (`known`, `{provider: {model: {label?, tools?, sees?, temperature?,
     thinking?, context?, max_output?}}}`, read fresh on every call).

  Later layers win, so a person can correct anything. `get` answers one model without asking
  anyone. `on_remember` hands what a call showed to the host to keep.

asset-workbench's providers and catalog, and what it does with a model's words, are in
[its README](../../apps/asset-workbench/README.md#llm-providers-and-models).

Tests: `uv run pytest`.
