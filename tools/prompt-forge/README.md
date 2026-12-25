# prompt-forge

Expand one game-asset prompt into a batch of distinct, model-tuned variation
prompts, using any OpenAI-compatible LLM. Give it an anchor — "a 2D pixel art
sprite of a deer, side view, flat white background" — and it returns eight
variations (a fawn, an elder stag, a winter coat, a moss deer, a spirit form, and
so on), each a complete prompt ready to paste into a generator.

It is the runnable counterpart of the repo's `sprite-prompt-variations` skill: the
same axis catalogue and method, but driven by a local or cloud model so it fits in
a pipeline. The batch it writes (`prompts.json`) is exactly what `comfy-batch`
reads to render each variation, and what `asset-workbench` drives from the browser.

## Setup

```powershell
cd prompt-forge
uv sync
```

The model is whatever OpenAI-compatible endpoint you point it at. For a local
[Ollama](https://ollama.com) that is nothing more than `ollama serve` and a pulled
model; LM Studio and vLLM expose the same API shape. A cloud endpoint works too —
pass `--base-url` and `--api-key` (or set `OPENAI_API_KEY`).

## Usage

```powershell
# preview the request without calling the model or writing anything
uv run forge-prompts "a 2D pixel art sprite of a deer, side view, flat white background" --dry-run

# the real thing, against a local Ollama model
uv run forge-prompts "a 2D pixel art sprite of a deer, side view, flat white background" --model qwen2.5:14b

# a rough idea instead of a finished prompt, read from a file, twelve of them
uv run forge-prompts --idea "@idea.txt" -n 12 --model qwen2.5:14b

# prioritise particular axes, and choose the output file
uv run forge-prompts "a potion bottle icon" --axis tier --axis element -o prompts/potions.json --model qwen2.5:14b
```

The anchor (or `--idea`) accepts `@path` to read the text from a file, which keeps
a long prompt out of the shell. The file is UTF-8, with or without a BOM; another
encoding is refused.

See [examples/README.md](examples/README.md) for a full worked run and its output.

## How it decides

- **It splits the anchor** into *locked* parts (artifact type, framing, background,
  lighting, the style clause) copied verbatim into every variation, and the
  *variable* subject, which is what each variation rewrites — so the set reads as
  one game's assets.
- **It spreads across axes.** A batch of eight touches at least five different axes
  from the catalogue (size, anatomy, season, biome, element, material, rarity,
  gear, undead, …), preferring changes that alter the silhouette over colour swaps,
  and ordering them from grounded to fantastical.
- **It formats to the target model.** `--target-model qwen` (the default) produces
  1–3 sentence prompts under the Qwen image family's rules — right clause order,
  no negation, tag-spam stripped. `--target-model h3` produces the structured
  video+audio documents MiniMax H3 expects. `--target-model music` writes songs
  for MiniMax Music 3: each variation is a caption plus lyrics with section tags
  (`"lyrics"` beside `"prompt"` in `prompts.json`), fanned out over music axes (game
  moment, energy, lead, vocals, length) instead of the sprite ones. The contracts are embedded, so the
  tool needs no access to the repo's skills at runtime. (Those skills remain the
  source of truth; the embedded copies can be re-synced if they drift.) Each of the
  three is a *forge*, and more can be added (below).

## Forges

A forge is the formatting rules for one target model, in one Markdown file: TOML
front matter between `+++` lines, then the rules (the *contract*) in plain words.

```markdown
+++
id = "flux"
name = "FLUX.1"
description = "one natural-language paragraph per prompt for FLUX.1"
kind = "image"
+++
# FLUX.1 output contract

Each variation prompt targets FLUX.1, ...
```

- `id` names it for `--target-model`: lower-case letters, digits, `-` and `_`, at most 40;
  `method` and `variation-axes` are taken.
- `kind` is `image`, `video` or `song`. An image or video forge shares the method and the
  axis catalogue; a song forge brings its own in its contract, and its variations are a
  caption plus lyrics.
- The contract is at most 32 KB.

`--forge PATH` adds a forge file, or a folder of `.md` forge files (repeatable), and
`--target-model` names any loaded forge by id or takes a forge file's path directly.
`--check FILE` reads one file and prints its id, name and kind, or why it is not a forge,
without running anything. The built-in three (`resources/qwen.md`, `h3.md`, `music.md`) are
forge files too.

Only this format is read. A skill's `SKILL.md` (YAML between `---` lines) is not a forge:
skills are written for an agent with tools, and prompt-forge does not take one as rules.
A forge only says how a prompt is written: the JSON the reply comes back in is
prompt-forge's own, always placed after the forge's text, and the reply is parsed against
it, so a forge cannot change what comes back. Ids, missing fields, an unknown kind, a
contract too long and an id given twice are refused with a `ForgeError`, a `ValueError` that
carries a `code` (`forge.missing_field`, `forge.duplicate`, ...), its `template` and `params`.

## Options

