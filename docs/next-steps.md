# Next steps: what is still not done

Everything below was checked against main on 2026-10-27, on 2026-11-16, on 2026-11-17
(after the build places rethink), and on 2026-11-18 (done items taken out). It replaces
`feature-ideas.md`, `feature-ideas-discussion.md`, `edit-next-steps.md` and `test-cleanup.md`; what those listed and
is now built is left out. The designs are on the
[feature ideas canvas](https://claude.ai/artifact/WRzpAJSvEEJmELdka4gzUD), each board found by its
code at the start of its title. A picked item follows the usual flow: its section spec, a
worktree, main fast-forwarded at the end.

## 0 · Before 1.0.0 is tagged

From the release review of 2026-10-28. The repository has a remote (`origin`,
`github.com/ppincak/smidja-studio`) but nothing is released: no tag, no GitHub release.

1. **Tests green**: the flakes in §4, and `--all` passing three runs in a row with node
   installed (`tests/ui/test_types.py` skips without it).
2. **Real runs** of what was never run on a real ComfyUI or LLM (§3), from a checklist in
   `docs/release/`; what still fails gets an *experimental* mark.
3. **Docs a user can follow**: no first-run page naming the ComfyUI models and custom nodes each
   starter workflow needs. `samples/workflows/README.md` names the model files of four workflows
   but no custom nodes, and the guide's first-run section only says ComfyUI and an LLM are needed.
4. **Third-party notices** for what the setup bundles (Python, PyAV with FFmpeg, numpy, openai,
   puremagic, Preact/htm), and the `.iss`'s `LicenseFile`/`AppURL`.
5. **Fold** `## Unreleased` of the CHANGELOG into 1.0.0 and give it its date when tagged
   (`asset-workbench-v1.0.0`).

Built since the ideas were written, so gone from here: 13A ctrl+K, 4A make the missing directions
(mirror, Qwen edit of one frame, H3 clip), and 6A/6B/6C-budget/10A/10B/10C as the levels place
(play, Godot export with live link, budget, parallax with split and seam mend, tile layers).

## Shared building blocks

| Name            | What it is                                                                                     |
|-----------------|------------------------------------------------------------------------------------------------|
| **derive**      | `Studio.derive`: a new linked frame set, never in place, recorded in the lineage store         |
| **render line** | `services/render_queue.py`: the server-side queue with stop/pause/resume                       |
| **pipeline**    | a ComfyUI workflow plus its knobs (`media_knobs`), run through `comfy_service` and comfy-batch |
| **writer**      | `llm_service` with prompt-forge's output contracts                                             |
| **describe**    | `describe_service`; `likeness_service` compares pictures on top of it                          |
| **game export** | `exports/` through `workbench_export`, engine files from the `libs/export-<engine>` adapters    |

Pixel work a command-line tool could do goes in that tool as a function with a CLI flag, called
from the app; a tool never learns about the app.

## 1 · Edit

### The frame places, left (build places rethink canvas 2026-11-17)

Edit, sheet and layers as places, a set's versions (ADR 0004), the frame sets in assets and
*pick frames…* on a clip (P) are on main. Catalog scenes are kept (listed, played, edited,
exported) but no longer made from layers: `compose/save` is gone. Left:

- **Guide runs to re-take.** *Make her walk* (run 4) and *on the edit page* (run 8) still show the
  old frames UI: run 4 imports the clip's frames as a set where the clip now has *pick frames…*,
  run 8 opens edit from the compose place. Their captions say the new words; the videos do not.
- **Words that still say scene for layers**: the palette's step label *scene*
  (`panels/command_model.ts`), the catalog's *open in scene →* (reel, scene and slot players), the
  layers place's *a scene is made on a sheet* (voice, *Names that mean two things*).
- **Guide page ids** keep the old names (`app-pack`, `app-compose`, `app-pick`,
  `app-framesets`; docs/guide/README.md); renaming them is optional.

### Edit

1. **Onion skin in edit (S, board 5C).** The animation player has one; edit does not. Client only:
   draw the previous and next frames under the active one, tinted, at a chosen opacity. Edit
   already holds every frame's bitmap.
2. **Edit's env in slices (M).** The state is out of `index.tsx` (`editor_state.ts`
   `useEditorState`, typed), but every `make<Name>(env)` still gets the whole state spread in and
   `env.late()` remains for names made further down. Left: slices `view`, `frames`, `anchors`, `ui`
   that the modules take instead, `late()` mostly gone. Done when the edit e2e tests (`test_edit_*`,
   `test_undo`, `test_pixel_pencil`, `test_anchors*`) pass unchanged.
