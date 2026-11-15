# comfy-batch

Renders a batch of prompts through a running ComfyUI and saves the images, clips and audio it makes, with a manifest that ties each file to its prompt and seed. The prompts come from a [`prompt-forge`](tool-prompt-forge.md) `prompts.json`, a JSON list, or the command line.

## Usage

Run these from the tool's folder, `tools/comfy-batch/`.

Export the workflow from ComfyUI with **Save (API Format)**, then:

```
uv sync
uv run batch-comfy prompts/deer.json --workflow flux.json
uv run batch-comfy prompts/deer.json --workflow sdxl.json --size 768x768 --images-per-prompt 4
uv run batch-comfy --workflow flux.json --prompt "a red potion" --prompt "a blue potion"
uv run batch-comfy prompts/deer.json --workflow flux.json --dry-run
```

ComfyUI must be running (default `http://127.0.0.1:8188`) with the models the workflow uses.

## How it reads a workflow

It follows the graph's wiring to find the sampler, the positive prompt node, the seed and the latent size, so you don't edit the JSON by hand. It also finds the lyrics field of a music model. When a graph is unusual, pin nodes yourself: `--node-map positive=6,seed=3,latent=5`.

The render settings (`--steps`, `--cfg`, `--sampler`, `--scheduler`, `--denoise`, `--negative`) override the workflow's saved values for the whole batch. A setting the graph has no field for is reported and left alone.

## Seeds

`--seed` sets the base. `--seed-strategy` is `fixed`, `increment` (default) or `random`. `--seed-scope` changes it per `image` (default), per `prompt`, or once per `batch`. A random run can be repeated from its base seed.

## Options

| Option                                                               | Meaning                                       |
| -------------------------------------------------------------------- | --------------------------------------------- |
| `prompts_file`                                                       | a `prompts.json`, or a JSON list of strings   |
| `--workflow`                                                         | API-format workflow JSON (required)           |
| `--prompt`                                                           | a prompt to render; repeatable                |
| `--host`                                                             | ComfyUI address                               |
| `--size`                                                             | latent size as `WxH`                          |
| `--seed`                                                             | base seed (default 0)                         |
| `--seed-strategy`                                                    | `fixed`, `increment`, `random`                |
| `--seed-scope`                                                       | `image`, `prompt`, `batch`                    |
| `--images-per-prompt`                                                | default 1                                     |
| `--node-map`                                                         | pin nodes by id                               |
| `--steps` `--cfg` `--sampler` `--scheduler` `--denoise` `--negative` | override the workflow                         |
| `--lyrics`                                                           | words to sing, for prompts without their own  |
| `-o, --output`                                                       | output folder (default `renders/`)            |
| `--dry-run`                                                          | show the plan; contact nothing, write nothing |
| `--force`                                                            | overwrite `<output>/manifest.json`            |
| `-q, --quiet`                                                        | no progress or summary; errors still print    |

Exit codes: 2 for a bad argument, file or workflow, 1 when ComfyUI failed, 0 on success.

## Output

The rendered files plus `manifest.json`: the workflow, settings, the nodes it found, and one entry per file (prompt, seed, size, media type, where it was saved). They go straight into the output folder; no run subfolder is made, so give each batch its own `-o`. A folder that already holds a `manifest.json` is refused unless `--force` is given.

It can also be used as a Python library (`run_batch`, `ComfyClient`), with progress events, stopping, and image-to-text describe workflows. See the [full README](https://github.com/ppincak/smidja-studio/blob/main/tools/comfy-batch/README.md).
