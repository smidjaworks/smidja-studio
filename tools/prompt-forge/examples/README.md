# prompt-forge examples

`input/anchor.txt` is one finished Qwen sprite prompt — a deer with branching
antlers, side view, flat white background — the anchor the examples fan out from.

The examples below are **dry runs**, so they need no model: they show what
prompt-forge would send. To generate real variations, uncomment the last command
in `run.ps1` / `run.sh` and point `--model` at a local endpoint (e.g. `ollama
serve` with a pulled model); its output would land in `examples/out/`, which is
not tracked.

Run them:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

## 1. What would it send?

```powershell
uv run forge-prompts "@examples/input/anchor.txt" --dry-run
```

```
would ask (unset) at http://127.0.0.1:11434/v1 for 8 qwen variation prompts (10337 chars of system prompt)
dry run: nothing written
```

A dry run assembles the whole request — the embedded method, the axis catalogue,
and the Qwen output contract add up to that system prompt — without calling a
model or writing a file. `(unset)` is the model name, which a dry run does not
require; a real run needs `--model`.

## 2. A different target model and count

```powershell
uv run forge-prompts "@examples/input/anchor.txt" -n 12 --target-model h3 --dry-run
```

```
would ask (unset) at http://127.0.0.1:11434/v1 for 12 h3 variation prompts (10287 chars of system prompt)
dry run: nothing written
```

`--target-model h3` swaps the Qwen contract for MiniMax H3's structured
video+audio format, so every variation would come back as an H3 document rather
than a one-line image prompt. The count flows through to the request.

## 3. Steer the writer with rules

```powershell
uv run forge-prompts "@examples/input/anchor.txt" --rules "no wings, under 40 words" --dry-run
```

```
would ask (unset) at http://127.0.0.1:11434/v1 for 8 qwen variation prompts (10337 chars of system prompt)
rules: no wings, under 40 words
dry run: nothing written
```

`--rules` is plain words for the writer: how long a prompt may run, what style to
keep, what to leave out. It goes in the user message, below the anchor, where it
overrides the built-in defaults. A thing a rule excludes is left out of the prompt
rather than written as a negation, since "no wings" tends to put wings in the
picture. The summary echoes the rules so a run says what steered it, and they are
recorded under `settings.rules` in the written file. Like the anchor, `--rules`
accepts `@path`.

## 4. Add to a batch you already have

```powershell
uv run forge-prompts "@examples/input/anchor.txt" --avoid-existing examples/input/deer-batch.json --dry-run
```

```
would ask (unset) at http://127.0.0.1:11434/v1 for 8 qwen variation prompts (10337 chars of system prompt)
avoiding 2 existing prompts
dry run: nothing written
```

`--avoid-existing` reads the prompts out of an earlier file and lists them for the
writer under "already written", with the instruction to make every new prompt
differ on at least one axis. Without it a second run from the same anchor mostly
repeats the first. Only the new prompts are written, so give `-o` a new file; the
two files can then be merged or rendered separately.

## 5. A forge of your own

```powershell
uv run forge-prompts "@examples/input/anchor.txt" --forge examples/input/forges --target-model flux --dry-run
```

```
would ask (unset) at http://127.0.0.1:11434/v1 for 8 flux variation prompts (8269 chars of system prompt)
dry run: nothing written
```

A forge is the formatting rules for one target model. `qwen`, `h3` and `music` come built in;
`input/forges/flux.md` is one more, a Markdown file whose TOML front matter (between `+++`
lines) names it and says its kind, and whose body is the rules. `--forge` adds a file or a
folder of them, and `--target-model` then names one by its id (or takes a forge file's path
directly). The reply's JSON shape is prompt-forge's own and goes after the forge's rules, so a
forge only ever changes how a prompt is written.

## 6. Is this file a forge?

```powershell
uv run forge-prompts --check examples/input/forges/flux.md
```

```
id    flux
name  FLUX.1
kind  image
```

`--check` reads one file and says which forge it is, without running anything.

## 7. A skill is not a forge

```powershell
uv run forge-prompts --check examples/input/not-a-forge.md
```

```
error: not-a-forge.md does not open with front matter between +++ lines
```

A skill's `SKILL.md` opens with YAML between `---` lines; it is written for an agent with tools,
and prompt-forge does not read it. The check exits 2, as any bad input does.

## 8. The real thing

Uncomment step 8 in the runner and point it at a model you have running:

```powershell
uv run forge-prompts "@examples/input/anchor.txt" --model qwen2.5:14b -o examples/out/deer.json --force
```

That writes `examples/out/deer.json` — eight finished variation prompts (a fawn, a
doe, an elder stag, a winter coat, a moss deer, a war mount, a spirit deer, a
skeletal deer, near to far) — the same `prompts.json` that `comfy-batch` renders.