3. **Undo history across a reload (M).** Per frame `cutouts/<set>/.edit/<stem>.history` (ops +
   cursor, slices compressed, `seq` kept), the layout's ops in `.edit/.layout.json`; sent with the
   kept work (`POST /build/edit/work`, only new ops), capped per set; cleared when the frame's
   stamp or the set's revision moves. Undecided: whether a save or "remove background" clears it.
   Changes `EditWorkBody`/`EditWork` and the spec's "Kept work".
4. **Layers strip leftovers.** A mask's keep/cut on the colour brush; delete clearing a layer;
   "on N" and filmstrip marks count only loaded frames; light theme never looked at.

### Dialog consistency canvas (2026-11-18), not built

https://claude.ai/artifact/4agw32XYNpiZq14k6UfmJj, the review's batch 8 (code-review-2026-11-17).
Built: 2B (a set's version as one select with pictures), 3A (*if the name is taken* chips
everywhere a set is made), 4A (an export's engine or format as cards in the body), 6A-refine,
6B-open and 10B. Left:

- **1A, skipped.** Change view's ask in the variant's frame: a large dialog on `.fedit-body`, a
  Captioned pipeline with `PictureSlotRows`, *this picture faces* under the picture, the words
  under the pad.
- **1B, skipped.** The same parts and captions, kept wide: the pad and its words side by side.
- **5A, skipped for now.** A multi-step dialog's way back first, on the foot's left
  (*← <the step it returns to>*), with the filled yes moving on and *…* for the same dialog's next step.
- **5B, skipped for now.** The same, the way back just before cancel or close, at text weight.
- **6B-refine, not picked.** One run button in refine's foot; running on unasked a tick in the body.
- **6A-open, not picked.** The open dialog keeping its two yeses in order, the labels swapping by
  the door and the filled one last.
- **7A, skipped.** The catalog's compass as `DirectionPad` with a status dot per side, *start
  from* as `OptionCards` in two columns, normalise's anchor as the middle column of `AnchorGrid`.
- **7B, skipped.** `DirectionPad` plain with the statuses listed beside it, `OptionCards` in one
  column, the full `AnchorGrid` with six cells disabled.
- **8A, skipped.** Layers' *add a layer* as a real `Drawer` from the right (640px), the source
  tabs in its body, *ride* captioned, files dropped anywhere on the place.
- **8B, skipped.** The same as a wide `Dialog`, as the pickers are.
- **9A, awaiting a pick.** One upper-case micro head, `.micro-head`: 10.5px, 600, .08em, tertiary
  (today's `.place-head`).
- **9B, awaiting a pick.** The same at 11px, 400, .06em, tertiary.

### Left from the code review of 2026-11-17

All nine batches of `docs/code-review-2026-11-17.md` are on main (the review doc itself is
untracked; its item ids are used below). What was not done:

- **Strict typing, the rest (BE-I7).** asset-workbench and sprite-workbench run basedpyright with
  `reportMissingTypeArgument`, `reportUnknownParameterType` and `reportExplicitAny`, and their
  current violations sit in the baseline (asset-workbench 4439, sprite-workbench 614 on
  2026-11-18). The biggest holders: `refine_runner`, `generate_stage`,
  `catalog/repository/catalog.py`, `catalog_service`, `routes/catalog.py`, all passing row dicts
  from `row()`/`load()`. Next: `load()` answers a full catalog TypedDict built on `catalog/rows.py`.
  Not switched yet: `export-godot` (19 errors under the rules, nothing new since 2026-11-11) and the
  tools (comfy-batch has a few new bare signatures).
- **Old names kept on purpose (BE-I8/FE-I3).** The concept is *variation* in code, codes and words,
  but the wire field `variant`, the page's stored kind value `"look"`, the `LOOK*` page symbols and
  the prompt ids `look.*` stay, since stored sessions and saved prompt overrides use them. Renaming
  them needs a read-old/write-new step for sessions and overrides.
- **Pick save keeps its 409 (LB-I6).** `overwrite` is gone, but the 409 stays: it also says no
  project or frame set is open (as pick/group does). Folding that into `frameset.none_open` would
  let the schema drop the 409.
- **build.css differences kept (UI-S5).** `.btn.small` (square), `.hint`, `.card-label`, `.fields`,
  `.fields .knob`, `.checker`, `.filmstrip`, `.anim-name`, `.strip-run-row` still differ from
  style.css on purpose (removing them changes edit, pick and pack). drift.md lists `.btn.small`,
  `.hint`, `.card-label` and `.fields`; `.checker`, `.filmstrip`, `.anim-name` and
  `.strip-run-row` are not in it yet.
- **Recolour yes words (UI-X7).** *keep the recolour* (a picture) and *recolour* (a new set) left
  apart: the two make different things.
- **Open a game (6B-open).** The folder listing lists no files, so footage is not recognised by
  content: *as a game* is preselected only when the folder holds `.asset-workbench/`, else the door
  that opened the dialog decides.
- **Dialogs not moved to `DialogError` (UI-X4).** The pipeline dialog's load failure, the make
  dialog's describe-portrait toast and pick frames still banner; the assets import dialog hands its
  error to the list (`list.fail`) and closes. (`sessions_turns` shows its error inline now.)
- **The transform dialog's knob (UI-C1).** Its angle stays an inline `Knob`, not `Captioned`.
- **Guide runs 4 and 8** show the old compose UI and need re-taking (see the frame places list).
- **Untried live.** Nothing from the review was run against a real ComfyUI or LLM, and the built
  canvas rows were looked at only in screenshots (`r3`'s replace warning and the gallery's
  several-picture pick have no shot).

## 2 · Feature boards not built

Sizes: S days, M about a week, L several weeks.

| Code     | Idea                                    | Size | How, in short                                                                                                                                                                                                       |
|----------|-----------------------------------------|------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 11C      | pixel-art fold                          | M    | grid detection (most common run length), stray pixels, outline redraw (dilate alpha, fill ring); sprite-packer function behind **derive**. Also the cleanup 4A's H3 clips still lack, and needed by 7B and 8B       |
| 5B       | frame events                            | M    | `events: [{name, from, to, point?}]` on the atlas animation; flag lane in animate; assets.json + a Godot `AnimationPlayer` method track. Unlocks 7A and 9B                                                          |
| 8A       | review pass by keyboard                 | M    | `viewer_shell` over the gap list's `review` slots; checks: seam, height, fps vs median, palette ΔE; "send back" = `in_progress` + note                                                                              |
| 8B       | compare downscales                      | S–M  | nearest, snap, k-centroid (new), palette quantise, outline; compare grid as in background methods                                                                                                                   |
| 13B      | bin with restore                        | M    | files to `<home>/bin/<id>/` with a manifest, `deleted_at` on catalog rows (alembic), restore with a free name, emptying as a prune rule; a set's footprint moves as one                                             |
| 13C      | Aseprite/Krita round trip               | S–M  | open-a-copy exists; new: write the set as `.aseprite` or PNGs, poll the file's mtime, diff frames back, bring them in as **derive**                                                                                 |
| R9       | recipes: what is left                   | M    | built 2026-11-08 (docs/spec/sections/recipes.md): the place (V2), planner, built-ins, agent tools, *then…* on a kept clip (D1), the assets band for a parked run (C2). Left: *walk cycle* (an H3 clip from a kept still), the activity rail's live card (C1), a run made on a clip or a still started from the place; a real run on ComfyUI + an LLM is owed |
| 2A/2B    | normal maps                             | M    | height field from alpha distance + luminance in sprite-packer (or a ComfyUI normal pipeline); WebGL light preview; `_n.png` packed in the same layout; Godot `CanvasTexture`                                        |
| 5A       | in-between frames                       | M    | RIFE/FILM **pipeline** 2×–4×, blend in-process, palette snap after; **derive** with `made: true` frames                                                                                                             |
| 7A       | effects as additive sheets              | M    | pipeline kind `effect` on black; alpha = max(R,G,B), un-premultiply; `blend: add` sheet, additive material in Godot                                                                                                 |
| 7B       | icon set from a list                    | M    | one batch from a shared style prompt, fit to 28 in 32, palette snap, 11C outline; one atlas, regions linked to Item assets                                                                                          |
| 8C       | model sheet                             | M    | server HTML template from the catalog, rendered to PNG/PDF with Playwright's Chromium                                                                                                                               |
| 6C       | shared atlases per area                 | M    | the budget is built; packing every area's frames into shared atlases is not                                                                                                                                         |
| 11B      | catalog Style tab                       | M    | palettes and a style row (pixel size, tile size, outline) in the catalog; drift = mean ΔE to the palette, cached per file                                                                                           |
| 12A      | expressions and portraits               | M    | (character, expression) slots with status (alembic), made by Qwen-Image-Edit from the portrait on the **render line**                                                                                               |
| 12B      | 9-slice for UI assets                   | S–M  | margins in the frame data, Godot `NinePatchRect` on export, CSS `border-image` preview                                                                                                                              |
| 4B       | same moves, another character           | L    | DWPose per frame kept with the set, render with the target's references + pose ControlNet, skeleton scaled by standing height                                                                                       |
| 9A       | character LoRA                          | L    | dataset from portrait/references/approved frames (dedupe, caption by **describe**), ComfyUI or kohya trainer on the render line alone, A/B scored by likeness, injected when a prompt names the character (alembic) |
| 9B       | attack from key poses                   | L    | keys from a frame, a sketch (scribble ControlNet) or text; H3 first-and-last-frame clips between keys, resampled with easing; one **derive** with a `hit` event (needs 5B)                                          |

Other canvases with boards never picked: attach layers (2026-10-21, animate "attach" tab), toasts
(A/B/C), board add A/B/C, multiple boards C, board page B/C, catalog redesign, item history B/C,
BG removal B, animation viewer C, sheet grid G2 / G3 (2026-11-02).

The board's export dialog (board fixes canvas 2026-11-14, H3b) was drawn with more than it has:
exporting only the selection, every board at once, and the board as one picture (`.png`). Each
needs the server first (`GET /board/boards/{id}/export` takes one board and three formats).

A character's sounds (TODO canvas 2026-11-06, S) are kept in the catalog but the game export does
not write them yet: copying each track into the game folder (through `GameFolder`) and naming them
in `assets.json` under the sheet's id, with each sound's frame, then a Godot `AudioStreamPlayer2D`
/ method track per adapter. *generate…* on a sound has only been tried against the fake ComfyUI.

An animation kept in parts (a run until the game says: `jump_start`, `_loop`, `_end`) reaches game
export played once through as one; exporting its parts to the game folder, chained, is not built.

- **The variations page, what is left** (variations spec): a followed type's *make its own*
  starts planned rows; starting from the base's frames (the canvas's C2 note) is not built. A board
  card's reel still reads only a base's row. A variation's own story lines are later (it follows
  the base's story). Nothing of variations is tried on a real ComfyUI render yet.
- **A character's attached items out to the engines**: an attached item rides a point of every
  frame (a Godot `Sprite2D` under the point's `Marker2D`, a Unity child `SpriteRenderer`, JSON
  points per frame). export-model carries no per-frame points or attachments, so they do not go
  out yet. Also: the layers place reading a character's attached items, and the item's own loop
  (`character_items.loop_ref`) played anywhere.

### Left from the TODO of 2026-11-18 ([canvas](https://claude.ai/artifact/1Ds4D4v2MZZVAYFZNjMj3W))

- **The line-up redesign (row L), put off** (user, 2026-11-18: to be planned and designed more
  thoroughly first). What is wrong today: two tool rows; the floor keeps a fixed column per
  character, so at 1280 wide the third and fourth characters scroll out of sight; a missing
  animation is *no walk / assign* pinned to a cell's right edge; the table beside wraps names and
  needs two paragraphs to explain itself; in *every animation* an empty cell is as tall as a
  sprite. Drawn, not picked: L1 the facts under each sprite (no table), L2 the floor over a
  full-width table, L3 the cast as a side list with show/hide. All three put the play bar in the
  floor's panel head, fit the floor to the cast, and draw a missing animation as a centred slot.
- **The guide place, not picked:** G1 (the app's list carrying the site's tree, the frame hiding
  `#side`) and G3 (G1 plus a docs | runs switch and the open page's sections). G2 is built: the
  site's own list is the one nav. The runs, with video, are reached through the site's *guide →*.
- **Edit vs variant, not picked:** E2 (variant only, the writer folding a change into the prompt)
  and E3 (both entries with a hint). E1 is built: one *edit…* with a switch.
- **The asset grid's tiles still pile up:** a long grid drops the pictures far from the view
  (`useNearView`), not the tiles; full row virtualisation (unmounting tiles off screen, a spacer
  keeping the height) is not built. Not measured on a library of about 1000 assets.
- **Animated renders do not play on hover:** only a library entry of `kind: animation` does; a
  ComfyUI render saved as an animated WebP or PNG is not told apart from a still.
- **An `edit` render cut off by a restart renders again:** the line keeps each image's ComfyUI
  prompt id and a generate render waits on it again after a restart; an edit render does not yet.
- **A render ComfyUI forgot by restarting is made again:** a held render resumed after ComfyUI
  itself restarted finds its prompt in neither ComfyUI's queue nor its history (`Gone`), though
  the file may be in ComfyUI's output folder; nothing reads it from there. A retry of a failed
  image does not yet send the `prompt_id` its failure keeps, so it renders the image again.
- **The sheet's settings card is 440px:** it no longer resizes between tabs, but on a wide
  window it is narrower than before and *snap to the art's grid* wraps. A wider fixed track, or
  one set by the window, was not tried.

## 3 · Owed checks

- From the TODO of 2026-11-18, never tried on the real thing: a render through a real ComfyUI
  that drops its connection or restarts (*waits for ComfyUI*, `comfy.prompt_gone`,
  `comfy.unreachable`); the review's ← / → on the screen the user saw stop (the cause found was
  → skipping ahead; the exact report was not reproduced); the history rail's empty state after
  its alignment fix (only the jobs bar's was looked at).

- Agents on PydanticAI (docs/adr/0001): phases 0-2 and 4-8 are on main (every call to a
  model runs on PydanticAI with its `use`, OpenAI-compatible providers only; the log dock's tabs
  trail · sessions · usage show the agent sessions and token use from `audit.sqlite3`; the
  board chat's *web* chip searches and reads pages through Tavily or a smidja-search service,
  chosen in settings › web search, behind `web-search`, off by default).
  Phase 3 (Anthropic and Gemini on their own APIs, and with it the provider's own search) is put
  off: not needed for now (user, 2026-11-06). Left: of 9, recording the recipes planner's turns as agent sessions (the planner runs on the bridge, but `POST /recipes/plan` passes no `recorder` and a session's kind is `chat` or `mcp` only), a real Tavily search and
  read, and a real smidja-search one (only fakes ran). Live runs owed:
  Ollama and LM Studio (DeepSeek was run), and pictures to a model that sees them (`Table.pictures` is off in the chat until a model says
  it sees).
- Real ComfyUI/LLM runs never made: Qwen-Image-Layered split for levels, Qwen palette obedience,
  MiniMax Music 3 pipeline, prompt chat-edit, describe-from-image, change view (assets and catalog).
- Make from canvas 2026-11-15, left: a place's own viewer *show* choice made before the *make
  from this* section does not gain it until reset; a dialog session over about 42,000 characters
  (six kept parts) stays in memory only. Run only on the fake ComfyUI, and not looked at by a
  person.
- Turnaround caveat for 4A: Qwen-Image-Edit invents the unseen side; turns of 20–30° hold far
  better than 180°, so the view is checked by a person before the H3 clip. Change view's back and
  three-quarter-back views are the same bet, picked from seeds.
- Skipping the prompt enhancer (change view, edit with Qwen; on by default): how much faster a Qwen-Image
  2.1 edit is without it, and whether the views hold as well with the instruction as written.
- With 640 px frames the catalog reel's walk row looked taller than the others; not looked into.
- The optional reference picture (canvas 2026-10-31 *Pictures*, 4B): a Qwen-Image 2.1 edit rendered
  without its second `LoadImage` (the node and the encoder's `images.image_2`, the batch's
  `images.image1` wires taken out) has only been sent to the fake ComfyUI; a real run is owed, to
  see that ComfyUI accepts the autogrow input one slot short and the prompt enhancer reads one picture.

## 4 · Tests

- Flaky, not reproduced in the 2026-10-31 loops (each passed 10+ times under `-n 3`):
  `test_page_smoke.py::test_a_line_the_images_disagree_on_lists_what_each_said_and_rounds_sit_in_the_header`
  (2026-10-28, full run only: "refine this prompt" never showed), and
  `make/test_render_controls.py::test_stop_interrupts_the_image_comfyui_is_on_and_offers_the_rest_again`
  (once in 8, 2026-10-31: the render button never became clickable in 30 s; 0 in 12 after).
  The pixel pencil tests (and other edit-page tests) miss the 5 s wait for the first frame only
  when the machine runs two looped suites at once; alone on `-n 3` they passed 64 of 64.
- The 2026-10-19 test audit's phases 2-4 (redundant tests, shared helpers in conftest, splitting
  `core/test_server.py` and `e2e/core/test_page_smoke.py`) and the weak assertions left in phase
  1. Line numbers are stale; the list is in `git show 4cea5ff:docs/test-cleanup.md`.

## 5 · Housekeeping

- A variant (assets.md, *Edit…, rewrite its prompt: a variant*; 2026-11-15) is untried on a real ComfyUI and a real writer.
  *draft with the writer* is not switched off when no writer is set up: the page is not told
  whether one is. `POST /generate/more` has no caller left on the page (`api.generate.more`) and
  refuses a render held under no prompt (every edit and variant): drop both, or let it take them.
- 48 worktrees (45 under `.claude/worktrees/`, a scratchpad `wt`, `J:/wt-ta1`); seven are locked
  (td18-jobs, td18-all, td18-edit, td18-migrations and three agent ones) and need
  `git worktree unlock` before removing. Seven branches look unmerged by hash, but six are on main
  as rebased copies (fix-source-lineage, pipeline-import-dedupe, td18-assets, td18-edit,
  td18-guide, variant-dialog-large). The one really unmerged:
  `worktree-library-key-hints` (81efaea, the library following the gallery: a click selects, the
  gallery's viewer replaces the lineage drawer). It no longer rebases (library.js, lightbox.js,
  style.css and two e2e tests conflict with 20 later commits); port it by hand onto today's
  library. `frame-pick-methods` was dropped on 2026-10-28.
- Model prompts (`docs/spec/model-prompts.md`, Still to move): the block heads of the builders'
  data lists. (The page's own pieces are model prompts since b1618f7e; a user's edits, settings ›
  model prompts, since 2026-11-06.)
