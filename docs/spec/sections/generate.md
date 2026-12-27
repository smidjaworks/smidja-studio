# Generate (pipeline and render steps)

The steps of the rail's *generate* place; the render step's id is still `generate` (the stepper and the
address name it "render", see [shell](shell.md)).

## Purpose
Pick the ComfyUI pipeline a project renders with, then queue every prompt through it and watch the
results arrive. The renders wait for review in the assets ([assets](assets.md)); the *this run*
heading's **review N →** opens the review of just that run's renders, by the render line's jobs
that made it (`last_run.jobs`: the first and each retry or *more like this* folded in), while N of
them waits; with none waiting it is *review in assets →*, the tab's. A render may
be a picture, a video clip or an audio track; those are held and shown alike; pictures and clips
can become frames to build with (a clip one at a time, through the pick dialog), a track cannot.

## Tabs
Several run setups side by side (canvas 2026-10-24, https://claude.ai/artifact/JoywvvxhS2S3ui4DQDNCey,
A + D + F + G): a strip over the stepper (`stages/generate_tabs.tsx` on the shared `ui/tab_strip.tsx`), one tab
per setup, shown on every generate step.
- A **tab** holds its own name, pipeline, prompts, last recipe and How-card knobs. The pipeline,
  prompts and render steps are the active tab's; its renders are reviewed in the assets (`tab:` a
  filter there, see [assets](assets.md)). Several tabs may share a pipeline: a tab is a run setup, not a pipeline.
  It is named `tab <id>` until renamed (a duplicate `<name> copy`; at most 40 characters), by a
  double-click or the right-click menu's *rename…* (`NameDialog`); its pipeline's model and task
  (`flux · text to image`, *no pipeline yet* before one) is its second word. Underlined in its
  kind's colour, with its prompt count, or a ring and `done/total` while its render runs, or *waiting*.
