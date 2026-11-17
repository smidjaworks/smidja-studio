# Generate

Choose the ComfyUI pipeline, then render every prompt through it and watch the results come in. A render can be a picture, a video clip or an audio track. Only pictures can become frames for the frame places.

## Tabs

Each tab is its own run setup, with its own pipeline, prompts and settings. Several tabs can use the same pipeline. All tabs share one render queue, and ComfyUI renders their jobs in turn. **+ new tab** duplicates a tab, starts a blank one, starts one from a pipeline, or reopens a closed one. Double-click a tab (or *rename…* on its right-click menu) to rename it. **×** closes a tab and keeps its files and renders; it does not close the last tab, or one with renders in the line. The render step shows only its own tab's renders; another tab's waiting in the same queue are named in an **also in the line** bar, each opening its tab.

## Pipeline step

Pick a ComfyUI workflow: one of the game's, a shared one, or a bundled starter. Each is marked image, video or audio, and says whether your ComfyUI has the nodes and models it needs. Importing and managing pipelines happens in the game place's pipelines tab.

## Render step

The page is one column. What every render needs is always on screen; the rest is folded to one line that says what it is set to.

- **Always shown**: the pipeline (with **change in pipeline →**), images per prompt, size, seed (the dice picks a random one), seed strategy and seed scope. Video pipelines add size, length and steps. Music pipelines add a length cap and tiled decode, and hide the size and the seed scope, since each track gets its own seed (a music pipeline has not yet been tried on a real ComfyUI).
- **Source image**, for a workflow that starts from a picture: one picture for all prompts, or one per prompt. It can be a render, a picture from the assets, or a file dropped or pasted. A picture the render still needs is marked in amber.
- **Picture to edit and references**: an edit pipeline that can take several pictures (Qwen-Image 2.1 edit) asks only for the *picture to edit*. **+ add a reference picture** adds a *reference* beside it, named by its place in the prompt (*image 2*); **take out** removes it again. Without a reference the render uses only the picture to edit. Leaving the reference out has not yet been tried on a real ComfyUI.
- **Character**: a catalog character's description goes before every prompt, and its references become the source pictures (the picture to edit, never a reference slot).
- **Folded below**: each line turns blue when it is not at its default. Pin a fold to keep it open; which folds are open and pinned is remembered.
  - **Palette** (image only, off by default): up to 16 colours, sent in the prompt, as a swatch picture, and/or snapped onto the result after rendering. The original is kept beside a snapped picture. How far a model follows the colours in the prompt or as a picture has not yet been tried on a real ComfyUI; the snap is exact. Its **saved palettes** menu fills the colours from a palette kept for every game, saves the colours shown as one (**save these colours…**), or imports a `.json` that extract-palette wrote (**import palette…**).
  - **Sweep**: render the same prompts and seeds over one or two numeric settings (up to 48 combinations) to compare them.
  - **Optional parameters**: the workflow's own steps, cfg, sampler and negative prompt. Only the ones you change are sent.

The bar shows how many renders the run makes and how long it should take. When something is in the way, it says what in an amber pill; press the pill to go to it.

A **?** after a setting says in a sentence or two what it does, and **read more in the guide →** opens this guide beside the page, at its section below.

### Seeds

#### Seed strategy

> help: How the seed changes from one image to the next: increment adds one, fixed keeps it, random draws a new one.

Each starts from the seed above. With **increment** the run can be rendered again exactly; with **fixed** only the words change the picture; **random** is still reproducible from the seed above.

#### Seed scope

> help: How often the seed changes: for every image, once for each prompt, or once for the whole run.

**image** gives every image its own; **prompt** gives each prompt one, so its images differ only where the pipeline makes several at once; **batch** gives the whole run one seed, so every prompt starts from the same noise. A music pipeline has none: each track gets its own seed.

### Palette

A palette is a short list of colours a render should keep to. Turn it on, add colours by hand, take them from a picture (**from an image**) or a saved palette, then choose where they go. Any of the three can be on together.

#### Write it into the prompt

> help: Adds the colours to the end of every prompt as words. It works with every pipeline; a model may follow it loosely.

The words read *colour palette: grey (#808080), …*.

#### Send it as a picture

> help: Sends a strip of the colours as the picture the pipeline reads. Only a pipeline with a source picture titled “palette” takes it.

With any other pipeline the tick is off and says so. A pipeline that takes it cannot render until the palette is on, has colours, and this is ticked.

#### Snap the results to the palette

> help: After the render, every pixel moves to its nearest palette colour: exact colours, at the cost of smooth shading. The render as it was is kept beside it.

## While it runs

Each image shows its progress, then its thumbnail or error. You can star results, retry failed ones, stop now or after the current image, and pause or resume the queue or a single prompt. In the assets, **more like this** puts a picture's prompt back in the prompts step, to render again from there; when the tab's pipeline takes a picture, the picture goes along as the row's source.
