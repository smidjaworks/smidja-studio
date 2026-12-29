<p><img src="src/asset_workbench/ui/static/logo.svg" alt="Smidja Studio logo: a pixel anvil with a blue gem and sparks" width="64" height="64"></p>

# Smidja Studio (asset-workbench)

The asset forge. Smidja Studio is the app's name; `asset-workbench` stays its code name
(the folder, the package, the command and the `.asset-workbench/` data folders). The logo
and icon are in `branding/smidja-studio/`.

Generate game assets in the browser. Write a batch of variation prompts with an
LLM, render them all through ComfyUI, and keep the ones worth keeping, all
on one localhost page, the same work the `prompt-forge` and `comfy-batch`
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

Generate is one place of the rail with three steps, **pipeline**, **prompts** and **render**; what
they make waits in the **assets** place to be reviewed. This is the outline. Each step's own spec
says all of it, and the guide says it for whoever uses the app
([generate](../../docs/guide/src/app-generate.md), [prompts](../../docs/guide/src/app-prompts.md),
[assets](../../docs/guide/src/app-assets.md)).

**Tabs** over the steps hold several setups side by side, each with its own pipeline, prompts and
render settings; they share the game's one render line.

1. **Pipeline** ([spec](../../docs/spec/sections/generate.md#pipeline-step)): the ComfyUI workflow the
   tab renders with, chosen from the game's own (`<game>/pipelines/`), everywhere's (the
   `workflow_dir` setting, `~/.asset-workbench/workflows` by default) and the bundled starters
   (`src/asset_workbench/starters/`). Each says its kind (image, video, audio or text), read from its
   output nodes, and what this ComfyUI lacks to run it. Importing, copying, setting a kind by hand and
   removing are the game place's *pipelines* tab (**manage pipelines…**). The first tab's choice is
   kept in `.asset-workbench/pipeline.json`.
2. **Prompts** ([spec](../../docs/spec/sections/prompts.md)): a table of prompts under one line for the
   writer (what to write about, the target model, how many). The write button says what it does:
   *write*, *add*, *refill* the culled ones or *replace all*. A pipeline that starts from a picture is
   written for from pictures (**choose pictures…**); **from an image** has the describe pipeline read
   one into words; **+ my own** adds your own, one or a pasted list. A row is edited in place,
   rewritten, refined in rounds or rendered on its own. Everything is saved as you edit, to the tab's
   `prompts.json`. **saved prompts** opens the game's library of prompts and styles, and the head's ⋯
   has **add all to saved prompts** and **add kept to saved prompts**.
3. **Render** ([spec](../../docs/spec/sections/generate.md#generate-step)): the source pictures the
   pipeline takes, the size, seeds and images per prompt, and the workflow's own parameters, read from
   its graph (**add a parameter…** brings in any other). A character of the catalog, a palette and a
   sweep over one or two settings are folds of their own. The bar at the bottom says how many renders
   a click makes, about how long they take, and what is still missing.

**The render line.** Every render goes through one line per game on the server
(`features/make/render_queue.py`, `/renders`), one at a time in the order asked, and so does the other
work ComfyUI does (describing a picture, splitting a level). The page only watches: a reload, a dropped
connection or another place leaves it going. It can be paused, stopped now or after the image it is on,
and retried; a render a restart cut short opens the line paused, and **resume** makes just the images
that were left. It is kept in `.asset-workbench/render_queue.json`. The jobs page (`#/jobs`) shows it
beside every other long job.

**Reviewing** ([spec](../../docs/spec/sections/assets.md)): generate ends on **review N in assets →**.
In assets a render is *to review* until it is kept or dropped. **keep** is saving: the picture is copied
into the library folder and indexed in the game's catalog. Assets are searched, filtered, starred,
tagged, compared (**compare N**), sorted by the look they show, exported (a zip, a folder or a contact
sheet) and sent on to the frame places with **build sprites →**. The routes and parts of the code still
call this place the gallery (renders) and the library (what is kept).

### The frame places

Renders become sprites without leaving the project. After **generate** (pipeline, prompts,
render) come the frame places on the rail: **edit** (with **pick**, the other mode of the set
bar's **pick | edit** switch, where a clip's **pick frames from…** lands), **sheet** and **layers**
([build](../../docs/spec/sections/build.md)). Their pages are sprite-workbench's stages,
mounted in this one. They need a frame set, but not generate: with none open, each offers the sets
closed lately, else a clip to pick frames from, a frame set to open and a folder to import. The set
bar over them names the open set. **+ import…** brings frames in from outside (a folder or a video);
**this set ▾** acts on the open one: **duplicate**, **mirrored copy…**, **rename set…**, **manage sets…** (the assets'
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
set bar's **+ import…** offers both; the game menu's **start from frames or video…** starts a new
game from them. The name, add and replace rules are the same as for renders. A video import shows a progress card in the sheet (frames kept so far, time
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

**Background removed, or resized.** On edit, **remove background · save v<n>** and
**resize · save v<n>** keep the result, with the page's brush work baked in, as the set's next
version; the caret beside the button replaces the current version instead. Remove background keys the
frame in view, or the checked ones, and copies the rest as they are. Its caret's **save as a new
set…** makes a set of its own instead (`<set>-nobg` offered): each frame names the one it was made from
(`derived_from`), the manifest's `source` says which set and how, the item history links the two, and
the set bar's **↩ from <set>** opens the set it was made from (`POST /build/frames/derive` with `op`,
`into`, `frames`, and `knobs` and `indices` or `size`).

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
  *extra*. **a variation…** (Fox Girl · Ember) is the same character in another form: it shares its base's
  template, directions and role, and follows its animations until it has its own.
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
  catalog, one character, one area, the assets). **hand-off…** makes the artist's list as
  Markdown or CSV, grouped by character or area, with a preview before it downloads.
- **Setup** — the master list of animation types, the templates, the layer presets, and a backup of the
  whole catalog (download it as JSON; restoring over a catalog that has content asks first).

A status is `missing`, `planned`, `in progress`, `review` or `approved`; a required slot with no row is
missing without anyone having set it. A link points at a library entry or a frame set of the open game, from its own folder or a footage
folder (the link records the folder, and the picker groups the sets by source) and is never a copy: when its target goes, the link says so rather than disappearing. A character's
portrait shows as a picture beside its form, with a *starred* badge when the library entry is starred and a
button for the full-size viewer; the list shows it in place of the initials. *Change* opens a grid of large
pictures, starred ones first under their own heading, with a *starred* filter; a click chooses (a blue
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
| `pipeline_hosts`    | the saved host a pipeline runs on when it is not the one in use (`{pipeline: host id}`)                        |
| `llm_connections`   | the saved LLM connections (`[{id, name, provider, base_url, model}]`), settings › LLM; one is in use, `llm_connection_id`, and putting it in use writes `llm_provider`, `llm_base_url` and `llm_model` |
| `llm_provider`      | the provider of the connection in use: `local`, `openai`, `anthropic`, `deepseek`, `glm`, `togetherai`, `custom`       |
| `llm_base_url`      | the provider's endpoint (filled from the provider, editable; Anthropic's has no `/v1`)                         |
| `llm_model`         | the model the endpoint serves                                                                                  |
| `llm_timeout`       | seconds one request to the writer may take before it counts as unreachable (default 120; edit `settings.json`) |
| `llm_models`        | what a model can do, as you say it (`{provider: {model: {tools?, sees?, temperature?, thinking?, context?, max_output?}}}`), over `model_catalog.json` and the provider's listing; a refusal of tools is written here |
| `llm_tested`        | each saved connection's last test (`{connection id: {ok, at, model, base_url}}`; a connection seeded from an older file has its provider's id), written by settings › LLM's *test*; the board chat offers only providers whose test passed |
| `search_tested`     | each web search provider's last test (`{ok, at, reads, address, detail}`), written by settings › web search's *test*                                           |
| `search_provider`   | who answers the board chat's web search: `tavily` (the default) or a smidja-search service of your own; settings › web search |
| `search_api_key`    | Tavily's key; in the OS keyring, never in the file                                                             |
| `search_address`    | where the smidja-search service answers                                                                        |
| `search_service_key` | that service's key, when it asks for one; in the OS keyring, never in the file                                 |
| `voice_address`     | where the voice server, smidja-voice, answers (default `http://127.0.0.1:8645`); settings › voice server, while voices are on |
| `voice_folder`      | the copy of smidja-voice *start it* runs there; what it prints goes to `voice-server.log` in the home          |
| `check_every`       | how often each connection is asked whether it answers (`{check id: minutes}`, 0 only at the start), only where it differs from the default; settings › connections (docs/spec/checks.md) |
| `target_model`      | default formatting rules: `qwen` or `h3`                                                                       |
| `workflow_dir`      | folder of API-format workflow templates; read as typed (`~`, quotes round it, `%NAME%` or `$NAME`)             |
| `library_path`      | folder kept images are copied into; read as typed, like `workflow_dir`                                         |
| `import_kinds`      | which files **import…** and a drop on assets take: `pictures`, `sounds` (both by default)                      |
| `import_list_first` | whether a dialog lists the files before anything is imported (default off)                                     |
| `describe_workflow` | the text pipeline describe and refine start on (a preset ref; unset = first)                                   |
| `render_backdrop`   | the background colour asked for behind a new sprite, so it is easy to remove; settings › ComfyUI               |
| `tile_parts`        | what a tile says under its picture, in assets and in the pickers                                               |
| `viewer_sections`   | the viewer's sections and tabs, in assets and in the pickers                                                   |
| `viewer_open`       | which of the viewer's sections are open when it opens                                                          |
| `grid_rows`         | the rows `tile_parts` and `viewer_sections` had when the file was written, so one added since starts at its default; written by the app |
| `studio_region`     | where the studio is, `eu` (the default) or `elsewhere`, for what a model's licence allows there; game › licences reads it |
| `features`          | the features switched away from their defaults (`{id: bool}`); settings › features                             |
| `model_prompts`     | your edits to the model prompts (`{id: text}`); settings › model prompts                                       |
| `open_browser`      | whether a launched workbench opens a tab                                                                       |
| `show_log`          | whether the title bar shows the log dock's button (settings › log); the trail is kept either way               |
| `keep_transcripts`  | whether each turn of the board chat with its model is kept word for word in `audit.sqlite3` (default on)       |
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
