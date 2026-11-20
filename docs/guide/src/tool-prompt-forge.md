# prompt-forge

prompt-forge turns one prompt into a batch of variation prompts. You give it a finished prompt such as "a 2D pixel art sprite of a deer, side view, flat white background" and it writes eight variations of it: a fawn, an elder stag, a winter coat, a moss deer, a spirit form, and so on. Each one is a complete prompt, ready for an image generator.

Reach for it when you have one prompt you like and want a family of assets that look as if they belong to the same game. It is the first tool of the rendering chain: the file it writes, a `prompts.json`, is what [`comfy-batch`](tool-comfy-batch.md) renders.

The writing is done by a language model (an LLM). prompt-forge works with any model that speaks the OpenAI API: a local one served by Ollama, LM Studio or vLLM, or a hosted one.

## Setting it up

The tools do not come with the installed app. You need the project's repository cloned to your disk (the [overview](index.md#install) shows how) and [uv](https://docs.astral.sh/uv/), which runs them. Each tool is a project of its own, so install it once from its folder:

```
cd tools/prompt-forge
uv sync
```

Then run the commands below from that folder.

You also need a model to ask. For a local Ollama that is `ollama serve` and a model you have pulled; nothing else needs setting, since Ollama's address is the default. For another server or a hosted model, pass its address with `--base-url` and its key with `--api-key` (or keep the key in the `OPENAI_API_KEY` environment variable).

## A first run

Start with a dry run. It calls no model and writes no file, so you can try it before anything is set up:

```
uv run forge-prompts "@examples/input/anchor.txt" --dry-run
```

```
would ask (unset) at http://127.0.0.1:11434/v1 for 8 qwen variation prompts (10366 chars of system prompt)
dry run: nothing written
```

The line says what would be sent and where. `(unset)` stands for the model name, which only a real run needs.

For a real run, name the model:

```
uv run forge-prompts "a 2D pixel art sprite of a deer, side view, flat white background" --model qwen2.5:14b
```

This writes the variations to a file under `prompts/`, named after the prompt. Choose the file yourself with `-o`.

## The prompt you start from

The prompt you hand over is called the *anchor*. prompt-forge splits it in two. The parts that set the look (what kind of asset it is, the framing, the background, the lighting, the style) are copied word for word into every variation. The subject is the part each variation rewrites. That is why the batch reads as one game's assets and not as eight unrelated pictures.

A long anchor is awkward to type in a shell, so you can keep it in a text file and write `@` before the path, as the dry run above does. The file must be UTF-8.

If you do not have a finished prompt yet, give a rough idea with `--idea` in place of the anchor. The model first writes an anchor from it, then varies that:

```
uv run forge-prompts --idea "@idea.txt" -n 12 --model qwen2.5:14b
```

## Steering the variations

Left alone, prompt-forge spreads the batch over different kinds of change, which it calls *axes*: size and age, anatomy, season, biome, element, material, rarity, gear, undead and more. A batch of eight covers at least five of them. It prefers changes that alter the outline of the subject over a change of colour, and it orders the batch from the down-to-earth to the fantastical.

You can steer this in three ways.

**Ask for particular axes** with `--axis`, which you can repeat. For a set of potion icons you may care about tier and element more than anything else:

```
uv run forge-prompts "a potion bottle icon" --axis tier --axis element -o prompts/potions.json --model qwen2.5:14b
```

**Give rules in plain words** with `--rules`: how long a prompt may be, what style to keep, what to leave out. For example `--rules "no wings, under 40 words"`. A thing you rule out is simply left out of the prompts. It is not written as "no wings", because naming a thing in a prompt tends to put it in the picture. Rules can come from a file too, with `@path`.

**Add to a batch you already have** with `--avoid-existing prompts/deer.json`. The new prompts are written to differ from the ones in that file. Without it, a second run from the same anchor mostly repeats the first. Only the new prompts are written, so give `-o` a new file name.

## Which generator the prompts are for

Different generators want differently shaped prompts, and `--target-model` picks the shape.

- `qwen`, the default, writes prompts of one to three sentences for the Qwen image models.
- `h3` writes the structured video and audio descriptions the MiniMax H3 video model expects.
- `music` writes songs for MiniMax Music 3. Each variation is a short description of the track plus lyrics, and the batch varies by musical things (the moment in the game, energy, lead instrument, vocals, length) and not by the sprite axes.

Each of the three is a *forge*: a Markdown file of rules for one generator. You can write your own for another generator. It starts with a head between two `+++` lines, then the rules in plain words:

```markdown
+++
id = "flux"
name = "FLUX.1"
description = "one paragraph per prompt"
kind = "image"
+++
# FLUX.1

Write each prompt as one paragraph of 40 to 80 words ...
```

`kind` is `image`, `video` or `song`. Add it with `--forge flux.md`, or `--forge forges/` for a folder of them, and pick it by its id with `--target-model flux`. `--target-model` also takes the file itself: `--target-model flux.md`. To see whether a file is a forge without running anything, use `--check flux.md`: it prints the id, name and kind, or what is wrong. A skill's SKILL.md is not a forge. The shape of the model's answer stays the tool's own, so a forge only changes how each prompt is worded.

## Options

| Option             | Meaning                                                                        |
| ------------------ | ------------------------------------------------------------------------------ |
| `anchor`           | the prompt to vary, or `@path` to read it from a file                          |
| `--idea`           | a rough idea to build the anchor from first, or `@path`                        |
| `-n, --count`      | how many prompts to write (default 8)                                          |
| `--axis`           | prefer a kind of variation; repeatable                                         |
| `--rules`          | rules for the writer: length, style, things to leave out, or `@path`           |
| `--avoid-existing` | a prompts file the new prompts must differ from; only the new ones are written |
| `--target-model`   | `qwen` (default), `h3`, `music`, a forge's id, or a forge file                 |
| `--forge`          | add a forge file, or a folder of them; repeatable                              |
| `--check`          | check one forge file: its id, name and kind, or what is wrong                  |
| `--model`          | the model's name on the server (required unless `--dry-run`)                   |
| `--base-url`       | the server's address (default `http://127.0.0.1:11434/v1`)                     |
| `--api-key`        | the API key (default: the `OPENAI_API_KEY` environment variable, else none)    |
| `--temperature`    | how freely the model writes (default 0.9)                                      |
| `-o, --output`     | the output file (default `prompts/<slug>.json`)                                |
| `--dry-run`        | show the request; call nothing, write nothing                                  |
| `--force`          | overwrite an existing output file                                              |
| `-q, --quiet`      | no progress or summary; errors still print                                     |

The command ends with exit code 0 on success, 1 when the model call failed or its reply could not be read, and 2 for a bad argument, a missing input file, or an output file that exists and was not forced.

## What it writes

One file, the `prompts.json`. It records the anchor (and the idea, if you gave one), the settings of the run, and one entry per prompt with a short label, the prompt itself and the axes it changed. A music batch has each song's lyrics beside its prompt.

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

Hand this file to [`comfy-batch`](tool-comfy-batch.md) to render every prompt in it. The examples page shows more dry runs with what each printed.
