# comfy-batch examples

`input/workflow.json` is a minimal SDXL txt2img graph in ComfyUI's **API format** —
a checkpoint loader, an `EmptyLatentImage`, two `CLIPTextEncode` nodes, a
`KSampler`, a `VAEDecode`, and a `SaveImage`. `input/prompts.json` is a small
`prompt-forge`-shaped batch of three deer variations.

The examples below are **dry runs**, so they need nothing running: they show the
node map comfy-batch worked out and what it would queue. To render for real,
uncomment the last command in `run.ps1` / `run.sh` and point it at a ComfyUI with
the checkpoint installed; its images would land in `examples/out/`, which is not
tracked.

Run them:

```powershell
pwsh examples/run.ps1
```

or, from bash:

```bash
bash examples/run.sh
```

## 1. What would it queue?

```powershell
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --dry-run
```

```
mapped positive=6, seed=3.seed
would queue 3 generations (3 prompts x 1)
dry run: nothing written
```

comfy-batch read the graph and worked out, on its own, that node `6` is the
positive prompt (traced from the sampler's `positive` wire, not by reading its
text) and that the seed lives on the `seed` widget of the sampler, node `3`. Three
prompts, one image each, is three generations — none of them sent.

## 2. More images, at a set size

```powershell
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --size 768x768 --images-per-prompt 4 --dry-run
```

```
mapped positive=6, seed=3.seed
would queue 12 generations (3 prompts x 4)
dry run: nothing written
```

`--images-per-prompt 4` turns three prompts into twelve generations, each with its
own incrementing seed, and `--size 768x768` would be patched into the
`EmptyLatentImage`. Still a dry run, so nothing is queued.

## 3. The real thing

Uncomment step 3 in the runner, with a ComfyUI running that has the workflow's
checkpoint:

```powershell
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json -o examples/out --force
```

That queues each prompt, waits for it over the websocket (falling back to polling
`/history` if the socket is unavailable), downloads the images into
`examples/out/`, and writes `examples/out/manifest.json` tying every file back to
its prompt and seed.
