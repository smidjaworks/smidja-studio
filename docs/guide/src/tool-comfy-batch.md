# comfy-batch

comfy-batch renders a list of prompts through ComfyUI and collects what comes out: images, and video clips and audio tracks too. You hand it a workflow you exported from ComfyUI and the prompts; it queues each one, waits for it, and saves the results in one folder.

Reach for it when you want many renders from one workflow without clicking through ComfyUI for each. The prompts usually come from a `prompts.json` written by [`prompt-forge`](tool-prompt-forge.md), but a plain JSON list of prompts or a few prompts typed on the command line work as well. Beside the files it writes a *manifest*, a JSON file that ties every file to the prompt and seed that made it, so a picture you like can be made again. [`contact-sheet`](tool-contact-sheet.md) reads that manifest to lay the whole batch out on one page.

## Setting it up

The tool is a project of its own. Install it once from its folder:

```
cd tools/comfy-batch
uv sync
```

Then run the commands below from that folder.

ComfyUI must be running, with the models your workflow uses installed. comfy-batch expects it at `http://127.0.0.1:8188`, which is where ComfyUI serves on your own machine; `--host` names another address.

The workflow must be saved from ComfyUI with **Save (API Format)**. The plain **Save** writes a different kind of file, which comfy-batch cannot read.

## A first run

See the plan before anything is rendered. A dry run does not contact ComfyUI and writes nothing:

```
uv run batch-comfy examples/input/prompts.json --workflow examples/input/workflow.json --dry-run
```

```
mapped positive=6, seed=3.seed
would queue 3 generations (3 prompts x 1)
dry run: nothing written
```

The first line says where in the workflow the prompt and the seed will be set (more on that below). The second says how much work it would be: three prompts, one image each.

Then render for real, with your own files:

```
uv run batch-comfy prompts/deer.json --workflow flux.json
```

Each prompt is queued and waited for, the files are downloaded into `renders/`, and a summary says what was made.

Without a prompts file, give the prompts on the command line:

```
uv run batch-comfy --workflow flux.json --prompt "a red potion" --prompt "a blue potion"
```

## How it reads a workflow

A workflow is a graph of connected nodes, and comfy-batch has to know which node holds the prompt text, which holds the seed, and which sets the picture's size. It works this out from the wiring, so you do not edit the workflow file by hand. It finds the sampler (the node that makes the picture), follows the sampler's positive input back to the text node that feeds it, and so tells the prompt from the negative prompt even though both are the same kind of node. It finds the seed and the size in the same way, and for a music model it also finds the field for the lyrics.

The `mapped` line of every run says what it found. When a workflow is unusual and it picks the wrong node, name the nodes yourself by their ids, and your choice wins:

```
uv run batch-comfy prompts/deer.json --workflow custom.json --node-map positive=6,seed=3,latent=5
```

Some workflows have no size to set: one that starts from a picture, or one whose width and height are wired in from another node. The manifest says so, and `--size` does nothing there.

## More pictures, another size

`--images-per-prompt` renders several pictures for each prompt, and `--size` sets the size of the picture as `WxH`:

```
uv run batch-comfy prompts/deer.json --workflow sdxl.json --size 768x768 --images-per-prompt 4
```

## Seeds

A *seed* is the number a render starts from: the same prompt, settings and seed give the same picture, and another seed gives another picture. Three options decide which seeds a batch uses.

- `--seed` is the number the batch starts from (0 unless you say).
- `--seed-strategy` says how the seed moves on. `increment`, the default, adds one each time. `fixed` keeps the same seed throughout. `random` draws seeds at random; the manifest records the base seed, so even a random run can be repeated.
- `--seed-scope` says how often it moves on. `image`, the default, gives every picture its own seed. `prompt` gives each prompt one seed for all its pictures. `batch` uses one seed for the whole run, which is useful when you want to compare prompts and nothing else.

## Changing the render settings

A workflow renders with the values it was saved with. To change them for a whole batch without touching the file, use `--steps`, `--cfg`, `--sampler`, `--scheduler` and `--denoise`, which set the matching fields of the sampler, and `--negative`, which sets the negative prompt:

```
uv run batch-comfy prompts/deer.json --workflow sdxl.json --steps 30 --cfg 6.5 --sampler euler
```

A setting you do not give is left as the workflow has it. The run prints an `overrode` line naming each field it set. A setting the workflow has no field for (a negative prompt on a workflow without one, say) is not dropped silently: a `note:` says it was left unchanged, and the manifest records both what was applied and what was skipped.

A music workflow also takes the words to sing. A prompts file can carry lyrics with each prompt; `--lyrics` gives the same words to every prompt that has none of its own.

## Options

| Option                | Meaning                                                        |
| --------------------- | -------------------------------------------------------------- |
| `prompts_file`        | a `prompts.json`, or a JSON list of prompt strings             |
| `--workflow`          | the workflow, saved in API format (required)                   |
| `--prompt`            | a prompt to render; repeatable, in place of a file             |
| `--host`              | ComfyUI's address (default `http://127.0.0.1:8188`)            |
| `--size`              | the picture's size as `WxH`                                    |
| `--seed`              | the base seed (default 0)                                      |
| `--seed-strategy`     | `fixed`, `increment` (default) or `random`                     |
| `--seed-scope`        | `image` (default), `prompt` or `batch`                         |
| `--images-per-prompt` | pictures to render for each prompt (default 1)                 |
| `--node-map`          | name nodes by id, such as `positive=6,seed=3,latent=5`         |
| `--steps`             | the sampler's steps                                            |
| `--cfg`               | the cfg scale                                                  |
| `--sampler`           | the sampler                                                    |
| `--scheduler`         | the scheduler                                                  |
| `--denoise`           | the denoise strength                                           |
| `--negative`          | the negative prompt's text                                     |
| `--lyrics`            | the words to sing, for a prompt without lyrics of its own      |
| `-o, --output`        | the folder for the files and the manifest (default `renders/`) |
| `--dry-run`           | show the plan; contact nothing, write nothing                  |
| `--force`             | write into a folder that already holds a `manifest.json`       |
| `-q, --quiet`         | no progress or summary; errors still print                     |

The command ends with exit code 0 on success, 1 when ComfyUI failed, and 2 for a bad argument, a missing or wrongly saved file, a workflow it cannot read, or an output folder that was not forced.

## What it writes

The rendered files and a `manifest.json`, straight into the output folder. No folder per run is made, so give each batch its own `-o`. A folder that already holds a `manifest.json` is refused unless you pass `--force`.

The manifest records the workflow and the settings, the nodes that were found, and one entry per file: its prompt, its seed, its size, whether it is an image, a video or audio, and where it was saved. An animated GIF or WebP counts as an image. The summary counts the files by kind, for example:

```
2 videos, 2 audio tracks from 2 prompts
```

The examples page shows the dry runs above with a sample workflow and prompts file you can try.
