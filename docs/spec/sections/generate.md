# Generate (pipeline and generate steps)

## Purpose
Pick the ComfyUI pipeline a project renders with, then queue every prompt through it and watch the
results arrive. The renders are the raw material of the gallery ([gallery](gallery.md)). A render may
be a picture, a video clip or an audio track; those are held and shown alike, but only pictures
can become frames to build with.

## Pipeline step
- Imports ComfyUI presets (workflow JSON) and picks one: this project's, the global ones, and the
  bundled starters, in one dialog (`pipeline_dialog.js`; groups `this project`, `global`).
  Choosing hands up a ref `scope:name`; the project saves it (`pipeline.json`).
- Every card wears its **kind**: image, video, audio or text (`shared/pipeline_kind.js`); a side
  panel says which node decided it and lets a wrong guess be set by hand. A card under the
  chosen one says what becomes of what it makes: every kind comes back into the project and the
  gallery, but only pictures become frames.
- `GET /generate/compat` says what a workflow needs of the server; the ComfyUI health check
  (`/comfy/health`) warns while it does not answer and renders are refused at once.
- A **describe** pipeline (vision) is a separate preset, chosen in the describe dialogs.

## Generate step
- **How card**: size (`WxH`), seed and seed strategy (`increment`, ...), seed scope, images per
  prompt (max 64), and the workflow's optional parameters (`/generate/params`, "edit optional
  parameters"; sent as `overrides` per node and widget; may be left unset). Each parameter kind
  (int, float, bool, enum, text, a plain line) is one record in `shared/param_kinds.js`: its
  field, how what was typed is sent, and whether a sweep can vary it. For a **video**
  pipeline, the clip's own knobs read from the graph (`/generate/knobs`): size (aspect and
  megapixels), length, steps; fps is shown, not set. Sizes shaped for video are offered.
- **Source image** (`generate_sources.js`) for a workflow that starts from a picture: one image for
  every prompt, or one per prompt as a filmstrip (a row per prompt, the gallery beside it, a click
  lands on the selected row; the gallery is the shared inline picker, `pickers.md`). The choices of the other mode are kept. A clip prompt written from a
  picture shows the prompt it was written from.
- **Generate with a character** (`generate_character.js`): a catalog character's description goes
  before every prompt (`prompt_prefix`), and for a picture-starting pipeline its references become the
  source pictures (a picture chosen by hand wins). The pick is the project's and remembered; the
  character is kept in the recipe so a render can be told afterwards.
- **Sweep** (`generate_sweep.js`): the same prompts and seeds over the combinations of one or two
  numeric settings (max 8 values an axis, 48 cells). Seed is not an axis; a random seed strategy is
  turned into `increment` so cells stay comparable. Each combination is an ordinary render in the
  line, tagged with its cell (`POST /renders/sweep`).
- **Bar** (`generate_bar.js`): `N prompts x M images = K renders` with a time guess from how long
  earlier renders took; the button uses the pipeline's word (`render 8 clips`) and says the one
  thing in the way when it cannot be pressed.
- **Job panel** (`shared/jobpanel.js`): every image from queued, through sampler steps, to its
  thumbnail or error, with a star; retry the failed, render *more* of a picture, stop now or after
  this image, pause / resume the line, and pause, resume or stop one prompt.

## State
- Renders run on the **server**, in a line that belongs to the project (`services/render_queue.py`,
  kept in `render_queue.json`); a worker takes them in order. A reload, a project switch or a
  server restart loses nothing: a render cut short comes back as `interrupted` with the images it
  made, the line opens paused, and *resume* continues with exactly the images still to make.
  Kinds: `queue`, `retry`, `more`, `prompts`, `items`. A request that cannot run is refused when
  asked (`RenderJobs.validate`), not in the line.
- Renders are held in `images.json`; the last recipe in `recipe.json`; the files under
  `<project>/renders/`. Each image has an id, seed, params and marks (star, tags).
- Progress is watched through the progress board (`GET /progress/{id}`, `X-Progress-Id`).

## Routes
`web/routes/`: `generate.py` (workflows, compat, import, pipeline, params, knobs, sources,
images.json, backgrounds.json, mark, delete, export*, queue, retry, more, prompts, coverage,
thumb, image), `renders.py` (list, add, sweep, get, delete, pause, resume, stop, stop one,
per-prompt actions), `comfy.py`. Contract: `apps/asset-workbench-api/schema/`.

## Code map
- `static/stages/pipeline.js`, `pipeline_dialog.js`, `generate.js`, `generate_bar.js`,
  `generate_knobs.js`, `generate_sources.js`, `generate_sweep.js`, `generate_character.js`
- `static/shared/jobpanel.js`, `imagetile.js`, `pipeline_kind.js`, `param_kinds.js`, `static/state/progress.js`
- `generate_stage.py`, `services/{render_queue,sweep,comfy_service,media_knobs,references}.py`,
  `web/render_jobs.py`; `tools/comfy-batch` runs the graph.
- Tests: `tests/make/`, `tests/e2e/make/` (`test_render_controls`, `test_generate_sweep`,
  `test_generate_character`, `test_pipeline_kind`, `test_comfy_status`).

## Decisions and open
- Run controls (stop, pause, resume) are built (f31adaa, 3e6a452) on the server-kept line.
- Base prompt on the generate page: option C, built. Video "how" card (H3 knobs): A, built.
- Sweeps built (18489e6); "more like this" sends the prompt to the prompts step instead of
  rendering at once (cbcb7a9).
- Not yet shown to a real ComfyUI everywhere: describe-from-image is built but untested on one.
