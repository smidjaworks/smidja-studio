# Generate

Choose the ComfyUI pipeline, then render every prompt through it and watch the results come in. A render can be a picture, a video clip or an audio track. Only pictures can become frames for the build steps.

## Tabs

Each tab is its own run setup, with its own pipeline, prompts and settings. Several tabs can use the same pipeline. All tabs share one render queue, and ComfyUI renders their jobs in turn. **+ new tab** duplicates a tab, starts a blank one, or starts one from a pipeline. Closing a tab keeps its files and renders.

## Pipeline step

Pick a ComfyUI workflow: one of the game's, a shared one, or a bundled starter. Each is marked image, video or audio, and says whether your ComfyUI has the nodes and models it needs. Importing and managing pipelines happens in the game place's pipelines tab.

## Render step

- **How**: size, seed and seed strategy, images per prompt, and the workflow's optional parameters. Video pipelines add size, length and steps. Music pipelines add a length cap and tiled decode.
- **Source image**, for a workflow that starts from a picture: one picture for all prompts, or one per prompt. It can be a render, a library picture, or a file dropped or pasted.
- **Character**: a catalog character's description goes before every prompt, and its references become the source pictures.
- **Palette** (image only, off by default): up to 16 colours, sent in the prompt, as a swatch picture, and/or snapped onto the result after rendering. The original is kept beside a snapped picture.
- **Sweep**: render the same prompts and seeds over one or two numeric settings (up to 48 combinations) to compare them.

The bar shows how many renders the run makes and how long it should take.

## While it runs

Each image shows its progress, then its thumbnail or error. You can star results, retry failed ones, render more like one, stop now or after the current image, and pause or resume the queue or a single prompt.