| Option             | Meaning                                                                        |
| ------------------ | ------------------------------------------------------------------------------ |
| `anchor`           | anchor prompt to vary (or `@path` to read it from a file)                      |
| `--idea`           | a rough idea to build an anchor from first (or `@path`)                        |
| `-n`, `--count`    | how many variation prompts to produce (default: 8)                             |
| `--axis`           | prioritise a variation axis; repeatable                                        |
| `--rules`          | rules for the writer: length, style, things to leave out (or `@path`)          |
| `--avoid-existing` | a prompts file the new prompts must differ from; only the new ones are written |
| `--target-model`   | the forge to follow: `qwen` (default), `h3`, `music`, one added, or a file     |
| `--forge`          | add a forge file, or a folder of them; repeatable                              |
| `--check`          | check one forge file: print its id, name and kind, or why it is not one        |
| `--model`          | the model name the endpoint serves (required unless `--dry-run`)               |
| `--base-url`       | OpenAI-compatible endpoint (default: `http://127.0.0.1:11434/v1`)              |
| `--api-key`        | API key (default: the `OPENAI_API_KEY` env var, else none)                     |
| `--temperature`    | sampling temperature (default: 0.9)                                            |
| `-o`, `--output`   | output file (default: `prompts/<slug>.json`)                                   |
| `--dry-run`        | report the request without calling the model or writing                        |
| `--force`          | overwrite an existing output file                                              |
| `-q`, `--quiet`    | suppress the summary                                                           |

Exit codes: `2` for a bad argument, a missing input file, or refusing to
overwrite; `1` when the model call or parse failed; `0` on success.

## Output

One file, `prompts.json` (the manifest), recording the source anchor, the
settings, and one entry per prompt:

```json
{
  "source": { "anchor": "a 2D pixel art sprite of a deer...", "idea": null },
  "settings": {
    "model": "qwen2.5:14b", "base_url": "http://127.0.0.1:11434/v1",
    "temperature": 0.9, "count": 8, "axes": [], "target_model": "qwen", "rules": null
  },
  "generated_at": "2026-09-30T00:00:00+00:00",
  "count": 8,
  "prompts": [
    { "index": 0, "label": "Fawn — young, small",
      "prompt": "A 2D pixel art game sprite of a small spotted fawn ...",
      "axes": ["size and age"] }
  ]
}
```

A `--dry-run` returns the same shape with an empty `prompts` list and a
`planned_request` block (the model, the message sizes, a preview of the user turn)
instead — enough to see what would be sent, nothing written.

## As a library

```python
from prompt_forge import Client, generate_variations, write_prompts

client = Client(model="qwen2.5:14b", base_url="http://127.0.0.1:11434/v1")
manifest = generate_variations(anchor="a 2D pixel art sprite of a deer", client=client)
write_prompts(manifest, "prompts/deer.json")
```

After a call, `client.usage` holds its token counts (`{"prompt_tokens", "completion_tokens"}`,
kept per thread), or `None` when the server sent none. A stream asks for them with
`stream_options.include_usage` and has them once it is used up.

`Client` also takes `timeout` (seconds) and `max_retries`; left out, the OpenAI
SDK's own defaults apply (a long timeout, two retries), which is right for a
real generation and too patient for a quick reachability check.

`generate_variations` takes `rules=` too, the same free text as `--rules`, and
`existing=`, a list of prompts the new ones must differ from (`--avoid-existing`).

Forges as a library: `load_forges(*paths)` answers the built-in forges and those in each
path (a file or a folder) by id; `read_forge(path)` and `parse_forge_bytes(data, where)` read
one `Forge` (`id`, `name`, `description`, `kind`, `contract`, `path`, `builtin`);
`builtin_forges()` are the three. `generate_variations`, `build_messages` and `system_prompt`
take `target_model=` as a `Forge` or an id, looked up in `forges=` (the built-in ones when
left out).

A caller that keeps its own words for the pieces passes `parts=` to
`generate_variations`, `build_messages` or `system_prompt`: `{name: text}`, the names
`prompt_forge.system.parts_of(forges)` gives (`method`, `variation-axes` and each forge's id;
`PARTS` are those of the built-in ones). A piece it leaves out is prompt-forge's (a forge's own
contract); a name that is not one is refused. asset-workbench passes its model prompts
(`forge.*`) this way.

To watch a run, pass `on_partial`, `on_phase` or `should_stop` to `generate_variations`.
`Client.stream(messages)` yields the reply as it arrives, so `on_partial(done, writing)`
hears each prompt the moment it completes, and `should_stop` is asked after every chunk.
A run that is stopped, or whose connection drops after some prompts arrived, returns
those prompts with an `incomplete` block (`reason` and `error`) in the manifest rather
than failing. So does one whose reply ends inside the list, a model at its token limit
(`reason` is `error` and `error` is null). A client with only `complete` still works; it just reports in one step.

Any object with a `complete(messages) -> str` method can stand in for `Client`,
which is how the tests run without a model. `generate_variations(..., dry_run=True)`
builds the request and manifest without calling anything.

`Client.complete_tools(messages, tools) -> Reply` offers the model tools (OpenAI's shape,
`{type: "function", function: {name, description, parameters}}`) and answers its text and the
`ToolCall`s it asked for (`id`, `name`, `args`). Arguments that are not a JSON object come back
with `args` None and `error` saying why, never guessed. A backend or model that will not take
tools raises `ToolsRefused`. The CLI does not use it.

## Tests

```powershell
uv run pytest
```

The suite is offline: a stub OpenAI-compatible server (stdlib `http.server`) stands
in for the model, and a fake client covers the library, so no real backend or
network is needed.
