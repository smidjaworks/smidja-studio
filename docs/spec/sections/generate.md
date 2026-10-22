# Generate

## Purpose
With the pipeline already chosen, set the render knobs, queue every prompt through ComfyUI,
and watch the images arrive. Results go on to the gallery, where each is kept or discarded.

## What the person sees
- Render bar (`generate_bar.js`), knobs (`generate_knobs.js`, which follow the pipeline kind:
  image, video, audio, text), source pickers for edit/video pipelines (`generate_sources.js`),
  a sweep (`generate_sweep.js`), and the character bar (`generate_character.js`).
- Job panel with progress and results, a lightbox, star and tag marks.
- The pipeline step before it imports ComfyUI presets and picks one; the chosen one shows its
  kind and what becomes of what it makes (only pictures become frames to build with).
- The gallery step after it: keep, star and tag, filter by look, compare, sweeps.

## State
Render jobs run on the server (`web/render_jobs.py`, `services/render_queue.py`) and survive
reload, project switch and restart. Optional generate params may be left unset. The base
prompt sits on the generate page.

## Routes
`apps/asset-workbench/src/asset_workbench/web/routes/`: `generate.py`, `renders.py`,
`comfy.py`, `gallery.py`, `looks.py`, `progress.py`, `events.py`. Contract:
`apps/asset-workbench-api/schema/`.

## Code map
- `static/stages/generate*.js`, `pipeline.js`, `pipeline_dialog.js`, `gallery*.js`
- `static/shared/jobpanel.js`, `static/state/progress.js`
- `generate_stage.py`, `services/comfy_service.py`, `services/sweep.py`, `services/looks.py`
- comfy-batch is the tool underneath (`tools/comfy-batch`)

## Decisions and open
- Base prompt on the generate page: option C, built.
- Video "how" card: H3 knobs in generate (A), built.
- Run controls (stop, pause, resume): designed, nothing picked.
- Generate-with-character: open (the character canvas built everything else).
