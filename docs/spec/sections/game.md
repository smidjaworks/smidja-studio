# Game (the place)

## Purpose
The open game's plumbing in one place: what it takes on disk, the ComfyUI pipelines it can use and
whose they are, the footage folders it reads, its one vocabulary of tags, and what the models behind
the files in its game folder let it do. What holds for every game (ComfyUI host, the LLM,
programs, the look, the log) stays in the title bar's settings.

## What the person sees
- A **place** at the foot of the rail, apart from the making places (*game*, an item of
  `lib/nav.json` with `"group": "foot"`), route `#/game`, the tab in `?tab=` (`disk` is the default; the old `#/disk` lands
  here). `panels/game.tsx`: a `PageHead` and `Tabs`.
- **disk**: the [disk](disk.md) table and prune.
- **pipelines** (`shared/pipelines_table.tsx`, canvas 2026-10-24 4A): one table, a row per preset:
  name, kind, *whose* (`this game`: its `pipelines/` folder; `everywhere`: the workflow folder in
  settings › comfyui; `starter`: bundled, read-only), whether this ComfyUI can run it, what it is
  *used for* (generate, when chosen; describe, for a text one). A row offers *copy into this game* /
  *copy everywhere* (a starter: *add to this game* / *add everywhere*; never into a scope that has
  one of that name), *treat as* (the kind by hand) and *remove…* ([remove dialog](../component-catalog.md)).
  The tool row filters by kind and imports into this game or everywhere. Generate's pipeline step
  only chooses, and its *manage pipelines…* opens this tab. The note under the table credits the
  starters to Comfy Org's workflow templates (`shared/starter_credit.tsx`; settings › models says it too).
  - **One graph once per scope**: an import or a copy of a graph the scope already holds, under
    any name and in any key order, is refused (`pipeline.exists`, *this pipeline is here already
    as flux.json*) and nothing is written. Only the scope imported into is compared, so a preset
    can be in this game and everywhere. A different graph whose name is taken still comes in as
    `<name>-2.json`. Both of ComfyUI's saves are taken: an API export is
    copied as it is, a plain save kept as the API graph it makes (comfy-batch's `convert.py`), with
    the names its author gave in `_meta.shared`. One from an older ComfyUI is read with ComfyUI's
    node info, and refused while that does not answer (`pipeline.needs_comfy`), when it lacks a node
    (`pipeline.nodes_unknown`, naming it) and when a node's values cannot be named for certain, a
    choice whose saved option is gone for one (`pipeline.node_unreadable`, naming the node):
    nothing is guessed or dropped unsaid. The settings a choice brings (*Save Video*'s format) are
    read in their places, and a required one the node was given since gets its default. A node only ComfyUI's page resolves (Set/Get, *Anything
    Everywhere*) is refused by name the same way; the page's helpers that change nothing in the
    render are left out. No workflow at all is `pipeline.not_api_format`. Each names *Save (API
    Format)*.
  - **A copy brings what was said by hand**: a preset copied into the other scope (a starter too)
    keeps its kind, the inputs its prompt and lyrics go to and the ComfyUI it runs on
    (`_say_as_of`). A file imported from elsewhere starts from none of it, whatever preset had its
    name before.
  - **Can this ComfyUI run it** (`check_graph` in `services/comfy_service.py`): every node class
    against ComfyUI's node info, and every choice input set to a literal (a checkpoint, a LoRA, a
    VAE, a sampler) against the list that info offers, both spellings of a choice read
    (`combo_options` in `media_knobs.py`), and every input a node must be given that the graph gives
    nothing to (`unset`), on the nodes something saved is made from. The cell says *all N nodes*, or
    a `LacksBadge`: the one thing missing, or the counts (*missing 2 nodes · 1 file · 1 input*),
    each named in its title. Offline,
    *not checked*, and nothing is claimed missing.
  - **runs on**: while more than one ComfyUI is saved, a column with the ComfyUI each pipeline runs
    on ([generate](generate.md#which-comfyui-a-render-goes-to)). Each is then checked against its
    own, the column's head is *it has the nodes*, and one whose ComfyUI does not answer is *not
    checked* alone.
  - **On import** the answer carries the same check for the new file (`check`), and the toast
    says what this ComfyUI lacks (a warning; the file is imported either way), or that it was not
    checked because ComfyUI did not answer.
- **footage sources**: the folders the game reads (`shared/games.tsx` `SourcesPanel`; *remove…* on a
  footage folder asks with the `RemoveDialog`, the sets it stops listing as its table and, when
  the game's catalog links to any of them, how many links then count as gone (`used` on a listed
  source, `catalog_links.links_into`), in the warning colour; the set bar's
  *+ add footage to <game>…* opens the same as a dialog). A footage folder not found here (moved, or a path
  of another system's; `missing` on a listed source, `sources.is_missing`) is a missing row
  (`ListRow` `className="missing"`: a warn left edge, *not found here* in warn) with *choose…*: the
  folder field opens where its path is asked (the system's window in the desktop window), and *read
  it from here* calls `POST /sources/relocate`, which keeps the row's id and label, reads the new
  folder, and moves every path kept under the old place there (the game's state files and catalog,
  the home's catalog, the folder's own `out/`), said as a done toast with how many paths moved.
  Refused while a render or a job runs (`busy`).
- **tags** (`shared/tags_tab.tsx`, `TagsTab`; tags canvas 2026-10-31, board 10,
  https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS): the game's one vocabulary of tags, drawn as the pipelines tab. Every tag
  the catalog's items, the assets, the saved prompts and the renders carry is a row: the tag, *also
  written as* (its old spellings), then how many carry it in each store (catalog, assets, prompts,
  renders), most used first. The tool row has a search (over the tags and their old spellings), a
  `Segmented` *all N / look alike N / used once N* and *+ new tag…* (a `NameDialog`; the tag is a
  row marked `made`, kept until something carries it and after).
  - **Look alike** (`catalog/tag_words.py`, no model): two tags that are the same once spaces,
    hyphens and underscores are taken out and a simple plural is made singular (`pixel-art`,
    `pixelart`, `pixel art`; `robe`, `robes`). The most used one keeps its row with a `badge warn`
    *N look alike* (the others in its title), *merge N into <tag>* (`btn tonal small`) and *not
    the same*, which records the pairs (`tag_pairs`) so they are not offered again.
  - **rename…** (`NameDialog`) and **merge into…** (a `rows` dialog: one *merge into* row with a searchable `SelectBox`, what a merge does as the foot's outcome)
    change the tag everywhere at once (`TagService.rename`, `merge`): a tag is one row, so a rename
    is that row renamed, and everything that carries it (the catalog's items, the assets and the
    renders' rows, the saved prompts, the auto-tag rules, a look group's own tag, the ones it keeps
    and the ones struck) follows with nothing else written; a merge points them at the kept tag,
    and an item that has both keeps one. The old spelling is kept (`tag_aliases`): typed or written
    again anywhere (the tag box, a bulk tag, a catalog form, a saved prompt, an import, a rule, an
    edit's words) it saves as the kept tag (`TagRepository.resolve`). A rename to a name another
    tag has is refused (`tags.name_taken`): that is a merge.
  - **remove…** (`RemoveDialog`, the stores that carry it as its table) takes the tag off
    everything, a look group's lists among them, so no later retag of the look puts it back; its
    old spellings and the auto-tag rules that add it go too. The items stay.
  - **show in assets →** (while assets carry it) opens the assets on `tag:<tag>`, every state.
  - The hint under the table says what a merge does.
- **licences** (`shared/licences_tab.tsx`, its words `shared/licences_model.ts`; canvas
  2026-11-21 C2, https://claude.ai/artifact/5Qf9Da5YjdrfWr7ZroL8wg): may what is in the game's
  folder be shipped. Rows are files, not models: each sheet, sound and recorded line the game export put in the folder the
  export was last run with (the `export.game` pref; none, an `EmptyState` saying to export first),
  with the pipelines its frame set's history was rendered with, each a name and a verdict chip
  (`.chip ok` *commercial ok*, `.chip warn` *with a condition* / *model not known*, `.chip danger`
  *not for games you sell* / *not in the EU*; the models and their licence terms in its title),
  how many renders, and *show its set →* (the assets on the set's frame sets); of a sound or a line,
  what it is and *show its track →*. A `Segmented`
  *needs a look N / every file N* opens on the first while there is any: a model not licensed
  for a game sold where the studio is, or one the list does not know; the clear files fold into
  a line. A `.note-warn` over the table counts them. A `.card` under it holds `Facts` *credits*
  (each name a licence asks a commercial product to show) and *Steam AI disclosure* (what the
  renders were and the models' names, "nothing is made with AI while it is played"), with *copy
  credits* / *copy disclosure*. The tool row names the region (*read for a studio in the EU*) and
  links to settings › appearance, where `studio_region` (*where your studio is*: *in the EU*, the
  default, or *elsewhere*) is kept.
  - **What made a file** (`features/catalog/exports/licences.py`,
    `POST /catalog/export/game/licences`, the export's body): the game export's `plan` with
    `which: all`, so every sheet whatever its status; a sheet is in the folder when the ledger
    records one of its files and the file is there (its `.png` named). Its frame set's history
    (`lineage`, up 12 steps) gives every render and kept still with the pipeline it was made
    with; a set with no render in it was made by no model (`none`, listed last). A pipeline is
    read as it is now (a render keeps only its ref), a `project:` one from the project its render
    is in (the set's when its node names none; never just the open game's), each once per check;
    one that is gone is *not known* (`gone`). It writes nothing, so the log leaves it out.
  - **What made a sound** (a row's `kind` is `sound` or `line`, its `tracks` the assets it plays, its
    `set` empty): the sounds and lines in the folder are listed whatever `sounds` says, by the
    first take. One the voice server made has the server as its pipeline (`smidja-voice`) with the
    model it runs, `SPEECH` or `EFFECTS` in `licences.py`: a take does not keep which model made it, so
    another one in the server has to be said there. Any other track has the pipeline its history
    names, or its entry in the assets; a sound file handed in is `none`, as footage is.
  - **What a pipeline's models let you do** (`model_licences.py`, the list
    `model_licences.json`, read 2026-11-21): every literal input of the graph that ends like a
    model file, matched against the list in its order (the first model whose word is in the
    file's name, case and `._-` aside, so `qwen_image_2.1` comes before `qwen_image`). A licence
    has a verdict for a game you sell (`ok`, `condition`, `not_commercial`), the regions it
    leaves out (`outside`: MiniMax H3 the EU, US, UK and South Korea), a credit and its terms in a
    line; `not_here` where it leaves the studio's region out. A pipeline says its worst model's
    (`ok` < `condition` < `unknown` < `not_commercial` < `not_here`).
  - **the models** (canvas 2026-11-21 D2): a second `Segmented` *the files N / the models N*
    first in the tool row (*needs a look / every file* only on the files). A row per model the
    files came from (`uses` in the answer, worst first; a file the list does not know is a row
    of its own): the pipelines that ran it in mono, how many of the files it is in, its verdict
    chip with a condition under it (a credit, a cap), its licence and `ModelLinks` (its page and
    its licence's text, opened outside). A line under it links settings › models.
  - **The one list** is `model_licences.json`: each model also has `used_for`, `page`, `support`
    (`starter` when a starter pipeline runs it, `starters` naming the files; `works` otherwise)
    and may name its own `licence_url`. Settings › models (`GET /settings/models`), this tab and
    the guide's *Models and licences* (`docs/guide/build.py` fills its `<!-- models:<group> -->`
    lines) all read it, so none can drift; `test_model_licences.py` holds that the starters
    claimed are exactly those in `starters/`.
- **Godot** (`shared/godot_tab.tsx`, its words `shared/godot_model.ts`; canvas 2026-11-21, 2A),
  shown only for a game in a Godot project ([ADR 0006](../../adr/0006-a-game-inside-its-godot-project.md)):
  - facts: *Godot project* (its `config/name`), *made with* (its `config/features` version) and
    *folder*;
  - a `SettingGroup` with the **art folder**, a text field kept on blur or Enter
    (`POST /catalog/export/godot/art`; `godot.bad_art` for `..`, an absolute path or `smidja/`),
    and the **work folder**, `res://smidja/`, which Godot skips; between them a switch *sounds and
    lines*, the export dialog's own choice (canvas 2026-12-29, G1), shown while the sound place has a side
    turned on, the plan has some, or it is off;
  - a tool row: a `Segmented` *what changes N / every file N*, *last synced …* and
    `btn filled` *sync N files to Godot*;
  - the plan (`POST /catalog/export/godot/plan`) as a `.game-table` (`shared/godot_table.tsx`,
    canvas 2026-12-22, A2): a row per thing in the game the files come from (each plan row's
    `made_by`, a search hit), its name a `.cat-link-btn` that opens it as the palette would, what it
    is (sheet, sound, manifest), its files on one line (`res://art/fox/walk .json
    .png .tres`) and a badge: *new* and *update* `info`, *unchanged* `mini`, *changed in Godot · kept*
    `warn`. Files that differ show the one to look at first and how many (*1 · changed in Godot ·
    kept*). A `TreeFold` unfolds a source to a row per file, each with its own badge; the one in the
    head unfolds or folds them all. A sheet, a sound and a line of one name are three rows; a
    character's lines in one dialog are one (*Ember · the mill*, *lines*, its folder with how many lines
    and takes; G2). `assets.json` is *every sheet*, `sounds.json` *every sound*; what was removed since, *no longer
    in the game*. Under the table, *not going* (a line held back has its words, its speaker and its dialog; `NotGoing`, `shared/not_going.tsx`) lists what the sync leaves out and why, the plan's `held`: a sheet held back
    for any reason in the game export's own words.
  - a file dropped on the tab (`shared/godot_find.ts`, C1; a `DropVeil`, *drop to find what made it*)
    is asked what made it (`POST /catalog/made-by`): a toast *idle.png comes from Moss Imp · idle*
    with *open*. Of several, the first is asked.

  The sync (`POST /catalog/export/godot`) is the game export, with its last options
  (`export.game`, *hold back sets whose height drifts* among them; a sheet ticked by hand there is
  not remembered), into the art folder, with the sounds and the recorded lines unless the
  game's kept options leave them out (`sounds`: a missing one is on, as `GET /catalog/export/godot.json`
  answers it; `POST /preferences` keeps it, for the tab as for the dialog),
  through `GameFolder` with conflicts `keep`. What was synced under a name's old spelling stays
  ([catalog](../catalog.md#export)), and so do the levels an earlier version wrote under
  `<art>/levels/` ([ADR 0016](../../adr/0016-levels-in-an-app-of-their-own.md)): sync writes what it
  lists and never takes a file away. The merged `assets.json` and `sounds.json` are replaced. A file changed
  in Godot is never written over. Each file says what it was made from, by id
  (`features/catalog/exports/marks.py`: the game, the slot, the frame set, the picture in the
  assets): XMP in a picture, `metadata/smidja` in a `.tres` or `.tscn`, a
  `smidja` key in an atlas, so a file moved in Godot can still be traced. The game export
  writes the same. `exports/made_by.py` turns the ids back into hits, for a path pasted in the
  palette ([shell](shell.md)) and a dropped file: the slot, the background (a level's picture from an earlier version), whose sound or line
  it is (nobody's: the track it plays), the frame set, the picture; for another listed game's file, that game. A file that lost its ids is found by the path a
  sync wrote it at, kept in `godot-origins.json`; so is a sound's take, a wav having no place for ids. A path outside the project is read only when it is
  whole and on this computer. Done, a toast says *synced 5 files to Knight Quest* (*; 2 not going* when some are left out), and the
  game's `godot.json` keeps `synced` and what was written.
  - **In the status panel** (`shared/godot_status.ts`, [shell](shell.md)): a *Godot* row
    under *this game*, *N files to sync · last synced 12 minutes ago* (`warn`, so the status bar's
    *more* counts it) or *in sync · …* (`ok`; *2 not going · …* in its place while a sync leaves something out, `warn` when a sheet is among it), with *sync…*, which opens this tab. The plan is read when the
    game opens, after a sync or a new art folder (`godotPlanChanged`), every two minutes and when
    the page is shown again. Any other game has no row.
- **about** (`panels/game_about.tsx`): the game's name and folder, and **view**, how the game is
  seen: *not set*, *side view* (a platformer's camera: left and right), *top-down* or
  *isometric*, a `Segmented` in a `SettingRow` that keeps it at once (*saved*). It is the game's
  own, kept in its catalog (`game_info`, one row; `POST /catalog/game`, and `game` in
  `GET /catalog.json`): the catalog's [sides](catalog.md) lay a character out by it, a
  character is offered the direction counts that fit it, and change view and the catalog's missing
  directions ask an edit pipeline for each side from its camera (*in an isometric view, the
  camera above at a 30 degree angle*).
  Below it (`shared/godot_about.tsx`):
  - In a Godot game (2B): the project's facts, and a *sync* row whose hint says *N files changed
    since the last sync*, and *N not going* when something is left out. Its `btn filled` *sync to Godot…* opens a `rows` dialog whose one wide row,
    *what changes*, is the Godot tab's table, then *cancel* and *sync N files*. The art folder is edited in the Godot tab only.
  - In any other listed game (5A): a *Godot project* row with `btn tonal` *move into a Godot
    project…*. It opens a `rows` dialog: a wide *Godot project* row with a `FolderField` (until a
    path is typed, a plain line in the next row says to choose it), and *what moves there*, a table of the folders that move
    (renders, frames, out, pipelines, `.asset-workbench`) with their sizes
    (`POST /projects/godot/move/plan`), then *move* (`POST /projects/godot/move`).
    The folders go under `<project>/smidja/`, the entry becomes a Godot game, and the paths the
    catalogs and the game's JSON files hold are rewritten. The shell then opens the game again.
    A move that fails (a file open in another program, a full disk) puts every folder and path
    back, and can be asked again: on one drive the folders are renamed, to another they are copied
    and the originals deleted last (`services/carried.py`). Meanwhile the other games are served
    and this one is refused (`project.moving`).
    The move is refused while a job runs (`Busy`), outside a Godot project
    (`export.not_engine_project`), when `smidja/` already holds a game (`godot.work_taken`), or
    for a game already in one (`godot.already_in_project`).
- **Could not read**: the licences tab (*could not read the game's folder*) and the Godot tab
  (*could not read the Godot project*) say a failed read with an inline `CouldNotLoad`, the reason
  and *try again*; before, a warn-tinted `needs` note (desktop look canvas 2026-12-04, A4).

## State
Nothing of its own but the view, which is the catalog's: the tab is the address's. Pipelines are `GET /generate/workflows`; copying is
`POST /generate/import` with the row's file and the other scope; a graph is compared by
`graph_key` in `services/comfy_service.py` (the sha256 of its JSON with sorted keys), and a
pipeline stays a plain file, with no catalog row. The tags are `GET /tags.json` (it
brings the assets' rows up to the renders first, `AssetsService.sync`) and `POST
/tags/{new,rename,merge,remove,apart}`, each answering the vocabulary again with what changed per
store (`done.changed`); the tab hands that answer to every tag box on the page
(`shared/tag_vocab.ts`). A render is an asset too: its tags are its assets row's, so the
*renders* column counts this game's renders' rows that carry the tag, and a tag's *total* is
catalog + assets + prompts, a render counted once among the assets; *used once* is a total of
one. The tables are the catalog's
([catalog](../catalog.md#the-games-tags)).

## Code map
- `static/panels/game.tsx`, `static/panels/game_about.tsx`, `static/panels/disk.tsx`,
  `static/shared/pipelines_table.tsx` (with `pipelines_model.ts`), `static/shared/game_view.ts` (which counts and layout a
  view means), `catalog/db/game.py`,
  `static/shared/games.tsx`, `static/stages/pipeline_dialog.tsx`, `static/shared/tags_tab.tsx` (with `tags_tab_model.ts`),
  `static/shared/tag_vocab.ts`, `static/shared/licences_tab.tsx` (with `licences_model.ts`),
  `features/catalog/exports/licences.py`, `model_licences.py` (with `model_licences.json`),
  `services/tag_service.py`, `features/gallery/routes/tags.py`,
  `catalog/repository/tags.py`, `catalog/tag_words.py`, `static/shared/godot_tab.tsx` (with
  `godot_model.ts`), `static/shared/godot_about.tsx`, `features/catalog/exports/godot_sync.py`,
  `features/catalog/routes/godot.py`, `godot_project.py`, `services/godot_move.py`,
  `static/shared/model_links.tsx`, `static/panels/settings/models_page.tsx`
- Tests: `tests/e2e/core/test_game_place.py`, `tests/e2e/make/test_pipeline_kind.py`,
  `tests/core/test_model_licences.py`, `tests/export/test_game_licences.py`,
  `tests/e2e/export/test_licences_tab.py`, `tests/export/test_godot_sync.py`,
  `tests/core/test_godot_move.py`, `tests/e2e/export/test_godot_tab.py`, `tests/gallery/test_tags.py`, `tests/gallery/test_tag_service.py`, `tests/e2e/gallery/test_tags_tab.py`; the view in
  `tests/catalog/test_catalog_routes.py` and `tests/e2e/catalog/test_catalog_playing.py`

## Decisions and open
- 2026-10-29: how the game is seen is the game's, not each character's (one camera per game;
  an override can come when a real case asks). How a level is laid out for it is the level
  editor's, an app of its own ([ADR 0016](../../adr/0016-levels-in-an-app-of-their-own.md)).
- Canvas 2026-10-24 (https://claude.ai/artifact/6Vo81qc9LfrKQFgZKnW61G): 2A (a place at the rail's foot) over a dialog off the
  game tab (2B) or a split settings dialog (2C); 4A (one table, scope a column) over two shelves
  (4B) or badges on the chooser (4C).
- Tags canvas 2026-10-31 (https://claude.ai/artifact/1XifN6anxgxS2YauT41kdS), board 10 built: one vocabulary per game, a tab here
  rather than a place of its own. Look-alikes are found by spelling alone (no model), so the tab
  answers at once and the same way every time; a word for the same thing (`kimono` and `robe`) is
  only placed by describe's suggestions, which may ask the writer's model ([assets](assets.md)).
  The pipelines table's `sr-only` actions head showed as words until `.sr-only` was added.
- Canvas 2026-11-21 (https://claude.ai/artifact/5Qf9Da5YjdrfWr7ZroL8wg), C1 + C2 built: the
  guide's *Models and licences* (A1's tables inside A2's groups) and this tab by file (C2) over
  B2's by model, so a licence's terms are said once, in the chip's title and the guide. B1, a
  *licence* column in the pipelines tab, was not picked. The verdicts are a summary for choosing,
  not a ruling: the list says when it was read, and two of its licences are from press.
- Canvas 2026-11-21 (https://claude.ai/artifact/4EPkR2t7A5vDZTf3HcdaHB), 1A + 2A + 2B + 5A built:
  a game opened on a Godot project keeps its work in `smidja/` and syncs its art into the art
  folder ([ADR 0006](../../adr/0006-a-game-inside-its-godot-project.md)). The exports keep their
  folder fields. The title bar and the palette name the game's folder (`game_folder`), not `smidja`.
