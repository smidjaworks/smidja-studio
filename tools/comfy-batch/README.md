# comfy-batch

Render a batch of prompts through a running [ComfyUI](https://github.com/comfyanonymous/ComfyUI)
and collect what it makes (images, and video clips and audio tracks too), with a
manifest tying each file back to its prompt and seed. Hand it a workflow you saved from ComfyUI and a list of prompts — a
`prompts.json` from [`prompt-forge`](../prompt-forge), or your own — and it queues
each one, waits for it, and saves the results.

It finds where to inject the prompt on its own: it traces
the sampler's *positive* wire to the right text encoder, locates the seed widget,
and finds the latent-size node, so you do not hand-edit JSON. Unusual graphs can
pin any node by hand.

## Setup

```powershell
cd comfy-batch
uv sync
```

You also need ComfyUI running (`python main.py` in its own checkout, by default on
`http://127.0.0.1:8188`) with the models your workflow references. comfy-batch
talks to it over its HTTP + websocket API; for a localhost server the corporate
proxy is bypassed automatically. It closes each connection itself rather than
asking ComfyUI to (`Connection: close`): an antivirus that filters loopback HTTP
otherwise cuts the end off a big answer such as `/object_info`.

A hosted ComfyUI works as well, with a key: see [Comfy Cloud](#comfy-cloud).

## Usage

Save your workflow from ComfyUI, with the plain **Save** or with **Save (API Format)**
([which one](#either-save)). Then:

```powershell
# render every prompt in a prompts.json through one workflow
uv run batch-comfy prompts/deer.json --workflow flux.json

# four images per prompt at a set size
uv run batch-comfy prompts/deer.json --workflow sdxl.json --size 768x768 --images-per-prompt 4

# a couple of prompts inline, no file
uv run batch-comfy --workflow flux.json --prompt "a red potion" --prompt "a blue potion"

# override the workflow's saved steps, cfg, sampler and negative prompt
uv run batch-comfy prompts/deer.json --workflow sdxl.json --steps 30 --cfg 6.5 --sampler euler

# see the plan without touching ComfyUI
uv run batch-comfy prompts/deer.json --workflow flux.json --dry-run
```

See [examples/README.md](examples/README.md) for a worked run and its output.

## Either save

**Save (API Format)** writes the graph ComfyUI runs, and it is used as it is. The plain **Save**
writes the canvas, which is made into that graph (`comfy_batch/convert.py`) as ComfyUI's own page
does when it queues: subgraphs are opened (a node inside is `<instance>:<id>`), reroutes and
bypassed nodes passed through, muted nodes and notes left out, a primitive's value written into
every input it feeds.

The plain save is the better one to hand over: it still says which inputs share one value and what
the author called it (*Song Duration*, *ABC_planning*), which the API export loses. That is kept in
each node's `_meta.shared`, which ComfyUI does not read.

A graph can say itself where its prompt and lyrics go: `with_takes(graph, {"prompt": "94.tags"})`
writes that into the node's `_meta.takes`, and `auto_map` follows it as it does a pin. `text_inputs`
lists the inputs to choose from.

A save by an older ComfyUI (before about September 2026) lists its values without their names. The
command refuses it, naming the nodes; a library caller may hand `load_workflow` ComfyUI's node info
(`ComfyClient.object_info()`) to read it. A choice that brings settings of its own (*Resize
Image/Mask*'s type, *Save Video*'s format) is followed by those of the option saved, named
`<choice>.<setting>`; a required setting a node was given since the save gets its default, as
ComfyUI's page would show it. Values are named only where that is certain. A node that saves values
of its own beside its inputs' (a LoRA list drawn by a custom node), or whose choice no longer has
the option saved, raises `Unreadable`, which names the node.

A node only ComfyUI's page can resolve is refused by name too: Set/Get nodes, the *Anything
Everywhere* family, the old group nodes. Its helpers that change nothing in the render (rgthree's
labels, group switches, bookmarks) are left out, and refused only when a node that runs is wired
from one, as from rgthree's reroute. Use **Save (API Format)** for all of these.

## How it maps a workflow

An API-format workflow is a flat map of node id to `{class_type, inputs}`, where an
input is a literal or a link `[source_id, index]`. comfy-batch:

- **finds the sampler** — a `KSampler` and friends; when there are several, the one
  whose output reaches a `SaveImage`.
- **finds the positive prompt node** by following the sampler's `positive` link back
  through any conditioning nodes to the encoder that owns the `text` widget. This is
  wiring, not string-matching, so it tells positive from negative even though both
  are `CLIPTextEncode`. A custom sampler (`SamplerCustomAdvanced`) has no `positive`
  input, so its guider is followed instead (`BasicGuider.conditioning`,
  `CFGGuider.positive`). The prompt may sit in a `prompt` widget rather than `text`, as on
  MiniMax H3's `MiniMaxH3ImageToVideo`, or in `caption`, as on MiniMax Music 3's
  `MiniMaxMusic3TextEncode`; the manifest's `auto_map.positive_widget` says which.
  When none of those is on the wire, names some models' encoders use are looked for (`tags`,
  ACE-Step's; `style`, YuE2's; `description`, `instruction`), and a text that is wired in from a
  node that only holds words is set on that node.
- **finds the lyrics** of a music model: the nearest `lyrics` input on the same wire, each
  prompt's lyrics go there (`auto_map.lyrics_widget`, and `lyrics_node` when it is not the
  prompt's node).
  A negative made by zeroing the positive (`ConditioningZeroOut`) is no negative to set.
- **finds the seed** on the sampler (`seed`, or `noise_seed`), following a link out
  to an external seed node if there is one. A custom sampler's seed is on its noise node
  (`RandomNoise`), and when that is wired from a seed node (`SeedNode`), it is set there.
- **finds the latent size** by tracing `latent_image` back to an `EmptyLatentImage`.
  An img2img graph (the latent comes from a `VAEEncode`) has no size to set, and nor
  does one whose width and height are wired from another node (a resolution selector).
  `--size` is then left out with a `note:`: the manifest lists `size` under
  `overrides_skipped` and each entry's `width` and `height` are null.
- **finds the render knobs** on the sampler; for a custom sampler, on the nodes wired into
  it, `KSamplerSelect` (`sampler_name`) and `BasicScheduler` (`steps`, `scheduler`,
  `denoise`).

When a graph is exotic, pin nodes yourself and your choice wins:

```powershell
uv run batch-comfy prompts/deer.json --workflow custom.json --node-map positive=6,seed=3,latent=5
```

A text may be pinned to one input of its node, `<id>.<input>`, which is how a prompt under a name
comfy-batch does not know is reached: `--node-map positive=94.tags,lyrics=94.lyrics`. A pin that
names nothing to set is refused.

**One value in several inputs is set in all of them.** ACE-Step's seed stands on its sampler and on
its encoder, a song's length on the latent and on the encoder. A plain save says which inputs
belong together; in an API export only a seed, and a length in seconds, with the same saved value
on nodes feeding the same sampler are taken as one. An override of one of them sets the others too,
unless they are asked for by themselves.

## Seeds

`--seed` sets the base. `--seed-strategy` is `fixed`, `increment` (default), or
`random`. `--seed-scope` decides how often it changes: `image` (a fresh seed per
image, the default), `prompt` (one per prompt, so its images vary only by any batch
node), or `batch` (one seed for the whole run). A `random` run is reproducible from
its base seed, which the manifest records.

## Render knobs

A workflow renders with whatever values it was saved with. To override them for a
whole batch without editing the JSON:

- `--steps`, `--cfg`, `--sampler`, `--scheduler`, `--denoise` patch the matching
  widgets on the mapped sampler node.
- `--negative` patches the negative prompt node's text, in the widget its node keeps it in
  (`auto_map.negative_widget`: `prompt` on Qwen-Image's edit encoders).

A music workflow also takes the words to sing. A prompts file item carries them as
`{"prompt": "...", "lyrics": "[verse]\n..."}`; `--lyrics` gives them to every prompt
that has none of its own. Each entry in the manifest records the lyrics it was sung with.

Each is left alone when not given. A knob the mapped sampler has no widget for —
`--denoise` on a `KSamplerAdvanced`, say, or `--negative` on a graph with no
negative node — is reported in a `note:` and left unchanged, never silently
dropped; the manifest records both what was applied and what was skipped. When the
wrong node is being mapped, pin it with `--node-map` and the override follows.

## Options

| Option                | Meaning                                                          |
| --------------------- | ---------------------------------------------------------------- |
| `prompts_file`        | a `prompts.json`, or a JSON list of prompt strings               |
| `--workflow`          | a workflow saved from ComfyUI, either way (required)             |
| `--prompt`            | a prompt to render; repeatable, instead of a file                |
| `--host`              | ComfyUI address (default: `http://127.0.0.1:8188`)               |
| `--api-key`           | key for a hosted ComfyUI (default: `COMFY_API_KEY`, else none)   |
| `--size`              | latent size as `WxH`                                             |
| `--seed`              | base seed (default: 0)                                           |
| `--seed-strategy`     | `fixed`, `increment` (default), or `random`                      |
| `--seed-scope`        | `image` (default), `prompt`, or `batch`                          |
| `--images-per-prompt` | images to render per prompt (default: 1)                         |
| `--node-map`          | pin nodes, e.g. `positive=6,seed=3,latent=5`, `positive=94.tags` |
| `--steps`             | override sampler steps                                           |
| `--cfg`               | override the cfg scale                                           |
| `--sampler`           | override the sampler (`sampler_name`)                            |
| `--scheduler`         | override the scheduler                                           |
| `--denoise`           | override the denoise strength                                    |
| `--negative`          | override the negative prompt text                                |
| `--lyrics`            | the words to sing, for a prompt without lyrics of its own        |
| `-o`, `--output`      | folder for the images and manifest (default: `renders/`)         |
| `--dry-run`           | report what it would queue without contacting ComfyUI or writing |
| `--force`             | write into a folder that has a manifest; deletes nothing         |
| `-q`, `--quiet`       | suppress progress and the summary                                |

Exit codes: `2` for a bad argument, a missing/wrong-format file, an unmappable
workflow, or refusing to overwrite; `1` when ComfyUI failed; `0` on success.

## Comfy Cloud

`--host https://cloud.comfy.org` renders on Comfy Cloud, the hosted ComfyUI, instead of one of
your own. It asks for an API key (made at `platform.comfy.org`, under your profile's API keys;
its API is for paid plans), given with `--api-key` or, better, in the `COMFY_API_KEY`
environment variable, which keeps it out of the shell's history:

```powershell
$env:COMFY_API_KEY = "<your key>"
uv run batch-comfy prompts/deer.json --workflow flux.json --host https://cloud.comfy.org
```

The key is sent with every request to the host, as the `X-API-Key` header, and to nothing else:
not to the file store the cloud hands its outputs out from, and never to stderr or the
manifest (`settings.host` is there, as before). A key the host will not take ends the run with
`error: Comfy Cloud refused the API key` and exit code `1`; no key at all, with `asks for an
API key`. With no key, nothing is sent that was not sent before, so a ComfyUI of your own
behaves exactly as it did. A host of your own that asks for the same header (a proxy in front
of ComfyUI) is sent it too.

The workflow is the same API-format graph. It has to use nodes and models the cloud has: it
does not take your own model files, and a node it lacks is refused as a ComfyUI of your own
refuses it. What the cloud does differently is kept in `comfy_batch/cloud.py`, read from its
published API reference (which calls that API experimental, so it may move):

| A ComfyUI of your own                     | Comfy Cloud                                                               |
| ----------------------------------------- | ------------------------------------------------------------------------- |
| `/prompt`, `/queue`, `/view`, ...         | the same routes under `/api`                                              |
| no key                                    | `X-API-Key` on every request; the websocket takes it as `token`           |
| `POST /prompt` with a `client_id`         | the graph alone, and the key again in `extra_data` for partner nodes      |
| `/history/{id}` says how a prompt ended   | `/api/jobs/{id}`: a status word, and `outputs` once it is over            |
| `/view` answers with the file             | a redirect to a signed address at its file store, fetched without the key |
| `/system_stats` says ComfyUI is up        | it answers anybody, so the key is tried on `/api/user` first              |
| `POST /interrupt` with the prompt's id    | no body: it stops what the account is running                             |
| the socket ends a prompt with `executing` | `execution_success`, and then its job record is asked until it agrees     |

Not enough credits (402) and no active subscription (429) are said in those words. A wait that
cannot listen on the websocket asks for the job's record every 2 s (a ComfyUI of your own is
asked every half second).

## Output

A folder of the rendered files plus `manifest.json`, recording the workflow and
settings, the detected node map, and one entry per file (prompt, seed, size, the
ComfyUI prompt id and filename, what it is, and where it was saved).

A file is collected from wherever its node reports it: `images` (SaveImage, and
ComfyUI's own SaveVideo), `gifs` (Video Helper Suite's VHS_VideoCombine, whatever
format it writes), `audio` (SaveAudio) and `video` / `videos` (some custom nodes).
Each entry's `media` says `image`, `video` or `audio`, from the file's extension; an
animated GIF or WebP stays `image`, since it is shown like one. The key stays
`images` for all of them, so an older reader keeps working. The summary counts them
by kind:

```
2 videos, 2 audio tracks from 2 prompts
```

```json
{
  "source": { "workflow": "flux.json", "prompts_file": "../prompts/deer.json", "prompt_count": 8 },
  "settings": { "host": "http://127.0.0.1:8188", "seed_strategy": "increment",
                "seed_scope": "image", "base_seed": 0, "images_per_prompt": 1,
                "size": null, "node_map_overrides": {},
                "overrides": { "3": { "steps": 30 } }, "overrides_skipped": [] },
  "auto_map": { "sampler": "3", "positive": "6", "positive_widget": "text", "negative": "7",
                "negative_widget": "text", "seed_node": "3", "seed_widget": "seed", "latent": "5" },
  "count": 8,
  "images": [
    { "index": 0, "prompt_index": 0, "prompt": "A 2D pixel art sprite of a fawn ...",
      "seed": 0, "width": null, "height": null, "prompt_id": "…",
      "node_id": "9", "filename": "ComfyUI_00001_.png", "subfolder": "", "type": "output",
      "media": "image", "saved_as": "renders/prompt-000_0.png", "queued_at": "…", "completed_at": "…" }
  ]
}
```

Ctrl+C stops the run: ComfyUI is told to drop the generation it is on, the manifest of what was
saved is written (`stopped` set, so the next run into the folder still needs `--force`), and the
command ends with exit code 130.

With `--force` a file of the same name is written over and nothing is deleted, since a render costs
time to make. When renders of an earlier run are still in the folder, a note says how many.

`prompts_file` is `/`-separated and seen from the manifest's own folder (absolute only on
another drive); `saved_as` is the file's path as written, `/`-separated. The manifest is
written with LF line ends on every system.

A `--dry-run` returns the same shape with the auto-map and each planned generation
(`would_queue: true`, prompt, seed, size), and writes nothing.

## As a library

```python
from comfy_batch import ComfyClient, auto_map, load_workflow, run_batch

graph = load_workflow("flux.json")
client = ComfyClient("http://127.0.0.1:8188")
manifest = run_batch(graph=graph, prompts=["a red fox", "a blue fox"], client=client)
```

Any object with `queue`, `await_prompt`, and `fetch_image` can stand in for
`ComfyClient`, which is how the tests run without a server. `fetch_image` downloads
any output file, whatever its media. `collect_outputs(history_entry)` lists what a
finished job saved, each with its `media`, and `media_of(filename)` is the rule it
uses. `run_batch(...,
dry_run=True)` plans the batch without one.

To watch a batch, pass `on_event`: it hears each generation queue, reach ComfyUI
(`submitted`), start a node (`class_type` of the node ComfyUI is running), advance a
sampler step, lose ComfyUI and find it again (`reach`), finish (with the files it saved), fail, or be `aborted` or `skipped`,
each tagged with its prompt and image index.
`continue_on_error=True` records a failed generation under `failures` and carries
on instead of losing the images after it (a failure before anything has succeeded
is still raised, since that is nearly always the setup). A failure that is raised still
leaves `manifest.json` for the images saved before it, with the error under `failed`, so the
next run into the folder is refused without `--force`. A ComfyUI that stops answering
(including while an image is uploaded, or for 10 minutes while an output is fetched) is `Unreachable`. `should_stop` is asked
before each generation and a True ends the batch early with `stopped` set.

`param_fields(graph, node_map, object_info)` lists the sampler's knobs and the negative prompt, and
`other_params(...)` every other value the graph holds: first what the workflow's author put
forward, then the rest node by node, each with its kind, choices, range and saved value, and the
inputs set along with it (`also`). Any of them goes back in through `run_batch(overrides=...)`.

`gate(prompt_index)` is the finer control: asked before each generation, it answers
`"go"`, `"hold"` (leave this prompt for later; the batch goes on with the others and
waits, asking again, if only held ones are left), `"skip"` (drop this generation,
reported as a `skipped` event and counted under `skipped` in the manifest) or `"stop"`.
`client.interrupt(prompt_id)` stops one ComfyUI prompt: it is interrupted if it is the
one running and taken off ComfyUI's queue if it is pending, and a prompt another client
is running is never touched, since `/interrupt` alone stops whatever runs. The wait for
that prompt then raises `Interrupted` (a `ComfyError`), which `run_batch` records as an
`aborted` event and an `aborted` count, not a failure. A `submitted` event carries each
generation's `prompt_id` once ComfyUI has it, for a caller that wants to interrupt it.
The CLI uses none of these and behaves as before.

While it waits on a prompt, the client asks ComfyUI every few seconds where that prompt is
(its history, then its queue), so a wait never outlives the prompt:

| what happened                                        | the wait raises                     |
| ---------------------------------------------------- | ----------------------------------- |
| stopped by `interrupt`, or cancelled in ComfyUI's UI | `Interrupted` (an `aborted` event)  |
| failed in ComfyUI                                    | `ComfyError("generation failed …")` |
| removed from ComfyUI's queue, or ComfyUI restarted   | `Gone`                              |
| ComfyUI did not answer for 10 min (crashed, closed)  | `Unreachable`                       |
| no sign of the prompt for the client's `timeout`     | `TimeoutError`                      |

All but the last are `ComfyError`s. The `timeout` counts time without a sign of the prompt
(a message about it, or its place in the queue), so a long job still running is not cut
off. `run_batch` records a `Gone` as one failed generation, like any other, but re-raises
`Unreachable` even with `continue_on_error`: every generation after it would fail the same way.
A dropped connection is not the end of a wait: while ComfyUI does not answer (a network that
went, a ComfyUI being restarted), the client keeps asking, for up to 10 minutes, and opens a new
websocket once it answers again. The prompt is then found by its id: picked up if it finished
meanwhile, `Gone` if ComfyUI forgot it (a restart), `Interrupted` if it was stopped meanwhile
(`interrupt` on a ComfyUI that does not answer marks it stopped and raises `Unreachable`).
`await_prompt(..., on_reach=...)` hears ComfyUI stop answering (`False`) and answer again (`True`);
`run_batch` passes it on as a `reach` event (`reachable`). Once the prompt is done, its history
entry is asked for with the same patience, and so is downloading what it made (`fetch_image`), so a
dropped connection does not lose a finished render. While it asks, a server error (5xx) or an
answer cut off mid-way counts as ComfyUI not answering, not as a failed prompt; a queue that
times out or is reset is `Unreachable`. A failure `run_batch` records keeps the `prompt_id`
ComfyUI gave it, when it gave one, so a caller can pick up what it made after all.
`client.has_prompt(prompt_id)` says whether a prompt can still be waited on (queued, running, or
finished with outputs), for a caller that queued it before a restart of its own. When Windows has no socket left to give
(WinError 10055), the error says that instead of *No buffer space available*.

`client.system_stats(timeout=3)` asks ComfyUI's `/system_stats` (its version and
devices) with a timeout of its own, so a caller can check that ComfyUI is up in seconds
instead of the client's generation-long wait; an unreachable or wrong host raises
`ComfyError("could not reach ComfyUI at …")`.

`ComfyClient(host, api_key="…")` sends the key with every request. A host that will not take
it raises `Refused` (a `ComfyError`; `keyed` is false when no key was sent and one is asked
for), from whichever call met it: the health check, a queue, an upload, a wait or a download.
The client is Comfy Cloud's when its host is `cloud.comfy.org` (`client.cloud`; `cloud=True`
says so for another address), and then speaks the dialect in [Comfy Cloud](#comfy-cloud);
`history`, `await_prompt` and `collect_outputs` answer the same shapes either way.

A workflow that starts from a picture (an img2img graph with a `LoadImage` node) needs
that picture to be in ComfyUI's input folder. `find_source_images(graph)` lists the
`LoadImage` nodes (`node`, `label`, the file saved in the workflow);
`client.upload_image(bytes, "name.png")` puts an image there and returns the name ComfyUI
gave it; passing `overrides={node: {"image": name}}` to `run_batch` points the node at it
for the whole batch, and `prompt_overrides=[...]` (one map per prompt) gives each prompt its own.
The command line renders such a workflow with the file it was saved with.

Each source also says what it is to the graph, read from the wires: an encoder that takes
pictures through an autogrow input (Qwen-Image 2.1 edit's `images.image_1`, `images.image_2`, …)
works on the one in its first slot, `role: "edit"`, and reads the later ones as references,
`role: "reference"`; `position` is the N of its `image_N` slot. A graph with no such input says
`None` for both. A reference can be left out: `drop_nodes(graph, ["475"])` returns a copy
without that `LoadImage` and without every input wired from it, so the encoder simply has one
picture fewer.

Some workflows rewrite the prompt with an LLM before the sampler sees it (ComfyUI's Qwen-Image
2.1 edit template: `TextGenerate` behind an if/else switch whose other branch is a literal
text). The prompt is then mapped into the enhancer. `find_prompt_enhancer(graph, node_map)`
finds that switch and answers `{node, widget, bypass, text}`; to skip the enhancer, pass
`overrides={node: {"switch": bypass, text: prompt}}`, which sends the prompt straight on.

To read what the enhancer would write, without rendering, `write_prompt(client, graph, "make the
dress blue", images={"470": uploaded_name})` runs only that part of the graph
(`enhancer_graph(graph)`: the enhancer, what feeds it and a `PreviewAny`) and returns the prompt as
plain words. It asks with the node's `thinking` off and room for one prompt, which takes seconds. About
one answer in three of Qwen's enhancer is then no prompt (it describes the picture, babbles, or
never closes its JSON), so such a one is asked again with the next `seed`, up to five times, and after
that with thinking on and all the room the graph gives. It answers in JSON whose keys differ from
one answer to the next, with a stray `</think>` now and then; `written_text(raw)` takes those off.

A workflow can also *read* a picture instead of drawing one: `LoadImage -> TextGenerate
(a vision-language model such as Qwen3-VL) -> PreviewAny`. It has no sampler or image
output, so `run_batch` does not apply; `describe_image(client, graph, image_bytes,
"fox.png", "list the palette")` uploads the picture, sets the question and the sampling
(`sampling_mode.seed`, `sampling_mode.temperature`, `max_length`, only where the node has
them), runs it and returns the text, which ComfyUI reports as `outputs[node]["text"]`
(`collect_text(entry)` reads it). `patch_describe` does the patching alone, and
`describe_workflow_ok(graph)` says why a graph cannot do this.

## Tests

```powershell
uv run pytest
```

Offline: a stdlib HTTP stub stands in for ComfyUI (the websocket wait falls back to
polling it), a second one for Comfy Cloud and its file store (`tests/test_cloud.py`), a fake
client covers the batch orchestration, and the workflow graphs are built in code — no real
ComfyUI, cloud or network is needed.
