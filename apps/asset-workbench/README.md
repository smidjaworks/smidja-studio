<p><img src="src/asset_workbench/ui/static/logo.svg" alt="Smidja Studio logo: a pixel anvil with a blue gem and sparks" width="64" height="64"></p>

# Smidja Studio (asset-workbench)

The asset forge. Smidja Studio is the app's name; `asset-workbench` stays its code name
(the folder, the package, the command and the `.asset-workbench/` data folders). The logo
and icon are in `branding/smidja-studio/`.

Generate game assets in the browser. Write a batch of variation prompts with an
LLM, render them all through ComfyUI, and keep the ones worth keeping — four
steps on one localhost page, the same work the `prompt-forge` and `comfy-batch`
command-line tools do, driven by eye.

It also turns those renders, a video or a folder of frames into a sprite sheet
and an animation: its build half runs `sprite-workbench`'s pick, edit, pack and
animate pages, which were an app of their own until this one took over. It is a
FastAPI app bound to `127.0.0.1` with a vendored Preact front end (TSX that esbuild
compiles one file at a time), and it is the one app here that consumes sibling tools as
libraries (`sprite-workbench`, the library of its build stages, is the other
project that does).

## Setup

```powershell
cd apps/asset-workbench
uv sync
```

From a checkout it also needs [Node.js](https://nodejs.org/) on the PATH: on start the server
compiles the page's TypeScript with esbuild through `npx` (`ui/pagebuild.py`), and stops with
a message saying so when it cannot. An installed copy has it compiled already.

Or, with no Python or uv, install it with the Windows setup exe that
[`installer/`](installer/README.md) builds: it starts as a window of its own, Smidja Studio
([`apps/desktop-shell`](../desktop-shell/README.md)), with a tray icon. From a checkout on
Windows, `task run` at the root shows the checkout's server in that window.

You provide the two backends it drives:

- an **LLM** for the prompts: any OpenAI-compatible one (a local `ollama serve`, LM Studio,
  vLLM, or a cloud endpoint) or Anthropic's API, and
- a running **ComfyUI** for the rendering.

Both are configured from the page's settings dialog (or by hand in
`~/.asset-workbench/settings.json`): the ComfyUI host, the LLM provider / base
URL / model, a folder of workflows saved from ComfyUI, and the
library folder that kept images are copied into. Pick a provider (OpenAI,
Anthropic, DeepSeek, GLM, Together AI, a local server, or custom) and its endpoint and a
default model fill in; the key you add goes to your OS keyring, one per provider (one per
address for custom), never to the settings file. **Test connection** sends one tiny completion to the
endpoint with the form's live values, before you save, and says why when it fails.

The page checks that ComfyUI answers (`GET /comfy/health`, ComfyUI's `/system_stats` with a
3 s timeout) every 15 s, every 5 s while it does not, and again whenever the tab comes back or
the settings are saved. The status icon in the title bar stays grey while ComfyUI answers and
turns red, with a count, while it does not ("key refused" or "needs a key" for a hosted ComfyUI
that will not take the key); click it for a list whose **ComfyUI** line has the host and the
reason, **check again** and **change host…** (which opens the settings). The title bar's other
actions sit in groups by scope: the project's **history** on the left, then ComfyUI, then the
dark mode (the moon; the everyday theme, plum dusk or light, is picked in settings › appearance) and the settings gear. Generate, refine and describe show a warning line while it is down. A
render, refine or describe asked for then is refused at once with the reason (a 502) instead of
being put in line to fail.

## Usage

```powershell
# open the workbench with nothing loaded; add a game folder from the page
uv run asset-workbench

# open straight onto a game folder
uv run asset-workbench my-sprites

# a particular stage, a fixed port, no browser
uv run asset-workbench my-sprites --stage generate --port 31288 --no-browser
```

`--stage` is one of `pipeline`, `prompts` or `generate` (by default the page opens a game on
its first unfinished step: pipeline until one is chosen, then prompts, then render), and
`--port` defaults to a free one. `gallery` is still accepted, but the gallery is no step any
more (what it held is the **assets** place), so the page opens on the first unfinished step.

A **project** is a game folder: its `renders/` and `frames/` live
under it, with the workbench's own state (the saved prompts among it) in a hidden `.asset-workbench/`, and kept images are copied out to the library folder. Several games can be
open at once, a window (or a browser tab) each: a game's page is served at `/games/<id>/`, and
`/` is the games page ([ADR 0009](../../docs/adr/0009-a-window-per-game.md)). There are no game
tabs.

