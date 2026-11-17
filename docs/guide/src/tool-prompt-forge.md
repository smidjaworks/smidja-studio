# prompt-forge

Turns one prompt into a batch of variation prompts, using any OpenAI-compatible LLM (Ollama, LM Studio, vLLM or a cloud endpoint). Give it "a 2D pixel art sprite of a deer, side view" and it writes eight variations: a fawn, an elder stag, a winter coat, and so on. The `prompts.json` it writes is what [`comfy-batch`](tool-comfy-batch.md) renders.

## Usage

Run these from the tool's folder, `tools/prompt-forge/`.

```
uv sync
uv run forge-prompts "a 2D pixel art sprite of a deer, side view, flat white background" --model qwen2.5:14b
uv run forge-prompts --idea "@idea.txt" -n 12 --model qwen2.5:14b
uv run forge-prompts "a potion bottle icon" --axis tier --axis element -o prompts/potions.json --model qwen2.5:14b
uv run forge-prompts "a deer sprite" --dry-run
```

`@path` reads the anchor from a file.

`--avoid-existing prompts/deer.json` adds to a batch: the new prompts differ from the ones in that file. Only the new ones are written, so give `-o` a new file.

## How it works

- The parts of the anchor that set the style (type, framing, background, lighting) are copied into every variation, and only the subject changes. That keeps the batch looking like one game's assets.
- Variations cover at least five different kinds of change (size, season, element, rarity, gear, …), preferring ones that change the silhouette.
- `--target-model` sets the prompt format: `qwen` for images (default), `h3` for video, `music` for songs with lyrics.

## Options

| Option             | Meaning                                                      |
| ------------------ | ------------------------------------------------------------ |
| `anchor`           | the prompt to vary (or `@path`)                              |
| `--idea`           | a rough idea to build the anchor from first (or `@path`)     |
| `-n, --count`      | how many prompts (default 8)                                 |
| `--axis`           | prefer a kind of variation; repeatable                       |
| `--rules`          | extra rules: length, style, things to leave out (or `@path`) |
| `--avoid-existing` | a prompts file the new prompts must differ from              |
| `--target-model`   | `qwen` (default), `h3` or `music`                            |
| `--model`          | the model name (required unless `--dry-run`)                 |
| `--base-url`       | endpoint (default `http://127.0.0.1:11434/v1`)               |
| `--api-key`        | API key (default `OPENAI_API_KEY`)                           |
| `--temperature`    | default 0.9                                                  |
| `-o, --output`     | output file (default `prompts/<slug>.json`)                  |
| `--dry-run`        | show the request; call nothing, write nothing                |
| `--force`          | overwrite the output file                                    |
| `-q, --quiet`      | no progress or summary; errors still print                   |

Exit codes: 2 for a bad argument or refusing to overwrite, 1 when the model call failed, 0 on success.

It can also be used as a Python library (`generate_variations`, `write_prompts`). See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/prompt-forge/README.md).