- **+ new tab ▾**: *duplicate* this one (pipeline, how, prompts), *blank* (opens on the pipeline
  step, whose dialog asks at once), the pipelines the open tabs use and then a few others (opens on
  prompts), *every pipeline…* (the pipeline dialog), and *reopen* one of the 8 closed last. × (or the right-click
  menu's *close*) closes a tab (not the last, not one with renders in the line); its files and
  renders stay. The strip's end says how many renders are in the line.
- Every tab's renders share the project's one line: ComfyUI renders them in turn. The render step
  shows only its own tab's job and waiting renders; another tab's are named in an **also in the
  line** bar, each opening its tab.
- **Knobs** are remembered per tab: the first tab's under `generate.<name>` as before, another's
  under `generate.t<id>.<name>`; a tab that never chose one starts on the first tab's. Duplicating
  copies them.

## Pipeline step
- Picks one ComfyUI preset (workflow JSON): this game's, everywhere's, or a bundled starter, in one
  lean list (`pipeline_dialog.tsx`, canvas 2026-10-24 C): the one in use first, then the rest
  grouped by kind (image, video, audio), with a filter over name, model, kind and where it is
  kept. A row is titled by its model and task (the server's `title`, read from the loader's file
  name: `qwen image 2.1 · image to image`; the file name when no loader names one) over its file
  name, what it needs and whether ComfyUI can run it (its nodes and the files it names, as the
  [game place](game.md)'s pipelines tab checks them); where it is kept is a badge. Text
  pipelines are left out (see describe below). Choosing hands up a
  ref `scope:name`; the game saves it (`pipeline.json`). Importing, copying between this game and
  everywhere, setting a kind by hand and removing are the [game place](game.md)'s pipelines tab;
  the dialog's *manage pipelines…* goes there (canvas 2026-10-24, 4A). It is a chooser (880, one
  height; dialogs, one set, 2026-12-19): *manage pipelines…* beside the filter, the foot the
  pipeline picked, cancel and *use this pipeline*.
- Every pipeline wears its **kind**: image, video, audio or text (`shared/pipeline_kind.tsx`); the
  pipeline step's card says which node decided it. A card under the
  chosen one says what becomes of what it makes: every kind comes back into the project and the
  gallery, but only pictures become frames. A music graph's card says it takes a caption +
  lyrics, its length cap and its decode (tiled or in one go), read by `read_shape`.
- `GET /generate/compat` says, by ref, which nodes (`missing`) and which choices (`values`, such
  as a model not in its folder) a workflow needs that the server lacks; the ComfyUI health check
  (`/comfy/health`) warns while it does not answer and renders are refused at once: the render
  bar's `ComfyNotice` says so (the bar shows no state pill meanwhile) and its button is off until
  ComfyUI answers (every surface that renders, [shell](shell.md)). ComfyUI's
  node info (`/object_info`, behind compat, `/generate/params` and `/generate/knobs`) is asked
  through `ComfyService.object_info`, one ask at a time and shared by whoever waited for it;
  while it is being answered the health check keeps its last answer, since ComfyUI builds it
  on its one event loop and a check sent then would time out and call a busy ComfyUI offline.
  comfy-batch's client never asks ComfyUI to close the connection (`_ClientClosesConnection`):
  on a machine whose antivirus filters loopback HTTP the node info's tail (some 2 MB) was lost
  when it did, and the optional parameters said *ComfyUI offline* about a running one.
- A **describe** pipeline (vision) is a separate preset, chosen in the describe dialogs. The one a
  describe was asked to use is saved as the `describe_workflow` setting, so every later describe
  (the dialogs, likeness, describe-from-image) starts from it; settings has no field of its own.

## Generate step
- **One column** (canvas 2026-10-31, D3 A2): what a render always needs is always on screen, in
  one card (*what and how to render*), and everything else folds to a one-line summary under it.
  The card, top to bottom: the **pipeline line** (its name, kind badge and *change in pipeline →*,
  to the pipeline step), the character bar, the **picture slots** (below), a video's or a track's
  own knobs, and one row of **images per prompt, size, seed** (the dice picks a random one),
  **seed strategy** and **seed scope**. Seed strategy and scope are never folded away (the user
  asked for that). Each has a ? after its caption (`HelpTip`, design canvas 2026-11-16, TA): what
  it does in a sentence, and *read more in the guide →* to its section of the docs page
  (`app-generate`, *Seed strategy*, *Seed scope*) in the guide drawer ([shell](shell.md)). Under the card, three `FoldSection`s: **palette** (*off*, or the colour count
  and where they go), **sweep** (*off*, or what varies: `cfg 3, 5, 7 × steps 20, 30`) and
  **optional parameters** (*the workflow's saved values*, or *N changed*). A fold whose line is
  not its default wears `--accent-info`. Each has a pin; a pinned fold stays open (its head does
  not fold it). Which are open and pinned is the person's, for every project (the global pref
  `generate.folds`, as edit keeps `edit.docks`).
- **Background** (canvas 2026-12-23): the last knob of the row, for an image pipeline only
  (`BackdropField`, `shared/backdrop_field.tsx`; `features/make/backdrop.py`): *magenta*, *green*, *white*, a
  colour of one's own, or *leave it to the prompt*. It starts at the setting `render_backdrop` ([shell](shell.md),
  *your default* in the list) and a choice is the tab's (pref `backdrop`; choosing the default follows it again).
  It is an argument, `backdrop`: `none`, `magenta`, `green`, `white` or `#rrggbb`, in every body that asks for
  pictures (`/generate/queue`, a line's `prompts`, `items` and `edit`, `/generate/written-prompt`); left out, nothing
  is asked, so a render from before it is made again as it was. The words (`backdrop.clause`) are added as the
  prompt is sent, never to the prompt that is kept. A prompt that says *background* or *backdrop* itself wins and
  gets nothing added: the control is off when every prompt does, and says how many when some do. What holds, first
  to last: the prompt's own, the choice, what the kind of work starts from, the setting. The render keeps it in
  `made_with.backdrop`, so again, retry, more like this and a resumed render ask the same. A palette's snap keeps the
  colour among those it moves pixels to, and *from an image* leaves it out of the colours it finds.
- **Where the prompt goes** (`shared/pipeline_takes.tsx`, on the pipeline step's card; not for a
  starter or a text pipeline): the input of the graph that takes the prompt and, for music, the one
  that takes the lyrics, each found by comfy-batch or said by hand. `GET /generate/workflows/takes`
  answers both and every input that holds words; `PUT` says one, null finds it again. It is kept in
  `<preset>.json.takes` beside the preset, as a kind set by hand is, and `pipeline_takes.load_pipeline`
  puts it in the graph's `_meta`, so every render, sweep and agent follows it. The two never share
  an input (`pipeline.input_twice`, also when one of them was found there by itself); on the page,
  choosing the one the other has swaps them. A workflow whose prompt was not found says so there,
  and renders once an input is chosen; one with no sampler comfy-batch knows says that instead
  (`why`), with nothing to choose, since it cannot render.
- **What cannot be mapped is refused before it is in line** (`pipeline_takes.mapped`): its fields,
  an agent's `list_pipelines` and `generate`, and every job as it is put in the line answer
  `pipeline.prompt_unset` (saying where to choose) or `pipeline.no_sampler`. An older plain save put
  in the workflow folder by hand is `pipeline.unread`: import it, or save it with *Save (API
  Format)*.
- **Knobs**: size (`W×H`, typed with × or x), seed and seed strategy (`increment`, ...), seed scope, images per
  prompt (max 64), and the workflow's optional parameters (`/generate/params`, read once their
  fold is first opened and kept while it is folded again; only those changed from the workflow's
  saved value are sent, as `overrides` per node and widget; a text emptied is sent empty, a number
  left empty is not sent). Until a pipeline just chosen has been read, none of the one before shows
  or is sent, and *edit…*, *change view* and *a new variation* wait with their render. `fields` are the sampler's and the
  negative prompt; `more` is every other value the graph holds, what its author put forward first,
  with ranges, hints and the inputs set along with it (`also`), less what the card shows already.
  One of `more` is added by name (**add a parameter…**, a searched list), and stays for that
  pipeline, in every game, until its × puts it away (the shared pref `render.added`, keys by
  pipeline); put away it renders as saved. A tab that took an asset's settings shows those the
  asset had set, added or not, so nothing is sent unseen, until their × puts them away. A changed parameter's caption is in
  `--accent-info`, with an undo that names the saved value. An agent reaches `more` as
  `list_pipelines`' `settings`. Setting a value that
  stands in several inputs sets them all, in comfy-batch, whoever asks. Each parameter kind
  (int, float, bool, enum, text, a plain line) is one record in `shared/param_kinds.tsx`: its
  field, how what was typed is sent, and whether a sweep can vary it. For a **video**
  pipeline, the clip's own knobs read from the graph (`/generate/knobs`): size (aspect and
  megapixels), length, steps; fps is shown, not set. Sizes shaped for video are offered.
  For a **music** (audio) pipeline (MiniMax Music 3), the track's knobs instead
  (`generate_track.tsx`, `/generate/knobs` `track`): a length cap (**fit the lyrics** = the
  encoder's highest `max_duration`, 360 s, or 30 s / 1 min / 2 min, or any number) and a
  **tiled decode** switch (the graph's `ComfySwitchNode` between the tiled and plain audio
  decode). The encoder sets each song's own length from its lyrics, so the cap is only a cap.
  Where the graph holds a length that is none (`track.length.exact`: ACE-Step's `duration`), the
  number is *seconds*, *fit the lyrics* is not offered and the card says the song is that long.
  Size, palette and seed scope are hidden (each track gets its own seed); steps and cfg stay
  in the optional parameters. Each prompt's lyrics go to the encoder's `lyrics` widget.
- **Source image** (`generate_sources.tsx`) for a workflow that starts from a picture, a slot per
  Load Image named by its title (none for a pipeline without one); a slot the render waits on is
  drawn amber, its label saying *· needed to render*: one image for
  every prompt, or one per prompt as a filmstrip (a row per prompt; beside it the selected row's
  picture and **choose prompt NN's picture…**, which opens the picker dialog, `pickers.md`; what is
  chosen lands on the row and the selection moves to the next empty one). The choices of the other mode are kept. A clip prompt written from a
  picture shows the prompt it was written from.
  A picture need not be a render (canvas 2026-10-23, 1B + 2 + X): the picker offers renders, library
  and from disk; a file may also be dropped on the row or pasted anywhere on the page. On the
  filmstrip a file dropped on a row goes on it; several go on that row and the empty rows after it,
  the rest unused, with an undo line. A file from disk or a library picture is copied into the
  project's `references/` (`POST /generate/sources/keep`, by content, at most 64 MB) and chosen by
  its `ref:` id, which the render, retry and resume already load; the row says `from disk · name`
  or `from assets`. **add to assets** holds it in the assets too (`POST /generate/sources/to-gallery`,
  under `renders/imported/`, `imported`, no seed or prompt, captioned by its name), and the assets'
  picture takes its place in the choice. Kept pictures are remembered for the page's life, as the
  choice is. A `ref:` picture a clip prompt was written from on the prompts step fills its row
  ("from prompt") by its id, named by the prompt's `source.label`.
- **What the pipeline takes could not be read** (its kind, its picture slots or its knobs): said in the
  setup card with *try again*, and the render waits on it. The optional parameters say their own in
  their fold.
  The filmstrip had the gallery inline under the button as well; it was dropped (TODO 2026-10-23)
  since the dialog does the same and the inline grid only made the step longer.
- **The picture to edit and its references** (canvas 2026-10-31 *Pictures*, 4B): an encoder that
  takes pictures through an autogrow input (Qwen-Image 2.1 edit's `images.image_1`,
  `images.image_2`, …) works on the one in its first slot and reads the later ones beside it.
  `/generate/sources` says so per source (comfy-batch's `find_source_images`): `role` `edit` or
  `reference`, `position` its N; both null on a graph without such an input, which is as before
  (every source needed, named by its node's title). The field of the `edit` one is named
  **picture to edit**. A reference is optional and hidden until **+ add a reference picture**
  (on a hint line: *this pipeline takes N more · without it the render uses only the picture to
  edit*); added, it is a field like any other (its own mode chips), named **reference · image N
  in the prompt**, with **take out**, which hides it again and forgets its choice. Only the shown
  fields are asked for and sent. A render, retry, resume, *more like this* or a row's render
  whose sources leave a reference out sends the graph without its `LoadImage` and every wire from
  it (`generate_stage.without_unfilled_references`, comfy-batch's `drop_nodes`); a needed picture
  left out is still `generate.source_missing`. A prompt's own picture (and a paste) goes to the
  picture to edit, references or not; only a graph needing several pictures says the prompts'
  pictures are not filled in. A prompt's own picture is not only a clip's: a variant opened in
  generate and *more like this* add a row with one (assets.md, *Edit…, rewrite its prompt: a variant*). Not yet sent to a real ComfyUI (see next-steps §3).
  An edit (the render line's `edit`, not generate's queue) may send its pictures smaller:
  `max_side` uploads each one longer than that as a Lanczos copy named `-<side>.png`
  (`GenerateStage.use_sources`), and its `size: "source"` is then that copy's size (assets.md,
  *Render options*). The bundled Qwen-Image 2.1 edit starter takes no size: its latent comes from
  the encoder through a `ComfySwitchNode`, so comfy-batch's latent trace finds no width and height
  and the render is the size of the picture sent.
- **Generate with a character** (`generate_character.tsx`): a catalog character's description goes
  before every prompt (`prompt_prefix`), and for a picture-starting pipeline its references become the
  source pictures (a picture chosen by hand wins). They fill the pictures a render needs (the
  picture to edit), never a pipeline's optional reference slot. The pick is the project's and remembered; the
  character is kept in the recipe so a render can be told afterwards.
- **Palette** (`generate_palette.tsx`, a fold, image pipelines only): off until
  switched on, and while off it changes nothing and its fold holds only the switch. On, it is a list
  of up to 16 colours (a `ColorBox` each, add, remove, or "from an image": `POST /generate/palette/extract`
  takes five from a held picture, most important first, through `tools/palette-extractor`, the
  same code as the `extract-palette` command; a `Segmented` beside the button, "keep accents" (the
  default) or "fold them", is kept with the palette and sent as `accents`: keep reads sixteen and
  keeps the five most important, so eyes or a gem are among them, fold gives the five that cover
  the picture best (canvas 2SsWd1qZiWaSjU7P7Zdro3, A). An edit's snap to the original's colours
  reads them folded, since it wants what covers the picture) and three separate deliveries, since they differ in how far a model
  obeys them (`features/make/palette_use.py`):
  - **in the prompt** (on by default): `colour palette: crimson (#b3262e), ...` after every prompt
    (`prompt_suffix`; the nearest everyday name plus the hex; the words are the model prompt
    `palette.clause`).
  - **as a picture**: a strip of square swatches fills the pipeline's source picture whose title
    contains "palette" (a Qwen-Image-Edit style graph with a spare LoadImage). That slot is not one
    the person chooses a picture for; a pipeline with such a slot is refused until the palette is on
    and sends the picture. Greyed on a pipeline without one.
  - **snap the results**: after the render, every pixel of each picture moves to the nearest palette
    colour (`sprite_packer.pixelsnap.apply_palette`); the picture as it was stays beside it as
    `<name>.unsnapped.png`. The only exact one.
  Each of the three ticks has a ? after it (`HelpTip`, design canvas 2026-11-16, TA): what it
  does and what it costs, *send it as a picture*'s also what is wrong here on a pipeline without
  the slot (*This pipeline has none: choose another, or write it into the prompt.*), and *read
  more in the guide →* to its section of the docs page (`app-generate`, under *Palette*). The
  snap's old tooltip became its ?.
  The palette is the project's (`generate.palette`) and is sent as `use_palette`, resolved with
  `use_character` into plain values (`prompt_suffix`, a `ref:` source, `snap`) that the recipe keeps,
  so retry, more like this and a resumed render snap the same way. Each picture is snapped (and an
  edited frame linked to its set) as it is made, so a render cut off leaves none undone. Not yet shown to a real ComfyUI:
  how far Qwen obeys hex codes or the strip is untested (see Decisions).
  Beside "from an image", a **saved palettes ▾** `MenuButton` (canvas 2026-11-16, LA): the
  palettes kept for every game (`GET /palettes.json`, the home's `palettes.json`), each by name
  with its colour count; one picked fills the colours (the first sixteen; a toast says when it
  held more) and switches the palette on. Under a divider, *save these colours…* names the
  colours shown and keeps them as a palette (`SavePaletteDialog`, `POST /palettes/save`, made
  from `generate`; a name another palette has is refused, `palettes.name_taken`, and the dialog
  stays), and *import palette…* takes a `.json` extract-palette wrote (`POST /palettes/import`)
  and uses it. Every `ColorBox` lists the saved palettes too (see edit).
- **Sweep** (`generate_sweep.tsx`, a fold; its axes are the page's for this visit): the same prompts and seeds over the combinations of one or two
  numeric settings (max 8 values an axis, 48 cells). Seed is not an axis; a random seed strategy is
  turned into `increment` so cells stay comparable. Each combination is an ordinary render in the
  line, tagged with its cell (`POST /renders/sweep`).
- **Bar** (`generate_bar.tsx`): `N prompts x M images = K renders` with a time guess from how long
  earlier renders took; the button uses the pipeline's word (`render 8 clips`) and the one thing
  in the way when it cannot be pressed is a warn pill. When that thing is on the page (a picture
  slot, the palette) the pill is a button with ↑: it scrolls to the slot and focuses its first
  empty row or its choose button, or opens the palette fold.
- **Job panel** (`shared/jobpanel.tsx`): every image from queued, through sampler steps, to its
  thumbnail or error, with a star; retry the failed or *render the other n* a stop left unmade
  (each with the words, seed, pictures, snap and sweep cell of its run, from the last run and the
  recipe; another pipeline chosen since renders by the page's settings alone), render *more* of a
  picture, stop now or after this image, pause / resume the line, and pause, resume or stop one
  prompt.

## State
- **Tabs** (`tabs.py`, `GenerateTabs`), in `tabs.json`: the open tabs (each `id` and its `name`
  when renamed), the active one and the closed ones (at most 8 kept; ids are never reused). Tab `1` is the project as before tabs: its
  `prompts.json`, `pipeline.json` and `recipe.json` stay at the top of `.asset-workbench/`; another
  tab's are under `tabs/<id>/`. `Studio.prompts` and `Studio.pipeline` are the *current* tab's: the
  active one on a request, or the one a render or a refine loop was asked in on its thread
  (`GenerateTabs.using`). A line entry carries its `tab`, and so does every image it makes; the
  last run, the recipe and the coverage are per tab. A recipe taken from an asset (*more like
  this*, assets.md) is marked `from_asset`: the step then starts on its optional parameters and its
  reference pictures too, until the tab renders from here. A row's own render starts from the row's
  own picture (`source`) before the one the tab rendered last (`render_jobs.with_own_pictures`).
- Renders run on the **server**, in a line that belongs to the project (`features/make/render_queue.py`,
  kept in `render_queue.json`); a worker takes them in order. A reload, a project switch or a
  server restart loses nothing: a render cut short comes back as `interrupted` with the images it
  made, the line opens paused, and *resume* continues with exactly the images still to make.
  Kinds: `queue`, `retry`, `more`, `prompts`, `items`, and `edit` (frames of a set through an
  edit pipeline, from the set bar; see [build](build.md)). A render cut short resumes as `items`;
  an edit stays an `edit`, its body told the seed it drew and which images had ended (`skip`),
  so it too makes only the rest. Either carries the images made before the restart (`made`):
  its answer and its entry's `result.run_image_ids` lead with them, and they lead the tab's
  last run again (the last run is kept in memory, so the restart had forgotten them). One
  taken off the line while it is held ends `stopped` with what it had made.
  Until the line is resumed the page shows a render cut short as held, not as waiting: *cut off
  by a restart* in the waiting list, in *also in the line* and at the tab strip's end, *paused*
  on its tab; it counts as the tab's (a tab with one cannot be closed, as the server refuses).
  A render that made nothing (stopped before its first image) leaves no row in the activity log.
  A request that cannot run is refused when asked (`RenderJobs.validate`), not in the line.
- **ComfyUI going away** mid-render: comfy-batch's client asks where the prompt is every few
  seconds, so the wait never outlives the prompt. Cancelled in ComfyUI's own UI, the image is
  *aborted*; removed from its queue, the image *failed*. A **dropped connection** (the network
  went, ComfyUI is being restarted) is waited out: the render stands, *waits for ComfyUI* (its
  progress job's `waiting_for_comfy`, the jobs page row in the held colour and the stage strip's
  detail), the client keeps asking and opens a new websocket once ComfyUI answers, and finds the
  image by ComfyUI's prompt id: picked up if it finished meanwhile, *failed* with
  `comfy.prompt_gone` if ComfyUI forgot it (a restart; the render goes on with its next image,
  and a render that had made nothing yet fails whole, its entry's `failure` the code). ComfyUI
  silent for 10 minutes (`Unreachable`) does not fail the render: it stops running and is held
  on the line as a restart holds it (`interrupted`, its `error` saying why; `RenderQueue.keeps_job`),
  and the line pauses (`reason: comfy`) under the stepper notice *ComfyUI was not reachable in the
  middle of a render. N of its M images are still to make*, to resume once it is back or clear:
  a render never stays running for good. The image it was on is not marked failed; it keeps its
  prompt id, so **resume** waits on it again and picks up what ComfyUI made meanwhile (below),
  then makes the rest. A describe or a split cut off that way fails (its work cannot be run
  again) and pauses the line only with renders behind it. A recipe step or a `/generate/queue`
  waiting on a held render waits on until it is resumed or cleared. *Stop now* while ComfyUI is
  silent stops the render at once. A finished render's history, and **downloading** what it
  made, are asked for with the same patience. While waiting, a server error (5xx) or an answer
  cut off mid-way is ComfyUI not answering, not a failed image. Queueing that ComfyUI never
  answers (a timeout, a reset) is `Unreachable` too, never a raw socket error. Windows out of
  sockets (WinError 10055) is `Unreachable` as well, and its message says the machine ran out of
  sockets, not that ComfyUI is down.
- **Each image's ComfyUI prompt id** is kept in the line's file as soon as ComfyUI gives it
  (`items[].prompt_id`), and an image that failed after ComfyUI took it keeps it in the run's
  `failed` list too. A render a restart of the workbench (or ComfyUI's silence) cut off, resumed, waits on that
  prompt again while ComfyUI still has it (queued, running, or done with what it made:
  `ComfyClient.has_prompt`) instead of rendering the image a second time; one ComfyUI no
  longer has is queued anew. An `edit` resumed renders its images again.
- The newest 500 renders are held in `images.json`, which is written whole at each render; an
  older one is read from its assets row (`features/make/filed_renders.py`), so there is no limit
  on a game's renders: any of them is shown, edited, starred, exported and deleted by its id.
  `generate/images.json` answers a page (`limit`, `offset` past the newest, each page oldest
  first; `total`, and `next` for the following page) or the renders of `ids`. What offers the
  renders reads every page (`shared/renders.ts`, `heldRenders`); what shows some it knows asks by
  id (`useRendersOf`).
- The last recipe is in `recipe.json`; the files under
  `<project>/renders/`. Each image has an id, seed, params and a star. Its tags are its assets
  row's (`library_tags`, [catalog](../catalog.md#the-games-tags)): the
  row is made when the render is held, the listing reads the rows' tags in one query, and
  `images.json` carries none (an older one's went onto the row once).
- **What a render was asked with** (assets canvas 2026-12-16, row 4) is kept on it as
  `params.made_with` (`features/make/made_with.py`): the pipeline's ref, its pictures by node (an
  edit's `picture`, `slots`, and `set` and `frame`), the size, the changed knobs, the snap, the
  enhancer, the canvas, and `maker`, the place or dialog that asked. Its words and seed are the
  render's own. Every kind of render has it (a run, a retry, more, a resumed one, an edit), and a
  kept copy carries it, being in the params. An edit's body names its `maker` (change view `view`,
  make moves `moves`, the missing directions `directions`, a new variation `variation`); left out,
  it is a `variant`, `frames` of a set or an `edit` by what was sent. `GET /generate/made-with?render=`
  or `?library=` answers it with the words, the seed and the pictures no longer held (`missing`).
  A render from before it was kept answers what its entry still says, `recorded: false`; a file
  no pipeline made answers none. A kept copy from before asks the render it is, while the open
  project holds it: the copy lost the picture an edit or a clip was made from, the render did not.
- **Asked again with another seed** (assets canvas 2026-12-16, 4; `features/make/again.py`,
  `POST /generate/again`): one asset by `render` or `library`, a `seed`, and the words when they
  change. Its `made_with` is replayed on the render line, never the page's settings: an `edit` of
  the same picture for anything made from one (with its `maker`, label and tags), else one exact
  item. Such an item is `apart`: the project's last recipe and last run stay as they are, and it is
  filed in the tab and under the prompt of the render it is asked from, or under none when that is
  no longer held here. Refused with `again.not_made`, `again.picture_gone` or `again.no_words`. The
  page's dialog is assets' ([assets](assets.md)).
  Its job on the line is filed beside the asset (TODO canvas 2026-12-19, 4; `filed_again`, the
  line's `submit(..., filed=)`): its entry's `tab` is the tab of the prompt the item is filed under,
  null for an edit or an asset under no prompt, never the tab open when it was asked; so generate's
  *also in the line* and its tab's status do not count it as that tab's. The entry's `again` says
  what it renders: `pipeline` (the workflow), `words` (the prompt, an edit's instruction) and the
  asset, `library` or `render`; the jobs page's row says them and leads back there
  ([shell](shell.md)).
- Progress is watched through the progress board (`GET /progress/{id}`, `X-Progress-Id`). Every
  part of a render says what its pipeline makes (`media`) from the start, so the count reads
  *clip 2 / 3* or *track 2 / 3* for a video or an audio pipeline, *image 2 / 3* otherwise.
- **Describe and split take their turn on the render line** (TODO canvas 2026-11-16, QA;
  `jobs/comfy_turn.py`, `in_turn`). They are jobs of the line's own (`describe`, `split`:
  `Line.CALLED`), put in line by their routes with their work (`Line.call`) under the request's
  `X-Progress-Id`, first come first served: behind the renders already waiting, ahead of those
  asked after. The request waits for the job (`Line.wait`), as `render_and_wait` waits for a
  render; the page follows it on the line by that id, with its place (*number 2 in line*), and
  takes it off as a render (`DELETE /renders/{id}`, or a stop of its job, `POST
  /progress/{id}/cancel`), which answers the request 409 `line.taken_off`. A running one stops at
  once (ComfyUI interrupted) whatever stop was asked. Its answer is kept whole as the entry's
  `result` (what the model said; a split's layers). Every describe goes this way: the describe
  dialog, the board's make, describing a character's portrait, a likeness check (the pick page's
  and the hand-off sheet's), grouping by look, tag suggestions, clip prompts from pictures, the
  refine loop and the recipes' describe step; one that describes several pictures puts each in
  line in turn under the caller's id, so its job waits whenever a picture does, and one taken off
  answers as a stop. `POST /renders` never takes these kinds. Their work lives in memory: one
  still in line when the server stops ends `stopped` (*cut off by a restart*) as it opens again,
  and holds nothing (a describe's page lost its request with the server). With no game open (a
  split from the catalog) there is no line and the work runs at once. A describe or split in a
  tab does not keep the tab from closing.

### Which ComfyUI a render goes to

More than one ComfyUI may be saved (settings › ComfyUI, [shell](shell.md)). What goes to one takes
the first of these that says one:

1. the host asked for: `host` (a saved host's id) on `POST /renders`, `/renders/sweep` and
   `/generate/again`;
2. the host its pipeline runs on: `PUT /generate/workflows/host` `{ref, host}`, kept in
   settings.json as `pipeline_hosts` (`{ref: host id}`; a game's own pipeline under the game's id
   too, so a folder opened elsewhere brings no host with it), said as a pipeline's `host`. A
   describe, a split and a prompt written by an enhancer go by their pipeline too;
3. the host in use, as everything did before there was a choice.

- 1 and 2 are written on the job as it is put in line (the entry's `host`) and hold whichever host
  is in use by its turn. With 3 the entry says no host, and the job goes to the host in use when
  its turn comes.
- A job never goes to another host instead: its host is asked before it is put in line (502 when it
  does not answer), and a job whose host was removed while it waited fails (`comfy.host_gone`). A
  host that is not saved is 404 `settings.host_unknown`.
- There is one line: a job on one host waits for the one before it on another. A host that stops
  answering pauses the whole line, as it always did.
- What a pipeline lacks (`GET /generate/compat`), its fields and its knobs are read from the ComfyUI
  it runs on. `live` says whether the host in use answered.
- `GET /comfy/hosts` lists the saved hosts: which is in use, whether each answers, the pipelines
  that run on it. `GET /comfy/health?host=` asks one.
- In code: `ComfyService.on(host)` sends what is asked inside it to that host, `host_for` says a
  pipeline's, and the render line runs each job inside `on` (`RenderQueue.around`). Health and node
  info are kept per host.
- **On the page** (canvas 2026-12-26, version A: https://claude.ai/artifact/4NP5iuPRbJTUi2zEL9Asqt)
  the choice is drawn only while more than one ComfyUI is saved; with one, every place is as it was
  and `GET /comfy/hosts` is never asked (`state/comfy_hosts.tsx`, `ComfyHostsProvider`).
  - *runs on* of a pipeline (`RunsOnSelect`, `shared/host_select.tsx`): a fact of the pipeline
    step's card and a column of the [game place](game.md)'s pipelines tab. *in use · <name>* comes
    first (*follows the switch in settings*), then each saved host with whether it answers. It holds
    for every render of the pipeline (a pipeline everywhere, in every game), and a toast says so.
  - the switch beside the render button (`RenderHostSelect`, `shared/render_host.ts`): *runs on*
    where this tab's next renders go. The pipeline's own is marked *where this pipeline runs*, the
    one in use *the one in use*. Another is kept with the tab (`generate.host`, `{pipeline, host}`,
    this game's only) while it stays on that pipeline; picking the pipeline's own lets it go. It is
    sent as `host` by *render*, *retry* and a sweep, and by a render from a prompt's row. A refine's
    rounds, a describe and the dialogs that edit go where their pipeline runs.
  - What starts a render is judged by the host it goes to (`useComfyHealth(to)`, `useComfyDown(to)`):
    one that is down holds only its own work. Its notice names it (*cloud is not reachable at <url>,
    so rendering waits until it answers.*) and, by the render button, offers *render on <name>*, the
    first other host that answers, which sets the switch.
  - The compat check leaves out what runs on a host that could not be asked: `unchecked` lists those
    refs, *not checked* in the lists.

## Routes
`features/make/routes/`: `tabs.py` (list, new, active, rename, close, reopen, copy prompts), `generate.py` (workflows, a workflow's kind and host, compat, import, pipeline, params, knobs, sources,
images.json, backgrounds.json, mark, delete, export*, queue, retry, more, prompts, coverage,
thumb, image, palette/extract, sources/keep, sources/to-gallery, made-with, again), `written.py`
(written-prompt), `renders.py` (list, add, sweep, get, delete, pause, resume, stop, stop one,
per-prompt actions), `comfy.py`. Contract: `schemas/workbench-api/schema/`.

## Code map
- `static/stages/generate/`, entry `generate.tsx` (`GenerateStage`): `use_run.ts` (the render line
  as this tab sees it, the prompts, the last run), `use_settings.ts` (the knobs kept per tab, the
  optional parameters), `use_sources.ts` (the source pictures), `use_render_calls.ts` (render,
  retry, sweep), `generate_model.ts` (the words and sums); drawn by `setup.tsx`, `folds.tsx` and
  `run_view.tsx`
- `static/stages/generate_tabs.tsx`, `pipeline.tsx`, `pipeline_dialog.tsx`, `generate_bar.tsx`,
  `generate_knobs.tsx`, `generate_track.tsx`, `generate_sources.tsx` (with `generate_filmstrip.tsx`), `generate_sweep.tsx`, `generate_character.tsx`,
  `generate_palette.tsx`
- `static/shared/jobpanel.tsx` (with `job_render.tsx`, `job_result.tsx`, `job_parts.tsx`; what they say is
  `job_model.ts`'s), `row_render.tsx` (with `row_render_model.ts`), `imagetile.tsx` (with `pick_tile.tsx`), `pipeline_kind.tsx`, `param_kinds.tsx`, `static/state/progress.tsx`,
  `static/ui/fold_section.tsx` (`FoldSection`, `useFolds`)
- `features/make/{tabs,generate_stage,render_queue,sweep,palette_use}.py`, `services/{comfy_service,media_knobs,references}.py`,
  `features/make/render_jobs.py`; `tools/comfy-batch` runs the graph. `model_prompts/palette/` holds the
  palette's words (`docs/spec/model-prompts.md`).
- Tests: `tests/make/` (`test_generate_tabs`, `test_kept_sources`, `test_music_pipeline`), `tests/e2e/make/` (`test_generate_tabs`, `test_source_well`, `test_render_controls`, `test_generate_sweep`,
  `test_generate_character`, `test_generate_palette`, `test_saved_palettes`, `test_pipeline_kind`, `test_comfy_status`,
  `test_track_card`, `test_render_step`, `test_reference_slot`); `tests/make/test_source_images.py`.

## Decisions and open
- Render step redesign (canvas 2026-10-31, D3 A2, one column) built: the WHAT and HOW cards and
  the *edit optional parameters* switch are gone; the essentials are one card and the rest are
  `FoldSection`s. The palette was a popover button and is now a fold; the sweep's *vary a
  setting* chip is its fold's head. A pin keeps a fold open across visits; an open fold is
  remembered too, so the pin's own meaning is that the head cannot fold it by accident.
- Run controls (stop, pause, resume) are built (8570dec, 43f6acf) on the server-kept line.
- Base prompt on the generate page: option C, built. Video "how" card (H3 knobs): A, built.
- Music pipeline (canvas 2026-10-23): A3 track card built. A per-prompt estimated length list was
  drawn but not built: only the model knows a song's length, so the card sets a cap.
- Sweeps built (9cef70d); "more like this" sends the prompt to the prompts step instead of
  rendering at once (03da558), with the picture as the row's source when the tab's pipeline takes
  one (2026-11-15). `POST /generate/more` is left as it was: the page no longer calls it, and it
  refuses a render held under no prompt (every edit and variant).
- Palette (canvas 2026-10-22, option C, off by default). Qwen-Image-2512 takes no picture, so for it
  only the words and the snap apply; Qwen-Image-Edit-2511 takes a list of pictures, so the strip can be
  one. Hex codes and the strip are unproven on Qwen: try both on the real ComfyUI before trusting them.
  Saved palettes built (canvas 2026-11-16, LA): one store in the home for every game, picked,
  saved and imported from the fold. A palette on a catalog character is not built.
- Prompt enhancer (2026-10-27): a workflow whose prompt reaches the model through an if/else
  switch between an LLM's rewrite and a written text (ComfyUI's Qwen-Image 2.1 edit template:
  a 9B enhancer thinking before every picture) is found by comfy-batch's `find_prompt_enhancer`
  and listed with `enhancer: true`. An edit's `skip_enhancer` sets the switch to the written
  text and writes the instruction there, so only the rewrite is skipped; the prompt still goes to
  the enhancer's own widget, so a run without it is as before. Only edits take it for now.
  `POST /generate/written-prompt` (`features/make/written_prompt.py`) asks it alone, before a render: the
  pictures go in as the edit's would (`slots`, `max_side`; a reference left empty is taken out), only
  the part of the graph that writes runs (comfy-batch's `write_prompt`: short tries without
  thinking until one is a prompt, up to five, then one with it), and it
  answers `{written}`. It takes its turn on the render line as a describe does, off it when the page
  leaves. `written.no_enhancer` for a pipeline without one, or whose enhancer is no Generate Text node. An
  edit of one picture sent with `written` sends exactly that past the enhancer; its `instruction`
  and prompt stay the words asked, and `params.made_with.written` keeps the other, which *again* sends
  and a variant starts from.
- Not yet shown to a real ComfyUI everywhere: describe-from-image is built but untested on one.
- Several pictures (canvas 2026-10-31 *Pictures*, https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS):
  4B built, *the workflow's slots, one at a time*. The role is read from the wires, not the
  titles (the template titles both nodes *Load Image*): the first slot of an autogrow input is the
  one the encoder works on and sets the result's size. An edit of frames (the set bar) asks the
  same per slot, the frame in the render's place.
- Generate tabs (canvas 2026-10-24): A (strip above the stepper), D (own prompts, copy to tab),
  F (one gallery, filtered by tab) and G (+ new tab menu, also in the line) built. B, C and E not
  picked. Compose keeps its set bar. The strip became the shared `TabStrip` when the board's boards
  took tabs too (2026-10-26).
- 2026-10-27, the user: tabs are not one per pipeline; several may run one pipeline. A tab has a
  name of its own (`tab <id>`, renamed by hand), the pipeline its second word, and *+ new tab* offers
  the pipelines in use first. This replaces "a tab is named by its pipeline"
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): *own prompts* says *nothing yet* (paste a list on the left, one prompt a line),
  the refine panel's kept lines *nothing kept yet*, and the pipelines table *no pipelines yet* with
  the ComfyUI icon; *no pipeline chosen* stays as it was.
- 2026-11-15, make from canvas (1B): the run's viewer and a batch's viewer (the activity rail)
  hand the viewer the make list for the render shown (`makeOf`, `renderSubject`), so *make from
  this* (edit…, change view…, make moves…) is in its details tab and its ⋯ menu,
  as in assets. They have no *add to the catalog…* there.