Opening a game is not a step. The game's name in the title bar's middle opens its menu:
**rename…**, **sources…**, the other games, **open a folder…**, **start from frames or video…**
and **all games…**. Another game asks whether it opens in **this window** or a **new window**
(settings › window remembers the answer). In the installed app's window the two opens ask the
system's own folder window and open no dialog; in a browser they bring up the open dialog: the
folder's path, typed, the closed games beside it, and **open game** or **open on frames or
video** (straight to the build steps' start page) in the footer; a folder the workbench has
already worked in opens as a game. Cancel leaves the page as it was. The games page's two doors
do the same. A card's ⋯ › **remove from the list…** forgets the game, never its folder.

A rail down the left edge picks the **place**, in three groups. *Make*: the **board** of the game's ideas,
**recipes**, then **generate** (pipeline, prompts, render) and the frame places: **edit** (a
frame set's frames by hand, and picking again from its set menu; every save a version),
**sheet** (a sprite sheet and the animations it carries) and **layers** (frame sets laid over
each other, made into a new set). *Kept*: the **assets** (renders to review, kept pictures,
sheets, animations and, behind their *frame sets* chip, the game's frame sets) and **prompts**.
*Plan*: the **catalog**, its **levels**, the **story**, its **sound**, who speaks and what they say (off until
settings › features turns it on) and the **game** itself (disk, pipelines, footage sources). The rail is `ui/static/lib/nav.json`; the specs say what each place does
([docs/spec/sections](../../docs/spec/sections/README.md), [shell](../../docs/spec/sections/shell.md)).
Generate ends on a **review N in assets →** button; going on from a render to its frames is the
assets' **build sprites →**, and edit shows how many frame sets wait for a pick. Another game
opened in this window keeps the place shown.

A project is a **game**: its folder is the main one, and it can read frames from **footage
folders** too (the game's menu › **sources…**, or **+ add footage…** at the end of the set bar's
dropdown); a footage folder opens as a frame set named after it and nothing is copied. Every place
belongs to the open game: its assets, prompts, frame sets, disk and catalog are its own, kept in
`<game>/.asset-workbench/catalog.sqlite3`. With no game open there is no rail, only the games
page. The assets and prompts places have **copy from another game…** to bring pictures (each with
a copy of its file) or prompts across.

The address follows the page, so a reload, Back or a pasted link lands where you were. The hash
comes after the game's `/games/<id>/`:

| Address                                                 | Page                                      |
| ------------------------------------------------------- | ----------------------------------------- |
| `#/projects/<id>/generate/<step>`                       | a step of generate (`render` and so on)   |
| `#/projects/<id>/edit/<step>`                           | the edit place (`edit`, or `pick`)        |
| `#/projects/<id>/sheet/pack`                            | the sheet place                           |
| `#/projects/<id>/layers/scene`                          | the layers place                          |
| `#/catalog/<tab>`                                       | the catalog, on a tab                     |
| `#/assets?state=&kind=&q=&sort=&item=<id>`              | the assets, filtered, with an item open   |
| `#/prompts`                                             | the prompts place                         |
| `#/board`                                               | the board                                 |
| `#/levels?level=<area id>`                              | the levels place, on a level              |
| `#/sound?side=voices&line=<line id>`                   | the sound place, on a line; `#/voices` too |
| `#/game?tab=<tab>`                                      | the game place, on a tab (`#/disk` too)   |
| `#/settings/<section>`                                  | the settings dialog, on a section         |
| `#/jobs`                                                | the jobs page                             |

The older forms without `<id>` open the window's game, an unknown `<id>` is ignored, and `?stage=<step>`
still works as a way in. `#/projects/<id>/workflow/<step>` from before generate and compose opens the
same step, and `#/projects/<id>/compose/<step>`, from when one place held every frames step, opens
that step's place (edit when it names none). A link from when the catalog was a project's view
(`#/projects/<id>/catalog/<tab>`) opens the catalog on that tab. `#/library`, the gallery step
(`#/projects/<id>/generate/gallery`) and `#/framesets` are only respelt now: they open the assets,
on what is kept, on everything, and on the *frame sets* chip. Opening an image pushes a history
entry (Back closes it); typing in a filter does not.

## The generate steps

Generate has three steps; what they make waits in the **assets** place, to review. The fourth
part below is that review, the gallery of before, as the code and routes still call it
([assets](../../docs/spec/sections/assets.md) says what it is now).

1. **Pipeline** — import workflows saved from ComfyUI (either save) as presets and
   pick the one the project renders with. Each preset wears its kind (image, video,
   audio or text) as a coloured tag, inferred from the workflow's own output nodes. An
   **open in ComfyUI** button opens the ComfyUI host in a tab and copies the chosen
   preset's path, ready for ComfyUI's `Workflow ▸ Open` (ComfyUI can't be told to
   preload one from outside).

   **Choose pipeline** opens a dialog listing every preset the game can use: its own
   (`<project>/pipelines/`), *everywhere*'s (the `workflow_dir` folder,
   `~/.asset-workbench/workflows` by default) and the bundled *starters* (Qwen-Image 2.1
   edit, MiniMax H3 image to video, MiniMax Music 3 text to song, and the Qwen3-VL describe
   one; `src/asset_workbench/starters/`), as one list.
   The one in use stands first, the rest grouped by what they make, and a filter narrows
   by name, model, kind or place. Text pipelines are left out: they are chosen in the
   describe dialogs. Importing, copying between scopes, setting a kind and removing are the
   game place's **pipelines** tab (*manage pipelines…*). The choice is saved in
   `<project>/.asset-workbench/pipeline.json` as `scope:name`, so it survives a restart.
   Each preset says what it is before it is picked: its kind and what one
   render makes (*a clip from a source image* when it has a `LoadImage` node), and **missing
   <node>** when it uses a node this ComfyUI does not have (asked once from ComfyUI's node
   list; nothing is claimed while ComfyUI cannot be reached). The chosen preset's panel lists
   what it needs, what it makes, the node that decided its kind ("video, because it saves
   with VHS_VideoCombine") and whether every node is installed. When the guess is wrong,
   **treat as** in the pipelines tab sets the kind by hand; it is kept in `<preset>.kind`
   beside the preset (`PUT /generate/workflows/kind`), and a starter is added to the game
   or everywhere before it can be changed. Importing a workflow says what kind it came in as, and the
   stepper's note under *pipeline* wears the kind's icon.
   Under the chosen pipeline, **what one render is** gives what it takes
   and the size, length and format read from the graph's typed-in values, each naming the
   node it came from ("832×480, EmptyHunyuanLatentVideo"); a wired value is left out
   rather than guessed.
   Under that, **what happens to what it makes** follows its results: an
   image pipeline's come back into the project, the gallery and the build half. A video
   pipeline's clips and an audio pipeline's tracks come back too (comfy-batch collects
   what a node reports under `gifs`, `audio` and `video` as well as `images`): each is
   thumbnailed by its first frame or its waveform, badged in the gallery, and played in
   the viewer. A clip reaches the build half as its frames: **build sprites** on a clip
   chosen on its own decodes it (see **Build sprites** below). A clip or a track is
   refused, with the reason, as a source image, a picture to describe, or one frame among
   pictures. Generate counts in the pipeline's own
   word: *clips per prompt*, **render 8 clips**.
2. **Prompts** — type an anchor prompt (or a rough idea) and a count, pick the
   target model (`qwen` or `h3`), and the LLM writes that many variation prompts.
   **Rules for the writer** is optional free text under the anchor — length,
   style, things to leave out — applied to every variation; anything it excludes
   is left out of the prompt rather than written as a negation. Edit the text,
   cull the weak ones, and save the batch; the anchor and rules come back
   when the project is reopened. Once a batch exists, **generate** says what it
   will do: **add to batch** writes more after the ones you have, **refill culled**
   rewrites only the culled ones, and **replace all** starts over (with a 30-second
   undo). In the first two the writer is shown every existing prompt so it does not
   repeat one. The rewrite icon on a row rewrites just that prompt, with an optional
   note on what to change, and **keep old** puts the earlier text back.
   Removing, culling or editing a row is applied when you leave the step, as **apply edits**
   would, so the next step renders the list you see. Leaving for another project leaves it
   unapplied.

   **The step follows the chosen pipeline.** A chip by the title says what it makes
   (*image · a picture per prompt*, *video · a clip from a picture*), and the target model
   follows its kind (`qwen` for an image pipeline, `h3` for a video one) until you pick one
   yourself. An image pipeline is written for in words, as above. A video pipeline with no
   picture to start from (text to video) is too, with *clip prompts* in the button.

   A **video pipeline that starts from a picture** (it has a `LoadImage` node) is written
   for from pictures. **Source pictures** leads the step: **choose from renders** opens a
   grid of this project's renders, with search, star and tag filters, where the order you
   click is the prompt order (each tile wears its number; shift-click takes a range; a clip
   or a track is shown but cannot be chosen). Add an optional **what moves** note for every
   clip, and **write N clip prompts** asks the writer for one prompt per picture, written
   from the prompt that made it in MiniMax H3's structured form (`POST /prompts/from-sources`).
   It keeps the picture's subject, outfit, palette and style, and adds the motion, the camera
   and the sound. A render with no prompt of its own is described first through the describe
   pipeline. Every tile in the grid shows the prompt it was made from, and the pane beside
   it the whole prompt of the picture you point at, with its seed and **copy** (the start-frame
   picker on generate and **change picture** show the same). That prompt is the clip's
   **base prompt**: open it under a chosen picture to edit what the clip is written from (drop
   what only suits a still, add what the clip should keep), marked *edited* with **reset**; the
   picture itself is not changed. A clip row's **base** shows the text it was written from. Each new row is named after the prompt that made its picture (*V3 · clip*),
   shows that picture with *from V3's picture*, and keeps it as `source` (`render_id`, and
   the picture's prompt) in `prompts.json`. **Change picture** on the row picks another;
   rewriting the row writes it again from its picture. **Or start from words** unfolds the
   anchor, *from an image* and the writer's usual buttons for the odd prompt you would
   rather word yourself. Prompts written for pictures, met with such a pipeline, get a note
   offering to **turn them into clip prompts**, with each prompt's starred (or newest) render
   already chosen; **keep them as they are** dismisses it. Back on an image pipeline, a
   clip row keeps its picture, dimmed, with *not used by* the pipeline.

   On **generate**, a pipeline with one `LoadImage` node starts as *one per prompt* with
   each clip prompt's picture already in place, under *filled from prompts · N of M*, and
   each such row says *from prompt*. A prompt written from words still needs a picture
   chosen. With several `LoadImage` nodes nothing is filled in, since which node a
   picture is for cannot be told.

   **From an image** (under the anchor) starts a prompt from a picture instead of words.
   Pick one from this project's renders, the library or a file on disk (drop, Browse or
   paste). The picking step is a wide grid you can search (prompt, tags, seed), narrow by
   star, tag, pipeline and run, and read under run headings, newest first; the magnify
   button or Space opens the picture large with its prompt and a **use this one** button,
   double-click uses a picture straight away, and the pictures you described last are
   offered again in a **used before** row. Once chosen, the picture folds into a strip
   with **change picture**, and you write what the model should look for. The built-in questions (all
   details, style only, subject only, colours, outfit and gear) are starting points: edit
   the text for one run, or **save as preset** to keep your own (a built-in you edit can
   be reset). The picture goes to ComfyUI and is read by a workflow with a Generate Text
   node, such as Qwen3-VL (`LoadImage -> TextGenerate -> PreviewAny`; the bundled starter
   `describe-qwen3vl.json` is one; it keeps the node's *thinking* option on, since Qwen3-VL
   answered with nothing for most questions without it). In **labelled lines** mode the model is also asked to answer as
   `label: text` lines, which come back as lines to tick and edit, each tagged **to anchor**
   (subject, features, pose) or **to rules** (style, palette, lighting; click the tag to
   move a line). **Insert** adds the ticked lines after the anchor and to the rules,
   **replace anchor** swaps the anchor instead, and **save style as** keeps the rule
   lines as a style in the prompt library. An answer with no labels is shown as one block
   with a note. **Undo insert** puts the anchor and rules back as they were. Text pipelines
   are a fourth kind beside image, video and audio, are never offered for rendering, and
   are chosen in the dialog when there is more than one; it starts on the `describe_workflow`
   setting (the first one found if unset). The run shows
   as a job and is logged as *described* in the history bar. What the anchor was made
   from stays with the batch: once a describe has answered, a copy of the picture goes into
   `<project>/references/` (named by its content, so the same picture is stored once; a
   failed run stores nothing), and **insert** records it. The **made from** row under the
   anchor shows that picture, where it came from and **ask again**, which reopens the dialog
   on the question step with the same picture, question and settings (**change picture**
   still goes to the picker). `apply edits` and `save prompts` write it as
   `source.image` (`file`, `name`, `origin`, `question`, `shape`, `detail`, `temperature`,
   `workflow`), so it comes back when the project is reopened. If the copy has been
   deleted the row says *image no longer stored*. Copies of pictures described but never
   inserted are left in the folder; it is safe to delete.

   **Your own prompts** need no anchor and no writer. With an empty batch, **write a prompt
   myself** and **paste a list of prompts** sit under generate; with prompts, **add my own**
   is in the list header. The composer opens at the end of the list: type a prompt (and an
   optional label, which defaults to the next `Variation N`) and press Enter, which adds it
   and opens the next; Shift+Enter is a new line and Esc closes it. **Paste several at once**
   splits a pasted text into prompts, by blank lines, one per line or as a numbered list
   (detected from what you paste, and changeable), removes leading numbers and bullets, leaves
   out any prompt already in the batch or repeated above it, and flags a very short one
   (under three words) without leaving it out. Yours carry a **yours** tag, are counted in
   the list header, and are saved with the batch as `"yours": true` (writer prompts
   have no such key). They behave like any other row: edit, cull, save to the library.
   **Write variations of this one** on a row of yours makes it the anchor (the old anchor and
   rules come back with **undo insert**) so **add to batch** writes variations of it. **Add to
   batch** and **refill culled** keep your prompts; **replace all** throws them away too, and
   says how many.

   The **prompt library** button opens a drawer of the game's saved prompts
   (in the game's catalog, `<game>/.asset-workbench/catalog.sqlite3`). The bookmark on a row saves that prompt, and
   **save kept to library** saves every prompt you have not culled; a prompt already
   saved, ignoring case and spacing, is not saved twice and the banner says how many
   were skipped. In the drawer a search box matches the prompt, its label and the
   project it came from. Finished `key:value` terms stand as chips: `tag:idle`,
   `project:"fox girl"`, `label:lantern`, and a `-` in front of `tag:` or `project:` leaves
   those out (`-tag:old`); suggestions come from the tags and projects the library holds.
   **+ save this search** keeps a search under a name, as a chip that applies it with one
   click. **Insert** adds a saved prompt below the last one, **replace**
   swaps it into the prompt you have open for editing (it stays off until exactly one
   is open), and the bin removes it from the library, not from any batch. Newest saved
   comes first.

   The **prompts** place on the rail shows the same saved prompts and styles as a page of
   its own, without insert and replace, since there is no batch there. It is the open game's
   list; **copy from another game…** brings another game's prompts across.

   A prompt can be **tagged** like an image (lower-cased, 24 characters, 12 per prompt):
   open a prompt for editing and type a tag under the text. Tags live on the page's batch
   and in the library, never in the saved batch, so they are gone from a batch when the
   project is reopened; saving a prompt to the library keeps them there. Saving a prompt
   that is already in the library adds its new tags to the saved one instead of
   saving a second copy. The drawer shows tag chips to filter by (a prompt must carry
   every one picked), its search matches tags too, and the cross on a saved prompt's tag
   removes it.

   The drawer's **styles** tab keeps the part of a prompt that stays the same, such as
   "pixel art, front view, flat white background". **Save rules as style** stores the text
   in "rules for the writer" under a name (a name already used is replaced, so naming it
   again corrects it; styles are in the catalog too). **Add to
   rules** puts a style's line into the rules, so the prompts written next follow it, and
   **append to all** adds it to the end of every prompt that is not culled; a prompt that
   already says it is left alone, and a 30-second undo puts the batch back.

   **Refine a prompt.** The target icon on a row opens a panel that works one prompt
   toward what you want. Say what that is, in words, with a picture to match, or both, and
   a **round** does three things: it renders a few images of the row's prompt (1, 2 or 4),
   has the vision model describe each one (the *describe* pipeline, chosen in the panel
   when there is more than one, and kept with the rounds), and asks the writer's model for a changed prompt, with a verdict per line
   (*matches* or *differs*) and a sentence on what it changed. The panel only proposes. **Use
   round N** puts that prompt on the row; **run round N** renders the proposal as the next
   round, under the same row and with the row's own prompt left alone until you use one.
   What the model saw is one table, a row per line: a line the images agree on is shown
   once, one only some of them mention says which, and one they disagree on lists what each
   image said. The rounds sit in the panel's header, each with how many lines still differ.
   **keep** on a line the vision model saw (or a line typed in the panel) tells the writer
   not to change it; **auto-run** goes round up to 5 times without asking. A render for a
   round waits its turn in the render queue like any other. Closing the panel mid-round
   leaves the round running: the row shows its step, with **stop** and **open**, and when
   it ends the proposal waits on the row (**use it**, **review**, **dismiss**), with a
   notice on whichever step you are on whose **show** brings the panel back. The loop runs
   on the server, in its own project (`/refine`, `features/refine/refine_runner.py`), so a reload
   shows the round still going, and switching to another project leaves it running. Each step
   is written to `<project>/.asset-workbench/refine.json`. A round the server stopped
   part-way (closed, or crashed) comes back on its row as *cut off at …*, with the renders it
   had made kept: **resume** carries on from that step without rendering again, and
   **discard** gives the round up. A round's render takes its turn in the project's render
   line, so pausing or stopping the line holds or stops it too. The rounds and the settings are kept on the prompt, so reopening the panel
   resumes where it stopped, and they are written into the saved batch under that prompt's
   `refine` key by **save prompts**.
3. **Generate** — take the pipeline's workflow and set the render knobs
   (size, seed strategy, images per prompt), and every prompt is queued through
   ComfyUI, the images arriving as they finish. The workbench finds the prompt,
   seed, and size nodes in the workflow on its own. **Edit optional parameters**
   reveals the loaded workflow's own knobs — steps, cfg, sampler, scheduler and
   the negative prompt — read from its graph and from ComfyUI (so the sampler and
   scheduler lists are your install's), to override for the batch; a knob the
   workflow can't take is reported rather than dropped.

   For a **video pipeline** the **how** card shows the clip's own knobs, read from where its
   graph holds them (`GET /generate/knobs`), each naming its node:
   - **size:** a graph that sets it with a resolution selector, as ComfyUI's MiniMax H3
     template does, gets **aspect ratio** (your install's list) and **megapixels**, with the
     size they come to (*≈ 704 × 704*), and the plain size box steps aside. A graph that
     types its size into the latent keeps the size box, with video sizes offered.
   - **duration:** in seconds, when the graph has a primitive titled duration, and the frames
     it becomes. H3's template rounds a duration to its legal lengths (5, 22, 39 … frames at
     24 fps), so 4 s reads *→ 107 frames ≈ 4.46 s*. A graph with a frame count typed in gets
     **frames** instead.
   - **steps:** on the scheduler or the sampler. They leave the optional parameters, so
     nothing shows twice.
   - **frame rate:** shown as fixed. The model renders at its own.

   The render bar adds how long each clip is, and the values go with the render as
   overrides, so the next visit starts on them.

   A custom-sampler graph like H3's renders as well: comfy-batch finds its prompt on the
   video node and its seed on the seed node. A row's render, **more like this** and a refine
   round reuse the last render from this step. When the project's pipeline has changed since,
   they render with the chosen pipeline's own saved values instead of the old one's, and a
   pipeline that starts from a picture takes each prompt's own (a clip prompt written from a
   picture). A prompt with no picture of its own is named, and its start frame is chosen here.
4. **Gallery** (the assets' renders to review) — keep or drop each render (the **keep**
   button under each tile; a click on the tile itself selects it for the bulk bar). Keeping
   is saving: a kept render is copied into the library folder and indexed in the game's
   catalog, so it outlives the project. It can be worked from the keyboard:
   the arrows move a ring from tile to tile, **k** keeps, **s** stars, **x**
   selects, **enter** opens the details and **esc** clears the selection (the
   viewer takes **k** too). **keep shown** keeps whatever the filter shows, and a
   selection can be kept or discarded in one go. What was kept is remembered by
   the server, so a reload still shows it.

   In the viewer, **more like this** (**m** jumps to the button) opens the prompts step with
   that image's prompt added as a new row of your own; you edit the words
   and the number of images if you like and launch it from the row. It is rendered the way the project was last rendered,
   so a project has to have been rendered once from Generate first; its settings (workflow, size,
   overrides, source images) are kept in `.asset-workbench/recipe.json`. The new images land under
   the new row's prompt, and the job strip shows the render while you carry on.

   **Prompts, rendered again.** Once a project has been rendered, every row on
   Prompts says where it stands (rendered, edited since, or never rendered) and has
   its own **render** button, with the number of images it makes. A note above the
   list counts the prompts that are behind and renders just those; the same note
   sits on Generate. Nothing is retyped: the settings of the last render come from
   `.asset-workbench/recipe.json`, and Generate opens with its size and images-per-prompt
   filled in from it. A prompt is "edited" when no held image was rendered from its
   current words, so an edit, a new prompt and a prompt that moved are all noticed
   (a moved one is called out, since it would reorder a later frame set). Only the
   chosen prompts are rendered, under their own numbers, and the settings the other
   prompts were made with are left alone. The gallery's header (layout, keep shown)
   stays at the top while the renders scroll; once the filter bars have
   scrolled away, one slim row folds in under it with the search, a chip for each
   filter in force (each clears with its ×), how many are shown, and **all filters**
   to go back up. While renders are selected, the selection bar stays there too. A long
   gallery is drawn 96 tiles at a time, and the library 120 at a time; the next batch
   comes as you scroll near the end (or with **show N more**), and the arrow keys draw it
   when they reach the end. Filters, counts and **keep shown** always cover everything.
   The
   gallery has a **by prompt** layout
   beside the grid: the renders sit under their prompt, and the images made from the
   words a prompt had before an edit are folded under "earlier take". **By look**
   groups pictures (3 to 32 at a time) into the characters they show: the describe
   pipeline reads each one and the writer's model sorts them by face, hair, outfit and
   palette, not pose (`POST /gallery/looks`). Before anything is grouped the renders are
   shown as tiles under a bar: the ones you tick are what gets grouped, and with none
   ticked it takes the first 32 shown. Each
   group ("look A · 5 images · red dress, eyes open") has **keep all**, **build sprites
   from these** and, after the first, **merge into A**. Pictures the model left out are
   a group of their own. The groups are kept in `<project>/.asset-workbench/looks.json` (who is
   in each, its summary and name; a group's tags are rows of the game's catalog), so the layout is
   there after a reload, and renders that arrive later wait under "not grouped yet"
   until **group again**, or until **add these to the looks** files them under the looks
   that exist (`POST /gallery/looks` with `add`): the old looks keep their place, tag and
   name, and a new look is made only for a character none of them shows. Each group also tags its renders (`look-a`, `look-b`, …; the
   pictures the model could not place get none), so a look is filtered and searched like
   any tag and goes to the library with a kept render. Click a group's tag to rename it
   (`POST /gallery/looks/rename`); merging and grouping again move the tags with the
   renders, and a render that already has the most tags allowed (12) is left untagged and
   named in the banner. The writer also names each character and picks up to 6 tags for it,
   put on its renders too; in a look's head ✕ strikes one, ✓ takes it back, **+ tag** adds
   one and **apply to N** re-tags the look's renders (`POST /gallery/looks/edit`, which also
   renames the look).

   **Kept renders not in the set.** On every build page the frame set bar shows
   "+N kept renders not in the set" when kept renders the open set was not built
   from exist; its popover shows them and adds them at the end of the set (the
   existing "add to it" mode). Nothing changes until that click. A set made from a
   folder or a video has no renders to compare with and shows nothing.

The two long steps show what is happening, not just a bar. Writing prompts
streams the model's reply, so each prompt appears the moment it is complete, under
a phase line (connecting, waiting for the model, writing, parsing) and a timer.
Rendering lists every prompt with a tile per image: queued, running with the
sampler's step count, then the thumbnail, or the error if that image failed. The
finished images are kept when one fails, and **stop** ends either step early while
keeping what it made. Away from the stage, a strip along the bottom keeps the job
in view, and one that ended with a failure stays there until dismissed.
When a render ends, the page keeps the same rows for that run only, under each
prompt (a failed image shows its error in place); earlier renders are in the
gallery. The newest run waits on the page even if you were on another step
while it rendered (until the server restarts), and a page with no run just says how
many images there are. Jobs run side by side: writing more prompts mid-render
leaves the render's progress and result alone.

**The render line.** Every render of a project goes into one line on the server
(`features/make/render_queue.py`, `/renders`), and a thread of the project's own runs them one at a
time, in the order they were asked for: the Generate step's, a prompt row's, **more like this**
and a refine round's. A render asked for while another runs waits its turn instead of being
refused; the Generate step lists the ones waiting, each with a way off the line, and **cancel all
waiting**. The page only watches, so a reload, a dropped connection or a switch to another
project leaves the line going, and a page opened later (or another tab) shows the render running
as if it had started it. The line is written to `.asset-workbench/render_queue.json` whenever a
render starts or ends and whenever one of its images does.

While a render runs, **pause** holds it once the image ComfyUI is on is done (the clock stops and
nothing is lost; **resume** carries on with the next image and the same seeds), and nothing
waiting starts. **stop** stops it now: the image ComfyUI is on is interrupted (`/interrupt`, only
when it is this render's), and it shows as *interrupted*, not as a failure. The caret beside
**stop** has **stop after this image** (that image finishes) and, with renders waiting, **stop
and clear waiting renders**. The strip on other steps has the same pause and stop. Each prompt's
row has its own pause and stop: a paused prompt is passed over and the render goes on with the
others (and waits for it if only paused ones are left); a stopped one renders nothing more,
interrupting its image if ComfyUI is on one. A stopped run lists the images it did not make,
with **render the other N**, which makes them with the seeds they would have had.

If the server stops mid-render, the render opens as *interrupted* next time, with what it had
made, and the line opens **paused**: a note under the stepper says how many images were left and
how many renders wait, with **resume** (the interrupted render goes first, with exactly the
images it had left) and **clear the line**. Nothing renders until one is pressed.
A workflow that starts from a picture (an img2img graph with a `LoadImage` node) shows a
**source image** field on this step, one per such node, and it goes both ways: **same for
every prompt** (one image, the default) or **one per prompt** (a
filmstrip: a row per prompt with the gallery beside it, where a click on a gallery image puts it
on the selected row and the selection moves to the next empty one, with **fill the rest with this
one**, **cycle through the gallery** and **clear all**; switching to it starts every empty prompt
with the single choice, and switching back keeps what was chosen). Images come from the project's gallery, so render
(or import) one first. They are uploaded to ComfyUI when the render starts (an image used
twice goes up once), each node is pointed at the copy for its prompt, **render N images**
stays off until every prompt has one, and a retry uses the image chosen for its own prompt.
When the catalog holds a character, a **character** row sits above the two cards. Pick one and its
**description** goes in front of every prompt (joined with a comma, so the images keep the words they were
made from), and its library **references** (up to four, each a toggle) become the source pictures of a
pipeline that starts from one: a node you chose a picture for by hand keeps it, the others take the
references in turn. A pipeline that starts from no picture uses the description only, and says so. The
pick is remembered. The page sends `use_character` (`{id, references, describe}`) with the render, and the
server turns it into plain values when the render is put in line: the words to put first, `ref:<file>`
sources (the pictures are copied into the project's `references/` by content, as a described picture is),
and the character's name in the recipe. What waits in line, or resumes after a restart, therefore does
not depend on the catalog changing meanwhile. There is no likeness slider: how strongly a picture steers
the result is a node of the pipeline, set under *edit optional parameters*.
A **sweep** row follows it: *vary a setting* picks one or two numeric settings of the pipeline (CFG, steps; never
the seed) and two to eight values each, up to 48 combinations. Each combination is an ordinary render in the line
(`POST /renders/sweep` puts them there), drawn from the **same seeds** as the others, so a random seed strategy is
made repeatable. Every image remembers its cell in `params.sweep` and keeps the values it was made with, and the
gallery's **by sweep** layout (offered once a sweep exists) lays them out as a table of the settings; keeping a
tile there keeps the winner. LoRA strength is not offered: the pipeline's parameters list only the sampler's.
Under the stepper each step carries a one-line summary (the pipeline's name, "8 prompts", "14 images",
"3 kept", the frame count), and a step that needs a look is marked: after a run with failed images the
generate step turns amber and reads "1 failed, retry" until they are retried.
The step is two cards, **what** (the pipeline and any source images) and **how** (size, images
per prompt, seeds, optional parameters), over a bar pinned to the bottom. The bar says what a
click costs, for example "8 prompts × 2 images = 16 renders", with a time guess from how long the
last images took, and names what stands in the way ("prompt 04 still needs a source image")
instead of leaving the button dim without a word.
A failed image has a **retry** button, and the run's card has **render the failed
one again** for all of them; each is rendered again with the seed it failed on, and
a success joins the run in its own prompt's row. A run that was stopped offers
neither, since its missing images were never attempted.

Click a finished image (in the render rows, or **details** on
a gallery or library tile) to open it at full size beside what it was rendered
with: prompt, negative prompt, seed, size, workflow, steps, cfg, sampler,
scheduler, denoise and render time. Left and right step through the set, Escape
closes. The values are the workflow's own with the batch's overrides laid over
them, and anything the render did not record reads "not recorded". Library
images keep only a prompt and seed, so the rest shows that way. Every render of a game
opens, however many there are: `images.json` holds the newest 500, and an older one is read
from its assets row. One whose file has been deleted is skipped.

A render can be **deleted** from the gallery: **Delete** (or Backspace) takes the
selected renders, or the tile under the keyboard cursor when none are selected; each
tile's bin button, **delete N** in the selection bar and the viewer's **delete** do the
same. It asks first (Enter deletes, Esc keeps them), then drops the renders from the
gallery and the kept set and deletes their files from the project's renders folder.
Copies already saved to the library are files of their own and stay. In the library,
**Delete** asks to remove the selected items, or the one whose drawer is open; that
only takes them off the library's list, and the files stay on disk.

Gallery tiles can be **starred** and **tagged**, apart from keep (keep means "save
this to the library", a star means "I like this"). The star is on the thumbnail,
shown on hover and always once set; tags are free text (lower-cased, at most 24
characters, 12 per image), added in the viewer, where **s** stars and **t** jumps to
the tag box. A bar above each grid filters by starred and by tags (picking several
narrows to images that have all of them), and, in the gallery, a click on a tile selects it (shift-click takes a range; the
library keeps a checkbox) for a bulk star, tag or untag. The gallery's bar also has a search box: every word typed
has to appear in an image's prompt, label, seed or tags. Above the stars and tags, the gallery has a second bar: **all / kept / not kept**, a
chip per **pipeline** (only when the renders came from more than one) and a **run**
picker listing each run with its time, pipeline, image count and how many are kept
(with the seconds when two started in the same minute); type in it to find a run by its
time or pipeline. Every dropdown in the page works this way: its list stays inside the
window, scrolling when long and opening upward near the bottom, a long one opens with a
search field, and arrows, Enter and Escape work in it. Pipelines are alternatives; kept, pipeline and run narrow each other, and **clear**
resets them. The counts on those chips are the whole project's, not narrowed by the
other filters.

**Sort** in the gallery's header orders the renders as rendered (the default), newest
first, by seed, by prompt, starred first or kept first; the layouts and the keyboard follow
it. A render whose border is not one flat colour (scenery running off the edge, a backdrop
that shades) wears a **busy bg** badge, its title saying how much of the border is off the
main colour: edit's sampled key would leave some of it behind. **busy background N** in the
kept bar shows just those. The border is background-remover's `border_flatness`, measured
once per render on a small copy (`GET /generate/backgrounds.json`).

**Compare N** in the gallery's bulk bar, while two to four renders are selected, opens
them over the gallery. **Side by side** gives each a column with keep, discard, star and
its seed, and its prompt with the words the others lack marked; the arrow keys move
between columns, `k` keeps, `d` discards, `s` stars and `x` drops one from the
comparison. **Overlaid** lays two pictures over each other: a **slider** (drag the line,
or the split control), a **flicker** that swaps them twice a second (space pauses) and
their **difference**, where only what changed is lit; **keep A** and **keep B** keep from
there, and **next B** steps B through the rest of the selection. Escape goes back with
the selection as it was.

**Export N...** in the bulk bar (in the gallery and in the library) opens a dialog with
three ways out. **Download a zip** gives the selected images numbered so two runs'
`prompt-000_0.png` do not collide, with a `manifest.json` giving each one's prompt,
seed, star and tags. **Copy to a folder** writes the same files and manifest into a
folder you type, or choose in the system's window in the installed app (made if missing); a name already taken in it is kept and
the new file gets a number (`001_deer-2.png`, `manifest-2.json`), so exporting twice
loses nothing. **Contact sheet (PNG)** downloads the selected pictures
laid out on one image, drawn by
[`contact-sheet`](../../tools/contact-sheet/README.md): in a grid, each with its prompt and seed
under it (**columns**, 1 to 12, **tile**, 64 to 1024 px, and **under each**: prompt and seed, the
seed only, or nothing), or at **one scale**, cut-out figures on a line beside the one they are
**measured against**, to see who is taller. Clips and tracks are left
out, and the manifest the zip would carry rides inside the PNG as a text chunk named
`manifest`, so the download stays one file (`POST /library/export-contact`). **Send to the
build half** (the gallery only) is the same hand-off as
**build sprites**. In both outputs a file gone from disk is named under `skipped`
rather than failing the rest. A render's star is stored with it in `.asset-workbench/images.json`;
its tags are its assets row's in the game's catalog, made when the render is held, so they stay
the same whether the render is to review, kept or sent back. Library entries saved before marks
existed simply read as unmarked.

What is kept (the library, as the code and routes still call it) is in the same **assets**
place: every image kept in the open game; pick **generate** or a frame place on the rail to
go back. A search box
matches prompts, tags and project names (`project:` too); a sort (newest, oldest,
starred first) narrows the list;
a **file missing** toggle appears only when a saved file is no longer on disk, and
those tiles are dimmed and labelled. The star and tag bar, the bulk bar and the
viewer work as in the gallery, and the tag counts follow the search. The grid shows 120 at a time, with a button for more. The history
rail's kept rows open it.

Pipeline leaves only its choice (`pipeline.json`); prompts, render and keeping leave the rest
(`.asset-workbench/`, `renders/`, and the library index).

### The frame places

Renders become sprites without leaving the project. After **generate** (pipeline, prompts,
render) come the frame places on the rail: **edit** (with **pick**, reached from the set bar's
**this set ▾ › pick again…** or a clip's **pick frames from…**), **sheet** and **layers**
([build](../../docs/spec/sections/build.md)). Their pages are sprite-workbench's stages,
mounted in this one. They need a frame set, but not generate: with none, each opens a start
page with three doors (see **Import frames** below). The set bar over them names the open set.
**+ import…** brings frames in from outside (the same three doors); **this set ▾** acts on the
open one: **duplicate**, **mirrored copy…**, **rename set…**, **manage sets…** (the assets'
*frame sets* chip) and **remove set…**.

A set's frames have **versions** ([ADR 0004](../../docs/adr/0004-frame-set-versions.md)): v1
is the set's own folder, and every pick save, edit save and going back makes the next version,
a folder under `<output root>/versions/<set>/` that is never written again. Sheet and layers
read the current version; edit works on the one it started from. The frame set viewer in assets
lists them and makes an older one the current again.
Edit also sets the size the cutouts are saved at: a pixel-art size (256 to 16, or typed
in), or **art**, the size the art was painted at. The whole set shares one size, snapped to
its painted grid and trimmed to the sprite, and **saved size** shows a frame as it will be
written (sprite-workbench's README has the details).

**Build sprites.** Select renders in the gallery (click a tile, or shift-click for a range) and the bulk
bar offers **build sprites**. The sheet names the frame set, orders its frames
(prompt order, seed, or as selected), lists what will arrive, notes frames of
different sizes, and chooses where to land: pick, edit (cut out) or pack. A name
already used is refused unless you choose to add to the set (renders it already
holds are skipped) or replace it (the old set stays until the new one is
complete). The set is a copy in `<project>/frames/<name>/` (`frame_000.png`, ...
plus `frameset.json`, which records each frame's render id, seed, prompt, size
and marks); the renders themselves are never touched. A clip chosen on its own opens
the video import sheet instead (see **Import frames** below), with the clip in place of
the file's path and the set named after its prompt: its frames are decoded into the set,
whose `source` records the render id (`render_id` on `POST /build/frames/import`). Clips
chosen with pictures, or with each other, are left out with a word on why.
**Check they match** asks the describe pipeline about each render (3 to 32 at a time)
and the writer's model whether they show the same character, the way pick's likeness
check does for frames (`POST /generate/likeness`). Each frame gets **same** or
**differs** with what differs; **leave out** drops a render from the set before it is
built, and **put back** returns them. Descriptions are cached per render and pipeline, so
a render checked again (or grouped by look in the gallery) is not described twice.

**Import frames.** The build half works on its own. A frame set can also come from
**a folder of images** (copied in natural order, `frame_2` before `frame_10`) or
**a video** (decoded into frames, with an optional start, end and frame cap). The
start page offers both, as does **+ import…** in the set bar; on the open
page, **open and start from frames or video** lands on pick. The name, add and
replace rules are the same as for renders. A video import shows a progress card in the sheet (frames kept so far, time
elapsed) and a **stop** button; stopping discards the partial decode and adds
nothing. The set records where it
came from in `frameset.json` (`source`), and each frame has no render id.

**Duplicate and remove.** **this set ▾** → **duplicate** copies the open set unchanged as
`<set>-copy` (or `-copy-2`, the first name free) and opens it; the manifest's `source` is
`{"kind": "copy", "set": ...}` (`POST /build/frames/duplicate`). **remove set…** asks first,
with the counts of what goes: the frames, and the versions, cutouts, sprite sheet and animation
built from them (`GET /build/frames/footprint?name=`). Sheets and animations already saved to
the library stay, and so do sets made from this one; their **↩ from** button goes away.
`DELETE /build/frames/sets/<name>` does it, and the newest set left opens. A folder of frames
opened as it is can be mirrored but not copied or removed: it is yours, not the app's.

**Mirrored copy.** **this set ▾** → **mirrored copy…** in the set bar makes a flipped copy of the open set
as a set of its own (`<set>-left` by default): left to right for a walk facing the other way,
or upside down. Each frame keeps what it recorded (render, seed, prompt, marks) and names the
frame it mirrors (`mirrored_from`); the manifest's `source` says which set it came from. The
copy opens, with versions, cutouts and sheets of its own, and the name, add and replace rules
are the same as for any set (`POST /build/frames/mirror` with `name`, `flip`, `mode`, and
`source` to mirror a set other than the open one).

**Background removed, or resized.** On edit, **remove background** and **resize · new set**
never change the open set: they make a new one from it, with the page's brush work baked in,
and open it. Remove background keys the frame in view, or the checked ones, and copies the
rest as they are (`<set>-nobg`); resize takes every frame to the size chosen in the size
section (`<set>-64`, `<set>-art`); a taken name gets `-2` and on. Each frame names the one it
was made from (`derived_from`), the manifest's `source` says which set and how, and the item
history links the two ("background removed from", "resized from"). The set bar's
**↩ from <set>** opens the set it was made from, which is the way back
(`POST /build/frames/derive` with `op`, `frames`, and `knobs` and `indices` or `size`).

**The build pages.** A bar above them switches between the project's frame sets.
The first time a set is opened every frame is measured (for pick's near-duplicate
grouping), which takes a while on a big one; the progress strip shows
"measuring frames" with a count, a percentage, the time left and a clock until it
is done. If the count has not moved for 20 seconds the strip turns amber and says so.
They write under the project's output root (`<project>/out/` unless the project
was added with another). A pick or an edit saved is the set's next version, so neither
is ever refused; a sheet or an animation's preview file is, when it would overwrite an
earlier one. The page asks instead of failing: an inline bar under the set bar says
"deer-walk.png already exists ... Replace it?" with **replace** (the same save is
sent again, allowed to overwrite) and **keep the old one** (nothing is written).
The **replace without asking** switch in the set bar skips the question.
Saving a sheet or an animation records it in the library, and every build save
lands in the history rail (blue rows, with a **build** filter).

**Pixel snap** on pack: a render asked for pixel art is painted in soft blocks of
several screen pixels. **snap to the art's grid** finds the block size (or takes the
one typed in **pixel size**), takes one colour per block and packs the frames at their
true size; **colours** shares one palette between them, shown as swatches, and **keep
size** scales the clean pixels back up. The first frame is shown before and after, and
the small sheet is drawn larger with its pixels square (`pack-sprites --pixel-snap`).

**The loop seam** on animate: when the step from the last played frame back to the first
is much bigger than the steps between the others, the loop jumps there. The strip marks
the seam after its last tile, and a card shows the two frames with **show the seam**
(stand on the last frame, so ▶ is the jump), **play there and back** (turns boomerang on)
and **it is fine**.

**Layers** lays the project's other frame sets over an animation of the open set's sheet, a
sword on a deer's hand: each layer rides a point edit's anchors tool placed, keyed where it was
moved by hand, its frames lined up with the base's. Its way out is **make a set of it…**: every
composed position drawn into a new frame set, which opens in edit
(`POST /build/layers/make-set`). It no longer saves a composed animation file, and scenes are no
longer made from layers. The [compose spec](../../docs/spec/sections/compose.md) has the
document, the modes and the keys.

**Play from the sheet** on pack: **play** beside the preview animates the packed sheet itself,
each frame cut from it at the box the atlas gives and put back at its offset (as an engine
reading the atlas would), at the fps under the exports. A small copy of the sheet marks the
cell playing, and a line says whether every box lies inside the sheet in packing order and
how many trimmed frames were put back.

**Engine exports** on pack: ticking Godot, Aseprite or Unity under **also write, for**
writes that engine's file beside the sheet (`<set>.tres`, `<set>.aseprite.json`,
`<set>.png.meta`; see sprite-packer's README), as one animation whose name, fps and
loop sit under the switches. The save button counts them ("save sheet + 2 exports"),
the banner names them, and the library's copy gets them written again for its own name.

**Check likeness** on pick asks whether the frames show the same character. The
describe pipeline describes each frame (the picked ones when three or more are picked,
else all of them, up to 32), and the writer's model compares the descriptions, letting
pose and expression change but not face, hair, outfit, palette or style. Frames that do
not look like the rest are tagged **odd**, and the **odd ones out** filter beside pick's
knobs shows just those, each with what differs, **it is fine** and **unpick it**. A
reply not in the format asked for is refused, not guessed at. `POST /build/likeness`
takes `indices` and `workflow`, both optional; the check is recorded in the activity log.

**The assets** hold every kind: stills, clips, tracks, sheets and animations, with a filter and
a badge for each. Click a tile to see how it was made, with **open the frame set** and
**the renders** to go back to the project that made it. Tags and stars set on the renders
carry onto a sheet or animation built from them. A kept still keeps its render's settings,
so the viewer shows them. `GET /library.json?kind=` filters by kind; entries saved before
this read as stills.

**History.** Every item remembers what it was made from. The viewer (in the gallery and the
library) and the library's drawer show it as a chain: a clip's **start frame** was that still,
which was rendered **from the prompt** … ; a sheet was **packed from** a frame set, whose
frames were **7 frames of** a clip, whose start frame was a still. Each step is a card with a
snapshot, the workflow and seed, and how long ago; clicking it goes to that item, in this
project, another one (opened by its folder), the library or the build pages. Under the chain,
**made from this** groups what came of the item by how it was used ("start frame of 8 clips",
"kept as 1 still in the library"), each tile counting what was made from it in turn.

A link is recorded when the thing is made: a render whose pipeline takes a picture (each
`LoadImage` node's title names the role, e.g. "start frame"), **more like this**, keeping to
the library, building a set from renders, decoding a clip into a set, mirroring a set, and
packing or animating one (the pick and edit steps between are named). Links live in the
game's catalog (`<game>/.asset-workbench/catalog.sqlite3`), child to parent, and each made item
carries its own as `origin` too. Every item in a link keeps a snapshot (a small thumbnail in
`lineage-thumbs/`, its prompt, seed and workflow), so a parent that was removed from the
library, or a render that was deleted, still shows: as **gone**, or as
**no longer held** with **open the file** while the file is on disk. Items made before history
was kept have none. `GET /lineage.json?kind=render|library|frameset&id=&project=` answers with
the chain back and two steps forward; `GET /lineage/thumb/{name}` and `GET /lineage/file`
serve the snapshots and the files.

Under the page: `POST /build/frames/build` makes a set from renders,
`POST /build/frames/import` from a folder or a video, `/build/frames/open`
switches, `GET /build/state.json` is what the pages are mounted with, and
sprite-workbench's own routers answer under `/build/pick/*`, `/build/edit/*`,
`/build/pack/*`, `/build/animate/*`, `/build/compose/*` and the set's versions
(`/build/versions.json`, `/build/versions/{n}/current`). Its pages are this page's own modules, under
`ui/static/stages/build/`; their stylesheet is served scoped to them at `/build-ui/style.css`
(`.build-scope`, see `web/scopecss.py`).

Every route, with its body, its answer and its failures, is described in
[`workbench-api`](../../schemas/workbench-api/README.md), whose tests fail when
this server and that schema differ.

Not yet: building from library stills. The build pages have no "extract a video" step of their
own: the import above stands for it.

sprite-workbench no longer runs on its own (its last standalone version is tagged
`sprite-workbench-standalone`); the build pages are this app's, under `ui/static/stages/build/`.

## The catalog

Making and building answer "how do I get this asset"; the **catalog** answers "what does the game
need, and which of it do I have". It is a place in the rail of its own, and each game keeps its own:
switching the tab switches the characters, backgrounds and assets shown. Its tabs sit where a project's steps would. It has eight tabs. It is kept in
the game's `.asset-workbench/catalog.sqlite3`, made by the first change (the home's with no game open).

- **Coverage** — characters down the side, animations across the top. A cell is the lowest status
  among that animation's directions, with a square per direction under it, and a row ends in how much
  of what it requires is approved (direction slots, not cells, so a half-drawn walk cycle reads as half
  done). A click opens the cell in a drawer: pick the directions, set status, priority, frames, fps,
  size, a linked file and notes, and save them all at once. *Hide complete*, *must only* and a role
  filter narrow the rows.
- **Characters** — name, role (player, npc, enemy, boss), 1, 2, 4 or 8 directions, portrait, artist,
  licence, tags, notes. A character requires its **template**'s animations, plus the ones added to it
  and minus the ones removed; a template is live, so editing it in Setup changes every character that
  uses it. A removed requirement keeps any work already done: the row stays in the matrix, marked
  *extra*. **Make a variant** (Fox Girl - Ember) starts with its original's template, directions and role.
- **Line-up** — does every character stand as tall as it should and move at the same pace: the
  characters side by side, on one animation or every one.
- **Relations** — who is whose mother, sister, rival or mentor: the characters on one map, worked
  like a board.
- **Backgrounds** — areas (a level, a biome, a screen) down the side, layers across the top. A layer
  preset applied to an area makes one background to draw per layer; a background has a type
  (parallax, scene, tileset, skybox, overlay), depth, size, whether it tiles and a variant (night, rain).
- **Assets** — props, items, pickups, projectiles, UI, icons, effects: a tree of types you edit
  (Sprite › Prop › Furniture, each with the status a new asset starts as) and the assets filed under
  them. An asset may carry animations, edited as cells like a character's.
- **Gaps** — everything not approved, must before nice and missing before planned, by scope (the whole
  catalog, one character, one area, the assets). **Export hand-off** makes the artist's list as
  Markdown or CSV, grouped by character or area, with a preview before it downloads.
- **Setup** — the master list of animation types, the templates, the layer presets, and a backup of the
  whole catalog (download it as JSON; restoring over a catalog that has content asks first).

A status is `missing`, `planned`, `in progress`, `review` or `approved`; a required slot with no row is
missing without anyone having set it. A link points at a library entry or a frame set of the open game, from its own folder or a footage
folder (the link records the folder, and the picker groups the sets by source) and is never a copy: when its target goes, the link says so rather than disappearing. A character's
portrait shows as a picture beside its form, with a *starred* badge when the library entry is starred and a
button for the full-size viewer; the list shows it in place of the initials. *Change* opens a grid of large
pictures, starred ones first under their own heading, with a *starred only* filter; a click chooses (a blue
edge and a check), *use as portrait* links, and the corner button, Space or the viewer's own button show a
picture at full size first. Nothing
moves a status by itself; building a sheet does not approve anything. A change of status is kept in the
slot's history, shown in its drawer.

The catalog is the one part of the app kept in SQLite rather than JSON, because it is relational and
edited a cell at a time. It is built the way `novel-codex-service` is: SQLModel entities, a repository
over a session, and Alembic migrations (`src/asset_workbench/catalog/migrations/`). Nobody runs
Alembic: the migrations ship in the package and run when the file is first opened, so an older
file is brought forward, and a file from a newer app, or one that is not a database, is refused (409,
naming it) and left untouched. An upgrade lands whole or not at all, after a copy of the file to
`backups/catalog-<revision>.sqlite3` beside it (one per revision, the last one made; the audit file's
likewise, `audit-<revision>.sqlite3`). A refused file's message names the newest copy this version can
open, when there is one: it lacks what changed since. A game's catalog is in the game's own folder, so
a branch with a new revision upgrades it whatever `ASSET_WORKBENCH_HOME` says. To write a revision after
changing an entity (`AUDIT=1` for the audit file's):

```powershell
task workbench:revision MSG="what changed"
```

and check the new file in `migrations/versions/`; a test fails if the entities and the migrations
describe different schemas. [`spec/catalog.md`](../../docs/spec/catalog.md) is the spec.

## Settings

| Setting             | Meaning                                                                                                        |
| ------------------- | -------------------------------------------------------------------------------------------------------------- |
| `comfy_host`        | the address of the ComfyUI host in use (default `http://127.0.0.1:8188`); `https://cloud.comfy.org` renders on Comfy Cloud, with a key, while that feature is on |
| `comfy_hosts`       | the saved ComfyUI hosts (`[{id, name, url}]`), settings › ComfyUI; one is in use, `comfy_host_id`, and putting it in use writes `comfy_host` |
| `llm_connections`   | the saved LLM connections (`[{id, name, provider, base_url, model}]`), settings › LLM; one is in use, `llm_connection_id`, and putting it in use writes `llm_provider`, `llm_base_url` and `llm_model` |
| `llm_provider`      | the provider of the connection in use: `local`, `openai`, `anthropic`, `deepseek`, `glm`, `togetherai`, `custom`       |
| `llm_base_url`      | the provider's endpoint (filled from the provider, editable; Anthropic's has no `/v1`)                         |
| `llm_model`         | the model the endpoint serves                                                                                  |
| `llm_timeout`       | seconds one request to the writer may take before it counts as unreachable (default 120; edit `settings.json`) |
| `llm_models`        | what a model can do, as you say it (`{provider: {model: {tools?, sees?, temperature?, thinking?, context?, max_output?}}}`), over `model_catalog.json` and the provider's listing; a refusal of tools is written here |
| `llm_tested`        | each saved connection's last test (`{connection id: {ok, at, model, base_url}}`; a connection seeded from an older file has its provider's id), written by settings › LLM's *test*; the board chat offers only providers whose test passed |
| `search_tested`     | each web search provider's last test (`{ok, at, reads, address, detail}`), written by settings › web search's *test*                                           |
| `voice_address`     | where the voice server, smidja-voice, answers (default `http://127.0.0.1:8645`); settings › voice server, while voices are on |
| `voice_folder`      | the copy of smidja-voice *start it* runs there; what it prints goes to `voice-server.log` in the home          |
| `check_every`       | how often each connection is asked whether it answers (`{check id: minutes}`, 0 only at the start), only where it differs from the default; settings › connections (docs/spec/checks.md) |
| `target_model`      | default formatting rules: `qwen` or `h3`                                                                       |
| `workflow_dir`      | folder of API-format workflow templates; read as typed (`~`, quotes round it, `%NAME%` or `$NAME`)             |
| `library_path`      | folder kept images are copied into; read as typed, like `workflow_dir`                                         |
| `describe_workflow` | the text pipeline describe and refine start on (a preset ref; unset = first)                                   |
| `open_browser`      | whether a launched workbench opens a tab                                                                       |
| `show_log`          | whether the title bar shows the log dock's button (settings › log); the trail is kept either way               |
| `update_check`      | how often the latest release is asked for: `day`, `start` or `never`                                           |

Every setting is described once, in `src/asset_workbench/settings_registry.py`:
its default, the check a change goes through, and where it is kept, `settings.json`
or the OS keyring. Loading the file, validating `POST /settings` and the body that
route accepts are all read from it, and so is the settings dialog: a setting given
a `section`, `label` and `kind` (text, folder, choice, switch) gets its row there,
drawn with the shared control its kind names. A new setting is one entry there,
its words in `schemas/workbench-api/.../settings.yaml` (a test fails until they
agree) and the Czech of its label and hint in `ui/static/lib/locales/cs/`.

The LLM key is the one setting kept in the keyring: it lives in the operating
system's credential store (Windows Credential Manager, macOS Keychain, the Secret
Service on Linux) under the `asset-workbench` service, one entry per provider
(`llm:<provider>`; a Custom connection's per address, `llm:custom@<base url>`), so `settings.json`
carries no secret and a screen-share or a copied response cannot leak one. The
API never returns a key; the page is told only which providers have one set. Set
or clear it from the page. A stored key is only ever sent to the URL it was saved with or the
provider's own: testing a different, unsaved base URL needs the key typed in the
form, so a mistyped or hostile URL cannot carry a stored key off the machine.

Comfy Cloud is experimental and off until turned on in settings › features (`comfy-cloud`):
written from its published API, it has not been tried against the real cloud. While it is off,
settings › ComfyUI has no key row, no key is sent to any host (one already stored stays in the
keyring, unused) and a host that asks for one has simply failed (`upstream.comfy`). While it is
on, a hosted ComfyUI's key (`comfy_api_key`; Comfy Cloud at `https://cloud.comfy.org`) is kept the
same way, one entry per host (`comfy:<host>`), set in settings › ComfyUI under the host. Every
call to ComfyUI carries the key stored for the host in force, as `X-API-Key`, and no other host
is sent it: change the host and the key stays behind. The answer says only whether the host kept
now has one (`comfy_key_set`). A host that will not take it is `comfy.key_refused` (or
`comfy.key_needed` when none is stored), not ComfyUI being offline. What Comfy Cloud does
differently from a ComfyUI of your own is comfy-batch's to know
([its README](../../tools/comfy-batch/README.md#comfy-cloud)).

### LLM providers and models

The providers settings › LLM offers are data, `src/asset_workbench/providers.json`
(`{id, label, api, base_url, default_model, needs_key}`), read by
[workbench-llm](../../libs/workbench-llm/README.md)'s `ProviderRegistry`. `api` is the wire
format: `openai` (chat completions; every provider but one, and **Custom**) or `anthropic`
(Anthropic's messages API, whose base URL has no `/v1`). `services/llm_models.py:built` makes
the PydanticAI model for it (`OpenAIChatModel` or `AnthropicModel`), and `describe_failure` in
`services/llm_service.py` words either SDK's errors. A new OpenAI-compatible provider is one
entry in `providers.json` and its id in `settings.yaml`'s provider enum; a new `api` (Gemini is
the one put off) is a value in workbench-llm's `Api`, its `ModelSource`, and a branch in
`built`.

What a model can do is written down once, `src/asset_workbench/model_catalog.json`
(`{read, models: [{match, provider?, label?, tools?, sees?, temperature?, thinking?, context?,
max_output?, note?, source}]}`), read by workbench-llm's `ModelCatalog`. `match` is a regex
searched in the model id; every entry that matches is laid together, a provider-scoped one and
an earlier one winning. The words are `yes`, `no` or `unknown`; `context` and `max_output` are
tokens. `services/model_service.py` lays it under the provider's own listing (Anthropic's says
each model's window and whether it sees and thinks) and settings.json's `llm_models`, so a
person's word wins. What follows from it:

- `sees: yes` is the only way a model is shown the board's pictures (`view_picture`);
- `temperature: no` means `Completer` and the connection test send no sampling settings
  (every Claude on Anthropic's API, OpenAI's o-series and GPT-5 refuse them);
- `tools: no` makes the board chat ask the model to write its tool calls as text rather than
  call them (a refusal of tools is remembered into `llm_models`).

A new model family is an entry with its `source` (a page saying so) and, when it sees, a case
in `tests/llm/test_anthropic_and_capabilities.py`; keep the provider's own claims first and the
general patterns last, and raise `read` when you re-check the file.

### Opening an image in another program

A render in the gallery, an image in the library, the viewer's foot and a frame in the pick
grid carry a small **open in** icon. It starts one of the programs the server knows on the
image: **Aseprite**, **GIMP** and **Krita** are built in, on Windows **Clip Studio Paint**,
**Photoshop** and **Paint.NET** too, and any other is a few lines in `editors.yaml` in the workbench
home. The server looks for each when it starts, in the Windows registry's App Paths, in the
folders the program is said to install into (under Program Files and the local Programs folder; on
Linux in `~/.local/bin`, `~/bin`, `~/Applications`, `/opt` and Flatpak's; and under
any `search_dirs` of your own), in Steam's libraries and on `PATH`; settings ›
**programs** lists what was found and where, shows or hides each, scans again, and
takes a path for one installed somewhere unusual.

`editors.yaml` is yours to edit; the workbench writes a commented starter on first start and
never writes it again, and reads it on every scan (the **detect** buttons), so no restart:

```yaml
search_dirs:                 # looked in for every program, besides Program Files and the like
  - D:\Tools
programs:
  - name: Affinity Photo     # the id is made from the name; a built-in's name replaces it
    exe: Photo.exe
    search_dirs:             # globs under each search root, or absolute; on Windows one ending
      - Affinity/Photo*      # in .exe is a whole file glob
    args: ["{file}"]         # optional; {file} is the copy
    mark: Af                 # optional badge text
```

A folder there is written as you would type it: `~` and `$HOME` on Linux, `%USERPROFILE%` on Windows.
What the app knows of the programs (which there are on a system, their files and folders) is
`platforms/`'s `Programs.known`; what each opens is `CATALOGUE` in `features/core/editors.py`. On Linux a
program is a file that is marked as executable.

A mistake in it never stops the workbench: the entry is skipped and settings › programs says why.

- Only the programs found, and shown, are offered. With none, there is no icon. With one,
  the icon opens it; with several it opens a list, and the one used last is where the list
  opens, so Enter repeats it.
- The program is started on a **copy** in `opened/` in the workbench home, never on the
  image's own file, because a program saving over a render would leave the gallery's cached
  thumbnail and the item's history telling a different story. The newest 50 copies are kept.
  What is made there is the user's to bring back (import it as a frame set or a folder).
- A choice made in settings (a path, a switch) is kept in `editors.json` in the workbench home. The editor used
  last is one of the page's remembered choices (`editor.last`).
- `GET /editors.json`, `POST /editors/{id}/scan`, `POST /editors/{id}/path`,
  `POST /editors/{id}/shown` and `POST /editors/open` in the API. An image is named by what the
  page knows it by (a render's or library entry's id, a pick frame's position), never by path.

### What the page remembers

The choices made on the pages are kept too. These include generate's size, kept one for
pictures and one for clips, and images per prompt and the seed strategy. The gallery's sort,
layout and kept filter are kept, and so are the build sheet's order, pick's knobs, edit's
background-removal settings and save size, and the pack and animate knobs. Each choice is written twice:

- to `preferences.json` in the workbench home, shared by every project;
- to `.asset-workbench/preferences.json` in the open project.

A project's own choice wins. A project that never made one starts on the last one made
anywhere. On generate, a project's last render comes between the two: its size is used before
the shared one. Which set to add to or replace, the prompts step's add or replace, and a
video's range are chosen each time.

Saved palettes are kept once for every game, in `palettes.json` in the workbench home
(generate's palette fold, every colour box, the board's *save as palette…*, settings ›
palettes).

Forges imported for the writer (settings › LLM › *import forge…*: prompt-forge's rules for one
target model, a `.md` file) are kept once for every game too, as `forges/<id>.md` in the
workbench home, and offered wherever the target model is chosen.

The choices that belong to no project are written to the home file only: the theme, the
history pin, the prompts place and the catalog tab. They live on the server rather than in
the browser, because the page is served on a free port by default and a browser keeps its
storage per port.

## Local only

The server binds to `127.0.0.1`, and it also refuses what binding alone does not
stop. A request whose `Host` is not `127.0.0.1`, `localhost` or `[::1]` gets a
403 (that is DNS rebinding: a web page reaching the server under its own name),
and so does any write whose `Origin` is a different site. `comfy_host` and
`llm_base_url` must be `http://` or `https://` URLs. One render runs per project
at a time; another waits its turn in the render line.

## Output

Under each project folder (for a folder that holds `project.godot`, under its `smidja/`, which
holds a `.gdignore` so Godot skips it; see
[ADR 0006](../../docs/adr/0006-a-game-inside-its-godot-project.md)): `renders/` (one
`run-<time>/` folder per render, each with its images and `comfy-batch`'s
`manifest.json`), and `.asset-workbench/`, the workbench's own state, in the way of an
IDE's settings folder: `prompts.json` (the saved batch; **export** on the prompts page downloads
the same file for `forge-prompts` and `comfy-batch`, with its `references/...` paths still relative
to the project, so a reference picture does not travel with it), `images.json` (the index that lets a reopened project show its
images and their parameters again), `recipe.json`, `pipeline.json`, `looks.json`,
`render_queue.json` (the render line: what is running and waiting, the last few that ended,
and for each started render how it is made and where each image stands, so a restart can
resume it), `recipe_runs.json` (the
recipes line, the same shape, each run with what its steps answered), `recipes.json` (the
recipes the game saved) and `references.json` (which library entry each copy in `references/`
is, so a render made from one is linked back to it in the item history).
Kept images are copied into the library folder and indexed, with saved prompts, styles and
searches, in the game's catalog (`<game>/.asset-workbench/catalog.sqlite3`), and so is what was made
from what, with its snapshots in the game's `lineage-thumbs/`. Every thumbnail the page is shown
(a picture's, a clip's first frame, a track's waveform) is made once and kept in the
`.asset-workbench/thumbs/` of the game that holds the picture, or the home's for a picture in no
game, so a restart reads a few KB per picture instead of decoding each one again; the browser
keeps them too and asks with their ETag, a 304 when nothing changed. A re-rendered picture gets a
new one; the disk place's *Thumbnails* rule clears them all, and they are made again on use. The activity log behind the rail
(prompts saved, batches rendered, images kept) is in the home's `~/.asset-workbench/catalog.sqlite3`,
so the games page's calendar counts every game. A Godot game's art goes in the project's art folder
(`art/` unless the game › Godot tab says another), where *sync to Godot* writes the sheets,
SpriteFrames and levels; `.asset-workbench/godot.json` keeps that folder and the last sync.
Projects and settings live in
`~/.asset-workbench/` too (moved by `ASSET_WORKBENCH_HOME`).

The **history** button in the title bar opens a rail listing those recent events
newest first, grouped by day. It is closed until you ask for it and then takes no
width: it opens as a drawer over the right edge of the stage, and Escape, a click
outside it or its close button shuts it. **Pin** (in the rail's header) docks it
beside the stage instead, so the stage gives up its width, and that choice is
remembered; the button then un-docks it. The button carries a count of events newer
than the last time the rail was open for that project (a project opened for the first
time starts at zero), and a pulsing blue dot while a render or prompt-writing job of
this page is running. The counters at the top (all, prompts, renders, kept) are also
the filter. A running job is pinned above the history with its progress and a stop
button. Render rows show thumbnails of their images and a chevron that expands the
workflow, seed and count; a prompts row quotes the first prompt written. Each row
jumps back to the stage that produced it, except a render row, which opens that
batch's images (the event records their ids). The images are held in memory only, so
after a restart an old render row says they are gone.

## As a library

The stages are plain Python, driven by whatever client you hand them:

```python
from asset_workbench import Studio, model_prompts
from prompt_forge import Client

studio = Studio("my-sprites")
studio.prompts.generate(
    Client(model="qwen2.5:14b", base_url="http://127.0.0.1:11434/v1"),
    anchor="a 2D pixel art sprite of a deer",
    idea=None,
    count=8,
    target_model="qwen",
    axes=[],
    model="qwen2.5:14b",
    base_url="http://127.0.0.1:11434/v1",
    temperature=0.9,
    prompts=model_prompts.render,
)
```

`serve_studio(...)` and `studio_server(...)` start the web app. The latter also
takes `projects_path`, `gallery_path` and `settings_path` to keep its state out
of `~/.asset-workbench/`, `key_store` for an in-memory stand-in for the keyring,
and `llm_builder` and `comfy_factory` for injecting fake clients, which is how
the tests run the whole stack with no backend.

## The page's source

`src/asset_workbench/ui/static/` is Preact, its modules `.ts`/`.tsx` (the Czech words under
`lib/locales/` are `.js` data). esbuild compiles each `.ts`/`.tsx` alone into
`ui/compiled/` (untracked; `ui/pagebuild.py`), which the server serves at the `.js` path the
imports name; the server compiles on start when a source changed (it needs node then), and
`task workbench:page:watch` compiles on every save. Its modules sit in
layers that import one way, `lib/` (hooks, the server client), `ui/` (generic widgets,
icons, the banner), `state/` (the job provider), `shared/` (lightbox, marks, job panel and
the build hand-off, used by more than one stage), `stages/` (one per step; `stages/build/`
holds the build pages' shell, `stages/assets/` the assets place, `stages/catalog/` the catalog's
tabs) and `panels/` (activity, settings, the log, ctrl+K, and the other places that are not steps:
board, recipes, prompts, levels, story, sound, game, the guide), under `app.tsx` and its `app/`.
[`spec/preact-structure.md`](../../docs/spec/preact-structure.md) explains the layout and where a
new file goes; `tests/ui/test_ui_layers.py` fails on an import that points the wrong way.
[`spec/component-catalog.md`](../../docs/spec/component-catalog.md) says which shared component a
control should be, [`spec/ui-components.md`](../../docs/spec/ui-components.md) the contract a
reusable one keeps (props, keyboard, roles, placement).

## Tests

They run in Docker, from the root (what follows the project goes to `uv run pytest`):

```powershell
python scripts/docker_tests.py apps/asset-workbench                      # everything
python scripts/docker_tests.py apps/asset-workbench --ignore=tests/e2e   # the fast suite, no browser
python scripts/docker_tests.py apps/asset-workbench tests/e2e            # the browser tests only
```

There are two suites, in separate folders ([`tests/README.md`](tests/README.md) says which a new
test belongs in, and how to run what a change touches). The regular tests in `tests/` run the library and the server over HTTP and
need no browser. The e2e tests in `tests/e2e/` (marked `e2e`, so `-m "not e2e"` also skips
them) drive the real page in Chrome through
[pytest-playwright](https://playwright.dev/python/), a dev dependency of this project
only. `tests/e2e/core/test_page_smoke.py` selects renders, builds sets, imports a folder or a video,
answers the replace question, and checks the library, the rail's layout, the activity log,
the generate page's latest run and retry, and jobs that run side by side;
`test_journey.py` runs one whole journey (folder of images to a packed sheet in the
library) in the light and the dark theme. Playwright uses the Chrome or Edge already
installed rather than downloading its own (`playwright install` is not needed, and
may be blocked by a TLS-inspecting proxy); set `CHROME` to pick one. The e2e tests are
skipped when no such browser is found. A page test's `page.problems` lists every
console error, uncaught exception and failed request, so a silent 404 fails it.

Offline: the suite brings the real app up on a picked port but injects a fake LLM
completer and a fake ComfyUI client, so the generate steps, the save flow, and the
library are exercised end to end with no network, no model, and no ComfyUI.
