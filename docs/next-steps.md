# Next steps: what is still not done

Last checked against main on 2026-12-20; what is built is taken out. The designs are on the
[feature ideas canvas](https://claude.ai/artifact/WRzpAJSvEEJmELdka4gzUD), each board found by its
code at the start of its title. A picked item follows the usual flow: its section spec, a
worktree, main fast-forwarded at the end.

## 0 · Before the public release

Release review of 2026-11-23, brought up to date on 2026-12-18. The release is the Windows setup
(`SmidjaStudio-Setup`, which installs the desktop window: ADR 0008, `apps/desktop-shell`); the
README and the site send a user to the releases page, and the guide is filmed in the window. A
git checkout (`git clone`, `uv sync`, `uv run asset-workbench`, or `task run` for the window) is
the way on macOS and Linux and to change the code. Still open for the setup: the `.iss` has no
`LicenseFile` or `AppURL`, and it is unsigned (installer README, *Signing*). Done on 2026-11-23:
the guide's generate page has *Setting up ComfyUI* (each starter's model files, no custom nodes,
the H3 card note); `THIRD_PARTY_NOTICES.md` and the vendored Preact's licence.

1. **Tests green**: the flakes in §4, and `--all` passing three runs in a row with node
   installed (`tests/ui/test_types.py` skips without it).
2. **Real runs** of what was never run on a real ComfyUI or LLM (§3, and the "untried" lines in
   §1, §2, §5, §6), from a checklist in `docs/release/` (not written yet); what still fails gets
   an *experimental* mark. Only places are flags today, so the unproven parts of places that are
   always on (change view, describe, chat-edit, make from source, the Godot sync) need part-level
   marks first.
3. **A text-to-image starter.** The image starter edits pictures, so a new game with none cannot
   render from the starters alone; three of the four starters' models also limit commercial use
   (PG14). Ship one text-to-image workflow on a model a mid-range card runs, under a licence that
   allows selling (pick it first), with its row in `model_licences.json`.
4. **Upgrades of a checkout (`git pull`)**:
   - Keep unknown keys in `settings.json` on save. Today an older commit erases newer settings.
   - The update check: from a checkout it compares the pyproject version, so a checkout many
     commits behind reads "up to date". Make it off by default for a checkout, or compare
     commits. `server.py`'s "nothing leaves the machine" leaves the check out.
5. **First start**: `npx --yes esbuild@0.28.2` has no lockfile or integrity check
   (`ui/pagebuild.py`), and an offline or proxied first start fails with npm's error. Pin it
   (`package-lock.json`), and print a troubleshooting line.
6. **workbench-mcp and smidjactl from a checkout**: the CLI start (`task run:dev`) writes no
   `desktop.lock`, so they find no app without `--url` (`task run` does write it).
   `apps/workbench-mcp/Taskfile.yml` builds amd64 only.
7. **A per-run token** for the routes that start programs (`/editors/{id}/path`, `/editors/open`)
   and the agent tools. Today the `LocalOnly` Host/Origin check is the only guard. Limit the
   agent's `add_picture` to project and library folders. Design first.
8. **The GPL parts of the setup** (x264 and x265 in PyAV's FFmpeg, [ADR 0012](adr/0012-open-source-and-free.md)).
   The licence texts, the notices and the sources archive (`scripts/release-sources.py`, run by
   `task release`) are in; still owed: one `task release -- <version> --notes <file> --dry-run`, then
   look at `LICENSE.txt`, `THIRD_PARTY_NOTICES.md` and `licenses\` in `installer/build/stage/`, and at the
   sources zip beside the setup. Neither the licence step in `build.ps1` nor the release with the
   archive has been run whole.
9. **The bundled media's licence**: say it, for the guide's and the examples' pictures, beside
   `THIRD_PARTY_NOTICES.md`.
10. **Release it**: write the notes, then `task release -- 1.0.0 --notes notes.md` (installer README,
    *Release*) builds the setup, tags it and attaches it with the notes to the tag's GitHub release.

Built since the ideas were written, so gone from here: 13A ctrl+K, 4A make the missing directions
(mirror, Qwen edit of one frame, H3 clip), and 6A/6B/6C-budget/10A/10B/10C as the levels place
(play, Godot export with live link, budget, parallax with split and seam mend, tile layers).

## Shared building blocks

| Name            | What it is                                                                                     |
|-----------------|------------------------------------------------------------------------------------------------|
| **derive**      | `Studio.derive`: a new linked frame set, never in place, recorded in the lineage store         |
| **render line** | `features/make/render_queue.py` on `jobs/line.py`: the server-side queue, stop/pause/resume    |
| **pipeline**    | a ComfyUI workflow plus its knobs (`media_knobs`), run through `comfy_service` and comfy-batch |
| **writer**      | `llm_service` with prompt-forge's output contracts                                             |
| **describe**    | `describe_service`; `likeness_service` compares pictures on top of it                          |
| **game export** | `exports/` through `workbench_export`, engine files from the `libs/export-<engine>` adapters   |

Pixel work a command-line tool could do goes in that tool as a function with a CLI flag, called
from the app; a tool never learns about the app.

## 1 · Edit

### The frame places, left (build places rethink canvas 2026-11-17)

Edit, sheet and layers as places, a set's versions (ADR 0004), the frame sets in assets and
*pick frames…* on a clip (P) are on main. Catalog scenes are kept (listed, played, edited,
exported) but no longer made from layers: `compose/save` is gone. Left:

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
5. **A stroke right after checking frames (S).** It leaves out those still loading, with no word
   (`targetFrames`, `edit/pointer.ts`); the selection's actions wait for them (`onTargets`).

### Dialog consistency canvas (2026-11-18), not built

https://claude.ai/artifact/4agw32XYNpiZq14k6UfmJj, the review's batch 8 (code-review-2026-11-17).
Built: 2B (a set's version as one select with pictures), 3A (*if the name is taken* chips
everywhere a set is made), 4A (an export's engine or format as cards in the body), 6A-refine,
6B-open and 10B. Left:

- **1A, skipped.** Change view's ask in the variant's frame: a large dialog on the frame edit's body,
  a Captioned pipeline with `PictureSlotRows`, *this picture faces* under the picture, the words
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

All nine batches of the code review of 2026-11-17 are on main (the review file is gone; its item
ids are used below). What was not done:

- **Strict typing, the rest (BE-I7).** asset-workbench and sprite-workbench run basedpyright with
  `reportMissingTypeArgument`, `reportUnknownParameterType` and `reportExplicitAny`, and their
  current violations sit in the baseline (asset-workbench 4113, sprite-workbench 534 on
  2026-12-20). The biggest holders: `refine_runner`, `generate_stage`,
  `catalog/repository/catalog.py`, `catalog_service`, `routes/catalog.py`, all passing row dicts
  from `row()`/`load()`. Next: `load()` answers a full catalog TypedDict built on `catalog/rows.py`.
  Not switched yet: the tools (comfy-batch has a few new bare signatures).
- **Old names kept on purpose (BE-I8/FE-I3).** The concept is *variation* in code, codes and words,
  but the wire field `variant`, the page's stored kind value `"look"`, the `LOOK*` page symbols and
  the prompt ids `look.*` stay, since stored sessions and saved prompt overrides use them. Renaming
  them needs a read-old/write-new step for sessions and overrides.
- **Pick save keeps its 409 (LB-I6).** `overwrite` is gone, but the 409 stays: it also says no
  project or frame set is open (as pick/group does). Folding that into `frameset.none_open` would
  let the schema drop the 409.
- **build.css differences kept (UI-S5).** `.btn.small` (square), `.hint`, `.card-label`, `.fields`,
  `.fields .knob`, `.checker`, `.filmstrip`, `.strip-run-row` still differ from
  style.css on purpose (removing them changes edit, pick and pack). drift.md lists `.btn.small`,
  `.hint`, `.card-label` and `.fields`; `.checker`, `.filmstrip` and
  `.strip-run-row` are not in it yet.
- **Recolour yes words (UI-X7).** *keep the recolour* (a picture) and *recolour* (a new set) left
  apart: the two make different things.
- **Open a game (6B-open).** Nothing reads the folder's files, so footage is not recognised by
  content: a folder opens *as a game* only when it was worked in (`GET /projects/godot.json`'s
  `worked`), else the door that opened it decides.
- **Dialogs not moved to `DialogError` (UI-X4).** The pipeline dialog's load failure and the make
  dialog's describe-portrait toast still banner; the assets import dialog hands its
  error to the list (`list.fail`) and closes. (`sessions_turns` shows its error inline now.)
- **Untried live.** Nothing from the review was run against a real ComfyUI or LLM, and the built
  canvas rows were looked at only in screenshots (`r3`'s replace warning and the gallery's
  several-picture pick have no shot).

## 2 · Feature boards not built

Sizes: S days, M about a week, L several weeks.

| Code  | Idea                          | Size | How, in short                                                                                                                                                                                                                                                                                                                                                |
|-------|-------------------------------|------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| 11C   | pixel-art fold                | M    | grid detection (most common run length), stray pixels, outline redraw (dilate alpha, fill ring); sprite-packer function behind **derive**. Also the cleanup 4A's H3 clips still lack, and needed by 7B and 8B                                                                                                                                                |
| 5B    | frame events                  | M    | `events: [{name, from, to, point?}]` on the atlas animation; flag lane in animate; assets.json + a Godot `AnimationPlayer` method track. Unlocks 7A and 9B                                                                                                                                                                                                   |
| 8A    | review pass by keyboard       | M    | `viewer_shell` over the gap list's `review` slots; checks: seam, height, fps vs median, palette ΔE; "send back" = `in_progress` + note                                                                                                                                                                                                                       |
| 8B    | compare downscales            | S–M  | nearest, snap, k-centroid (new), palette quantise, outline; compare grid as in background methods                                                                                                                                                                                                                                                            |
| 13B   | bin with restore              | M    | files to `<home>/bin/<id>/` with a manifest, `deleted_at` on catalog rows (alembic), restore with a free name, emptying as a prune rule; a set's footprint moves as one                                                                                                                                                                                      |
| 13C   | Aseprite/Krita round trip     | S–M  | open-a-copy exists; new: write the set as `.aseprite` or PNGs, poll the file's mtime, diff frames back, bring them in as **derive**                                                                                                                                                                                                                          |
| R9    | recipes: what is left         | M    | built 2026-11-08 (docs/spec/sections/recipes.md): the place (V2), planner, built-ins, agent tools, *then…* on a kept clip (D1), the assets band for a parked run (C2). Left: *walk cycle* (an H3 clip from a kept still), the activity rail's live card (C1), a run made on a clip or a still started from the place; a real run on ComfyUI + an LLM is owed |
| 2A/2B | normal maps                   | M    | height field from alpha distance + luminance in sprite-packer (or a ComfyUI normal pipeline); WebGL light preview; `_n.png` packed in the same layout; Godot `CanvasTexture`                                                                                                                                                                                 |
| 5A    | in-between frames             | M    | RIFE/FILM **pipeline** 2×–4×, blend in-process, palette snap after; **derive** with `made: true` frames                                                                                                                                                                                                                                                      |
| 7A    | effects as additive sheets    | M    | pipeline kind `effect` on black; alpha = max(R,G,B), un-premultiply; `blend: add` sheet, additive material in Godot                                                                                                                                                                                                                                          |
| 7B    | icon set from a list          | M    | one batch from a shared style prompt, fit to 28 in 32, palette snap, 11C outline; one atlas, regions linked to Item assets                                                                                                                                                                                                                                   |
| 8C    | model sheet                   | M    | server HTML template from the catalog, rendered to PNG/PDF with Playwright's Chromium                                                                                                                                                                                                                                                                        |
| 6C    | shared atlases per area       | M    | the budget is built; packing every area's frames into shared atlases is not                                                                                                                                                                                                                                                                                  |
| 11B   | catalog Style tab             | M    | palettes and a style row (pixel size, tile size, outline) in the catalog; drift = mean ΔE to the palette, cached per file                                                                                                                                                                                                                                    |
| 12A   | expressions and portraits     | M    | (character, expression) slots with status (alembic), made by Qwen-Image-Edit from the portrait on the **render line**                                                                                                                                                                                                                                        |
| 12B   | 9-slice for UI assets         | S–M  | margins in the frame data, Godot `NinePatchRect` on export, CSS `border-image` preview                                                                                                                                                                                                                                                                       |
| 4B    | same moves, another character | L    | DWPose per frame kept with the set, render with the target's references + pose ControlNet, skeleton scaled by standing height                                                                                                                                                                                                                                |
| 9A    | character LoRA                | L    | dataset from portrait/references/approved frames (dedupe, caption by **describe**), ComfyUI or kohya trainer on the render line alone, A/B scored by likeness, injected when a prompt names the character (alembic)                                                                                                                                          |
| 9B    | attack from key poses         | L    | keys from a frame, a sketch (scribble ControlNet) or text; H3 first-and-last-frame clips between keys, resampled with easing; one **derive** with a `hit` event (needs 5B)                                                                                                                                                                                   |

### From the platformer gap report (2026-11-21)

[docs/research/platformer-gaps-2026-11-21.md](research/platformer-gaps-2026-11-21.md): what a 2D
platformer studio needs that is not built or listed above. Levels are laid out in **Tiled**; Smidja
works with it and does not become a tile editor (user, 2026-11-21). Not picked yet; each is a canvas first.

| Code | Idea                     | Size | How, in short                                                                                                                                                                                                                                                                                                                                                                                 |
| ---- | ------------------------ | ---- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PG1  | autotile tilesets        | M    | 16- and 47-tile blob templates; a pipeline renders a seamless tileset into one (seam mend, edge check); Tiled `.tsx` Wang sets with a collision object per tile; Godot `TileSet` terrains                                                                                                                                                                                                     |
| PG2  | Tiled round trip         | M    | built 2026-12-27, from a list a game keeps (`tiled-set`, `files_tiled_set`): tilesets as files of their own and the types of a `.tiled-project`. Left: both from the catalog, written through `GameFolder`; sprites as `.tx` templates; a `.tmx` read back (mtime) into the level for play and the Godot export; any page of the app. Tiled owns the layout                                   |
| PG3  | hitboxes and events out  | M    | per-frame shapes, points and events (5B) in export-model; Godot `Area2D`/`CollisionShape2D` keyed in an `AnimationPlayer`, method tracks; Unity and JSON the same                                                                                                                                                                                                                             |
| PG4  | animation states         | M    | parts (`_start`, `_loop`, `_end`) exported chained, plus a starter Godot `AnimationTree` / Unity Animator                                                                                                                                                                                                                                                                                     |
| PG5  | sketch to asset          | M    | a drawing on the board or in edit plus a prompt to Qwen Edit or a scribble/lineart ControlNet, a *follow the drawing* slider; pixel art drawn small, rendered large, downscaled and palette snapped                                                                                                                                                                                           |
| PG6  | blockout to level art    | L    | a `.tmx`'s solid and one-way tiles as a mask, painted by a depth/lineart pipeline: a painted level as a Tiled image layer, or the regions into a PG1 tileset                                                                                                                                                                                                                                  |
| PG7  | tileset from one tile    | M    | a sample tile made seamless (circular padding), edges and corners inpainted into the blob template                                                                                                                                                                                                                                                                                            |
| PG8  | parallax from a panorama | M    | outpaint sideways until it loops, split by depth or Qwen-Image-Layered into far/middle/near, seam mended                                                                                                                                                                                                                                                                                      |
| PG9  | image to 3D directions   | L    | TRELLIS.2 / Pixal3D (native in ComfyUI 0.34) mesh from the portrait, rendered in 8 directions with one camera and light; baked normals feed 2A/2B                                                                                                                                                                                                                                             |
| PG10 | SFX and voices           | M    | built: the voices place, its agent tools (ADR 0014; [voices](spec/sections/voices.md)). Left: the takes and a table of line to file in the game export; a dialog heard in its script; a character's sounds that are voice lines (`character_sounds.voice`) moved into it; training a voice; mouth movement. A sound pipeline kind (Stable Audio, free under US$1M; MMAudio is non-commercial) |
| PG11 | provenance, the rest     | S    | game › licences traces the exported sheets only: trace a level's tiles and sounds too, and offer the licence column (B1, canvas 5Qf9Da5Y)                                                                                                                                                                                                                                                     |
| PG14 | Apache starters          | S    | 3 of the 4 starters are restricted (Qwen-Image 2.1 research only, MiniMax H3 not in the EU, Music 3 a credit): ship Qwen-Image 2512/Edit 2511 and Wan 2.2 ones. A new starter needs its model's `starters` in `model_licences.json` (a test fails until then), which makes it *supported* in settings › models                                                                                |
| PG12 | more scenery             | M    | biome/weather variants by Qwen Edit, props from the catalog's list fit to the grid, looping H3 scenery as animated tiles                                                                                                                                                                                                                                                                      |
| PG13 | GameMaker adapter        | M    | a `libs/export-gamemaker` adapter with golden files                                                                                                                                                                                                                                                                                                                                           |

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

Sound effects by the voice server ([ADR 0015](adr/0015-sound-effects-from-smidja-voice.md)) have their
server half only: the page (writing them, making them, hearing and using the takes), the job's look
on the jobs page, the guide, and a run with the real model are left, processing a take anew among it.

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

### Left from the TODO of 2026-12-19 ([canvas](https://claude.ai/artifact/VAxeGpyTrTsRQwPkjiuXsE))

Every approved step is on main. Not answered yet:

- **Dialogs redrawn, not approved:** D15 (choose a pipeline) and D17; whether D31 and D35 take the
  two-pane tool layout; D14, D32 and D43 in part. Until then each keeps today's layout.
- **Dialogs to remove:** D37 to D43, and maybe D2, D28 and D29.
- **Q20** on the canvas's *Open questions* page.
- **Untried live:** again with other words, *more like this…* and refine, on a real ComfyUI and LLM.

### Any workflow's parameters, left (2026-12-27)

Any workflow imports as saved, and every value of it can be set (comfy-batch's `convert.py`,
`params.py`, `shared.py`; `more` of `GET /generate/params`; `list_pipelines`' `settings`). Left:

- **A sweep over an added parameter (S).** The sweep's axes are the sampler's only (`fields`).
- **A real render** of ACE-Step 1.5 and YuE2: checked against the fake ComfyUI only.
- **Rendering without a sampler the app knows (M)**: *KSampler (Efficient)*, *WanVideoSampler*, a
  hosted model's node. Such a pipeline says why it cannot render.
- `queue_render`, `again` and a recipe's render step take no `settings` yet.

### Which ComfyUI a render goes to, left (2026-12-26)

A pipeline runs on the ComfyUI chosen for it, and a generate tab can send its renders to another
([generate](spec/sections/generate.md#which-comfyui-a-render-goes-to)). Not built:

- a refine's rounds sent where the tab's switch says: they go where the pipeline runs;
- a line per host, so a clip on Comfy Cloud and a picture on this PC render at the same time. The
  generate stage lets one render run at a time per game (`GenerateStage`), so that goes first; until
  then a host that stops answering also holds the jobs meant for another.

### One job done two ways, left (review of 2026-12-26)

The twelve serious findings are fixed; the rest are on the
[review page](https://claude.ai/artifact/UnkHzbP7PQFhbfcA5khZrF), 51 medium and 63 small, to be picked from.
Fixed since (review of 2026-12-27): B20, D1, D4, D8, DN1, F2, FN1, G4. Found while fixing:

- Files two games shared before copies got files of their own still change for both when one game repacks,
  folds or moves the asset, and go when it removes the sheet's frame set, until the picture is copied from
  that game again: its entry then gets a file of its own.
- The connection dialog sends a key typed for one provider after switching to another that has a stored key.
- A recipe's `extract` step cuts at 48 frames without saying so; `make_frame_set` says it.

### Linux

The window runs and is checked in Docker (`task shell:check:linux`). What is left before it is
supported, the window by hand on GNOME and KDE first and packaging last, is its own list:
[docs/research/linux-support-2026-12-20.md](research/linux-support-2026-12-20.md).

## 3 · Owed checks

- The assets' page (sides, moves, again) has not been run on a real ComfyUI.

- Settings › about the app and `CouldNotLoad` (desktop look canvas 2026-12-04, A2 and A4): not
  looked at by hand. Owed: the *window* row and *open the log folder* inside the desktop window
  (WebView2's user agent, `os.startfile` from the window's server), the atlas board
  `settings-about` captured, and a card for `CouldNotLoad` in the design system artifact. The
  reads that still fail as a toast are listed in `docs/design/drift.md` (*Reads that fail as a
  toast*).

- A game's new window is shown after 3 s (`placeWait`, `apps/desktop-shell/place.go`) even when its
  page has not loaded, and is then plain, without the start's anvil. Seen in Windows Sandbox on
  2026-12-23, empty for over 20 s, in runs where a page took 33 to 40 s to load; in a quick run it
  drew by itself after 12 s. Not measured on a real desktop. A splash there would say it is loading.

- The desktop window (ADR 0008, 2026-12-03), checked only by the installer's smoke test and by
  hand from a stage: owed are the quit question with unsaved work and with a render running, a
  real update through the window (exit 75, the setup relaunching the app), a setup on a machine
  without WebView2 (and a silent update there, which stops before `{app}` is known and so starts
  nothing again), a dark strip about 9 px wide seen at the window's left edge, and how Avast takes
  the new unsigned exe. From 2026-12-04 (A1, A3 of *Desktop look*): the failed start's page in the
  real window (that its buttons are heard, so that WebView2 names its source `about:blank`; *try
  again* after a real failure; the log selected in Explorer), and the tray's dots and words over a
  real render (the menu's line changing while it is open, pause and resume, red after a failed
  render and gone once the window is opened). The tray reads only the render line of the game in
  the front window: another game's renders are said only in `/busy`'s words, with no count. Not
  built: reveal in Explorer anywhere but the assets' details pane and the viewer's metadata fold
  (row L, `POST /editors/reveal`: owed, that it
  selects a file whose path has a space in the real window), macOS and Linux. The window's place kept
  between starts (2026-12-04): owed by hand, a monitor unplugged or rescaled between starts.
- **One title bar, the frameless window and the status bar** (*Desktop look 2026-12-04*, T5):
  the design system cards (`StatusBar`, `CommandSearch`, `WindowControls`, the two tokens) not
  refreshed. By hand in the real window: dragging by the title bar, Aero snap by dragging to an edge or corner,
  Win+arrows, resizing at every edge and corner, the double-click, close with unsaved work and with
  a render running (the question), the border's theme colour, the splash's and the failed page's
  caption strip, moving between monitors of different DPI, a dialog's scrim leaving the window
  buttons pressable, and the jobs pill's and the game menu's popovers not dragging. Not built:
  Windows 11's snap layouts on hovering maximise (needs WebView2 composition hosting, which in
  Wails 3.1.0 drops OS file drops); places other than assets, board, prompts and levels say no
  count yet (generate, edit, sheet, layers, catalog, story, recipes).
- **The assets' details view and details pane** (*Desktop look 2026-12-04*, row L):
  not looked at by eye in the real window, nor in the light and dark themes; the pane on a narrow
  window (it takes 300 px beside the list and does not give way); a row's actions at row height S.
  Not filled: a clip's length, fps and frames (L9: the list endpoint does not send them, the
  viewer reads them from the file; a field on `LibraryEntry` would fill them), and a sheet's grid
  (columns × rows) in its size. A column sort covers only the rows read so far (a page at a time),
  and a look's rows keep the look's order under it. Space in a row keeps, as on a tile (the tiles
  play a clip only while pointed at, so a row does too). The prompts, disk, game, uses, pipelines
  and tags tables move onto `DataTable` (drift.md).
- **Left from the desktop-app review of 2026-12-08** (fixed: editors leave the window's job, the
  shell's own pages on a blank page after a restart, reveal's quoting, about's credentials, the
  status panel on a gone item, the assets cursor keeping its asset under a column sort, a 4 px drag start, ctrl- and
  middle-clicked links opening in the window). Owed by hand: an editor outliving *Quit*, *Restart
  the server* then a failed start (its buttons heard). Not fixed: a place kept on a monitor of
  another DPI may come back rescaled (Wails' `WM_DPICHANGED` after `SetWindowPlacement`), and
  `placement.OnScreen` reads workspace coordinates as screen ones (off by a left or top taskbar);
  logoff, shutdown and the uninstaller end the server without `/quit`; the shell does not handle
  `NewWindowRequested` (the page stops the ways it knows); the page guesses maximised from
  `outerWidth` against `screen.availWidth` (the shell could say it); the right edge's 5 px resize
  takes a scrollbar flush with it; a dialog's scrim covers the caption, so the window cannot be
  dragged while one is open; a column sort reshuffles as the next page loads by itself; and the
  place status line's "last drawn wins" moves a speaker whose line empties and comes back.
- **The board's model copies the `(calls: …)` line instead of calling** (seen 2026-12-21, filming
  more-of-the-board on deepseek-chat): an earlier turn goes back to it with its calls told as text
  at the end of its own answer (`calls_line` in workbench-agent's `log.py`), and it ends a new
  answer with such a line, once with no call made at all: *ask first* then said the page and the
  note were made and offered nothing to apply. Tell the past calls some other way than in its voice.
- **The server stopped answering `/health` for 8 s or more twice while the guide was filmed**
  (2026-12-08, in the window; and once for over a minute on 2026-12-21, headless, on the board
  while another take's server and a test run were busy): once through sheet-and-animation's halo cut of 14 frames (the scene
  waited five minutes, the cut itself was saved), once on the board with nothing running. The page
  then says *not answering*; a retake did not repeat it. `/health` was a sync route then, which a full
  threadpool would do it to; since 2026-12-25 it is answered on the loop, so what is left is the
  GIL held by pixel work (`/frames/derive`), or the
  WebView's six connections per host taken by the two event streams and slow requests. Not yet
  measured. Not the window's own: the atlas capture in Docker's Chromium (2026-12-08) saw 15
  states' `page.goto` miss its 8 s load in a row, on assets and the board, a blank page each;
  they were captured on the second try.

- Comfy Cloud as the ComfyUI host (2026-11-19): written from its published API reference and
  tried against a stand-in only (`tools/comfy-batch/tests/test_cloud.py`). Owed with a real
  account: the key on `/api/user`, a render (`POST /api/prompt`, the wait on `/api/jobs/{id}` and
  its status words, the websocket's `token` and `execution_success`), an output through
  `/api/view`'s redirect, an upload for an img2img pipeline, *stop* on a running job
  (`/api/interrupt` stops everything the account runs), and the pipelines' check against its
  `/api/object_info`. Its v1 API is marked deprecated in favour of *Comfy API v2*
  (`/api/v2/jobs`, bearer auth, no ComfyUI-compatible routes); moving to it is a new client, not
  a seam.

- From the TODO of 2026-11-18, never tried on the real thing: a render through a real ComfyUI
  that drops its connection or restarts (*waits for ComfyUI*, `comfy.prompt_gone`,
  `comfy.unreachable`); the review's ← / → on the screen the user saw stop (the cause found was
  → skipping ahead; the exact report was not reproduced); the history rail's empty state after
  its alignment fix (only the jobs bar's was looked at).

- From the TODO of 2026-11-29 (canvas Fn4GGNfo), on main with their e2e tests only:
  - *longest side sent* has not been run against a real ComfyUI with a Qwen-Image edit; a frame
    set's edit with a pipeline sends it but its rows do not say the sizes;
  - a second real ComfyUI host and a second LLM connection have not been switched to live; the
    comfy key's *experimental* mark shows only on the search row, not in the host dialog, and a
    host keeps its name when its address changes (*this PC* pointed at the LAN stays *this PC*);
  - crop…: a new set made from a crop does not carry the moved anchors (a version does), a
    compose's layer offsets are not moved, and the frame-sizer CLI does not move a folder's
    `anchors.json`;
  - edit's strays tab is for a frame set only: one picture's edit page does not offer it;
  - removing frames renumbers layers at once and a sheet's animations at its next pack; layers
    playing a sheet animation (`anim:`), compose's holds and the catalog's sound `frame`s are not
    moved;
  - the jobs page shows another tab's prompts as *prompt N*, and *ended* holds only what the
    line keeps;
  - the viewer's before / after chips sit at the stage's corners on a wide stage, not on the
    picture;
  - Still to plan: queued generate runs showing their rows (TODO 6, canvas row Q) and browsing
    the assets place (TODO 8, row G).

- Agents on PydanticAI (docs/adr/0001): phases 0-2 and 4-8 are on main (every call to a
  model runs on PydanticAI with its `use`, OpenAI-compatible providers and Anthropic; the log dock's tabs
  trail · sessions · usage show the agent sessions and token use from `audit.sqlite3`; the
  board chat's *web* chip searches and reads pages through Tavily or a smidja-search service,
  chosen in settings › web search, behind `web-search`, off by default).
  Phase 3: Anthropic is on main (2026-11-23); Gemini on its own API, and the provider's own
  search, are put off. Owed: a live Anthropic run (settings test, model list, a chat turn with
  `view_picture`, a prompts call) through this machine's TLS proxy, and a design canvas for
  showing what a model can do (`model_catalog.json`) in the picker and settings › LLM. Left: of 9, recording the recipes planner's turns as agent sessions (the planner runs on the bridge, but `POST /recipes/plan` passes no `recorder` and a session's kind is `chat` or `mcp` only), a real Tavily search and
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

- Flaky, cause not proven: on 2026-12-22, late in a full run, two lists (generate's renders, the
  assets) were still empty 5 s after the page loaded; 0 in 120 repeats after. Checks wait 10 s
  since then (`tests/e2e/conftest.py`), so one seen again is worth a look, not a longer wait.
- The 2026-10-19 test audit's shared helpers and splits (phases 3 and 4: `core/test_server.py`,
  `e2e/core/test_page_smoke.py`) and the weak assertions left in phase 1. Its redundant tests
  (phase 2) were looked at again on 2026-12-22: what is left covers different layers and costs
  milliseconds. Line numbers are stale; the list is in `git show 82111d8:docs/test-cleanup.md`.

## 5 · Housekeeping

- A variant (assets.md, *Edit…, rewrite its prompt: a variant*; 2026-11-15) is untried on a real ComfyUI and a real writer.
  *draft with the writer* is not switched off when no writer is set up: the page is not told
  whether one is. `POST /generate/more` has no caller left on the page (`api.generate.more`) and
  refuses a render held under no prompt (every edit and variant): drop both, or let it take them.
- Model prompts (`docs/spec/model-prompts.md`, Still to move): the block heads of the builders'
  data lists. (The page's own pieces are model prompts since 9fe29bb7; a user's edits, settings ›
  model prompts, since 2026-11-06.)

- **The prompts step forgets an unsent anchor and rules when it is left** (any place, and the
  jobs page since its bar went, 2026-12-18): they live in the step's state until a write saves
  them. Keep them per generate tab while the page lives.

## 6 · Left from the reviews (2026-11-08 to 2026-11-19)

Checked against main on 2026-11-19 (4da24320). The review files are gone; the ids are theirs:
`L`/`P`/`U`/`T`/`S`/`K` from 2026-11-08 (duplicates and shape; it also carried the 2026-10-30
duplicate review's `B`-`H` and the 2026-11-07 review's leftovers), `BE`/`UI` from 2026-11-10. The
2026-11-19 review's batches 1-5 are on main. None of these change
behaviour unless said; the copies meant to stay are in CONTRIBUTING.md, *Copies that stay*. Paths:
`APP` = `apps/asset-workbench/src/asset_workbench/`, `PAGE` = its `ui/static/`, `SW` =
`libs/sprite-workbench/src/sprite_workbench/`.

### The page review of 2026-12-23

Its fixes are on main (177f50027). These would change the look, so each waits for a pick; before → after:

- **Job spinner** (`.jspin`): turns at .8s → 1.1s, as the other two rings.
- **Hints in edit, pick and pack** (`build.css` `.hint`): its 24px side padding also lands on shared parts
  (`.layers-empty`, `.ask-peek-sent`) → their own padding.
- **A cut-off run on the jobs page** (`panels/jobs/line_rows.ts` `waitingRow`): looks like any waiting row → held, as its siblings.
- **Dragged rows** (story outline, level list, swatches): native drag → `ReorderList` with its grip.
- **Make moves' first step** (`stages/build/moves_ask.tsx`): *← the picture*, *cancel*, *render* → `DialogFoot`'s one quiet button, × to cancel.
- **Describe and refine**: a caption by hand over a `Segmented` → `Captioned`.
- **Restoring a catalog backup**: a red strip under the buttons → `ConfirmDialog` (a failed restore must keep it open).
- **Setup's frames and fps**: plain text boxes → `NumberField` (an empty value stays allowed). Low value.
- **A picture that could not be opened** (assets): an empty state with the reason → `CouldNotLoad` with *try again*.
- **No pipeline matches the filter**: a hint line → `NoMatch` with its clear.
- **`FormActions`' order**: save, cancel, remove → cancel, save, as the dialogs.

### The UI review of 2026-11-24

What is left of it, place by place, below (the review file is gone; marks: **real** seen in the app,
**design** the atlas only, **not reproduced** that game's data was in another state).
The eight open choices, with crops of the page: [Eight open design choices](https://claude.ai/artifact/C5ZKAt4qXiKozFZn2fZEb7).
Picked on 2026-12-16, not built: (1) every selection blue, the board keeping orange as the
written exception; (2) a view's most important button is the one filled; (3) a one-field dialog
may caption beside its field; (4) empty states stay different, each place's own. Not answered: the
frame places' heads, export and zoom and "+ add", a connection's state, one word per thing. Owed
next: the wording and layout items that follow from the picks. Not reproduced in the app and worth
a second look with a game that has a saved sheet: H4 (the viewer's history tabs), H8 (sheet's
animate column), layers' "0 layers".

#### Broken, still open

| #   | where                                   | what                                                                                           | state               |
| --- | --------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------- |
| H4  | assets viewer, history / made from tabs | contents look swapped (history shows "made from this", made from says "no history yet")        | not reproduced      |
| H7  | edit › selection tab                    | the top dock is short: "select on this frame" and "do to it" are below its fold, no scroll cue | real (it scrolls)   |
| H8  | sheet › animate                         | the left column starts mid-sentence (`.anim-hint`, `.note-warn` cut at the top)                | not reproduced      |
| H10 | board, chat pinned                      | the dock floats mid-canvas over things                                                         | design (dock rises) |

#### Across places

The wording batch is on main. Left of it: the catalog's kind names (data a user can rename,
so they need new defaults and a migration), about 160 more capitalised one-sentence hints.

1. **Selected and current in brand orange** where the README says blue: the board's `.bd-item.on`,
   edit's selected layer row, catalog and story list rows, sheet's playing frame card, relation
   chips, the catalog's play button. The catalog relations map, story map and step use blue.
   Picked: blue, the board's own staying orange.
2. **More than one filled button in a view**: catalog character (choose a portrait + save; sounds' own
   save), assets clip viewer (review + build sprites), edit colours tab, assets compare (a keep per
   column), empty states whose filled action repeats the head's filled "+".
3. **Captions beside the field in dialogs** (D1): tab rename, save as a palette, new quest, move to,
   prompts' how many, make moves' width/height, match size's resample, normalise's flag past and
   resample, rename set, import frames' start and max frames, generate's character row.
4. **Upper-case micro heads as titles or field captions**: HISTORY and JOBS drawer titles; recipes'
   section titles; TAGS, LOOKS, CLOSED GAMES inside dialogs and forms; table heads in line-up, sounds
   and budget while coverage, gaps and steps are lowercase.
5. **Case**: one-sentence hints capitalised (jobs, prompts, assets, edit, layers, change view); catalog
   tabs in Title Case; OptionCard titles ("Pick frames", "Download a zip"); the kind list ("Sprite",
   "Prop" next to "character"); prune's option labels; level findings ("No idle").
6. **One thing, several names**: a picture (seed 0 / prompt-000_0 / image 2 of 18 / a sprite variation 1 /
   prompt 02 · seed 1); pipeline and workflow; relation, tie and relates; test, check now and check
   again; guide and Docs; game and project (the palette's foot); everywhere and GLOBAL; normalise and
   character size; licence and license; "browse…" where voice.md says choose.
7. **Empty states built differently** (picked: each place keeps its own; these are what to look
   at again): a "+" glyph instead of the place's icon (catalog); edit, sheet and layers share
   edit's film empty state with two filled actions; no action at all (assets, game › licences,
   viewer › made from, settings › palettes); eight actions on the empty board; the sound picker
   shows a picture's empty state and chrome; the "needs a saved sheet" pages use a warning icon.
8. **Menus**: the tile's ⋯ menu and the viewer's make menu differ in entries, heads and order; "drop"
   under KEEP; tick rows with a trailing ✓, not a box; "show…" opens a menu; one-row menus (sheet's
   + add, assets' saved ▾); edit… uses duplicate's icon.
9. **One state, several colours**: missing is red in the catalog and warn yellow in levels; in
   progress is blue there and yellow in levels; kept and rendered are both mono green in generate.
10. **One job, several shapes**: export (text, tonal menu, filled, tonal), zoom (− % + fit; fit 1× 2× 4×;
    fit only; a minimap), "+ add" (sizes, variants, verbs), a connection's state (in the field, a pill,
    a line, a dot), counts (plain, pill, parentheses), dates (Nov 23, 2026-11-21, 04:31 PM, 2m).
11. **The frame places' heads**: edit a set bar and version, sheet a SHEET bar and a title row, layers
    its set bar out of view and "0 layers" while a base layer is listed.
12. **Dashed buttons** beyond the two hand-offs: `.cat-sheet-more`, `.lv-plane`, the landing's new-game card.
13. **Clipped placeholders** in narrow inputs (generate rewrite and refine, a recipe's step); sizes
    written "WxH" / "768x768" instead of ×.

#### By place

**Shell.** The status popover: "check again" and "check now" side by side, a dangling "·", the LLM
line in italics. History: "open pick →" (pick is no place). The palette: rows repeat their own place
as the hint; its foot says "projects". The landing: "start a new game" opens "open a game"; the one
card sits left under a centred hero.

**Settings.** Updates: a raw "[Errno 111] Connection refused" floats between groups. Features: "added
in 1.0.0" on every row (switches aligned: fixed). Gallery: the hint's rule stops halfway; the two
tables' columns differ. Programs: the footnote sits 300px under its table. Models: external links
underlined, in-app ones not. Model prompts: an id sans in the list, mono in the detail. Keys: an
action named "a note"; "Escape, Enter" vs the keycaps' "esc". ComfyUI: "describe render here"; the
logo in full colour among `currentColor` icons. Interval and test controls use tonal and text
buttons for the same job.

**Game.** Disk: "remove older versions…" pushed the size out of its column (fixed: under it now),
the numeric heads were mono (fixed), two prune buttons (filled prune… and tonal prune N…), orange
figures. Empty game: prune… still enabled. Licences: tells you to export first but has no action.
Pipelines: "copy into this game" on one row, "add to this game" on the rest. Prune: "the library".

**Prompts.** Empty: the detail says "Pick a saved prompt" when there is none. "1 of 12" beside
TAGS unexplained (also the catalog's form and the viewer).

**Generate.** One pipeline named three ways on one screen (tab, stepper, card). Refine: one sentence
in a 780×600 panel. Pipeline: the title still says "choose a pipeline" once one is chosen; "change
pipeline" carries a +. Saved prompts drawer 380px (patterns.md: 440). "replace" disabled with no reason.

**Recipes.** The recipe's name as a blue pill button in the head; 270px of dead space under the step.

**Assets.** "all 18" in the segment next to "all 16" in the chip; "keep shown (16)". Frame sets:
a second toolbar, KeyHints inline, a status segment of zeros. Two run chips both "Nov 23, 04:31 PM 8".
Build sprites: frames named from frame_000; "build and open pick". Compare: "remove" vs "drop it
from the comparison". The ⋯ menu runs past the window's foot. The viewer's ‹ sits over the rail; its
title bar is cut off at the right ("open in Clip Studio Paint"). The editor's "back to two docks".

**Edit.** Remove older versions' rows wrap and misalign (the dialog's);
normalise's subtitle is developer text and its foot has a ⋯; import frames lists dot-folders;
pick's tile size is a slider, not S·M·L; "runs: t 5 · vs last · no cuts ▾".

**Layers.** Hints drawn as bordered boxes; the setbar out of view; "0 layers" with a base layer.

**Sheet.** The cell select cut to "736×736 · the f"; "snap to the art's grid" wraps; the save button
was left-aligned (fixed); "+ add ▾" holds one row; "SHEET PREVIEW" on the data tab.

**Board.** The relation popup and the band's suggestion chips under the dock; the dock's stray
divider and the flask over its button; change view says sides and directions; add to catalog says
"image"; the character card's empty portrait beside a thumbnail; the sound picker (see 7); save as
palette's title vs its menu row; a folded list leaves a tiny ›.

**Catalog.** Setup has no PageHead and starts 18px further in; gaps "7 must" vs "7 to do"; the
line-up's lone blue "idle" pill and "nothing off"; gallery's KeyHints as a box mid-page; "single
direction· no sheet"; "anim type" vs "animation types"; the cell drawer's "plays its animation
anim"; the game export dialog's subtitle, twice-said folder rule and missing "+ to review" control;
variation copy assumes the character's gender ("her picture").

**Levels.** Play: capitalised finding titles, one sentence four times, the sprite drawn twice under
"spawn". The add menu has icons on every row, the board's has keys. Export says the folder rule
three times; "live link" has no control. Three yes words for picking a picture.

**Story.** Unlabelled status and owed pills; the owed pill stretched in the steps table; the kind as
radio chips, the state as a Segmented; "act 1 act 1"; the dialog view's
underlined breadcrumb; ♪ ▣ and 🔊 as icons.

#### The atlas itself

- No board shows recipes empty: recipes is off in a new game, so `#/recipes` falls through to
  generate, which opens the pipeline dialog. Neither empty state is captured.
- board-colours holds no swatch drawer; board-colour-picker has its popover closed.
- assets-review freezes a native `<video controls>` (the "one play control" decision): check the app.

### Server and libs

| Id             | Where                                                                                                                    | What is left                                                                                                                                                                                                                |
|----------------|--------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| P1             | `APP/features/make/routes/{describe,generate,prompts,renders}.py`                                                        | routes catch `KeyError` and re-raise another code; `source.not_stored`, `board.picture.gone`, `clip.picture_not_stored`, `clip.render_gone` still in `CODES`                                                                |
| P2, B16        | `features/make/routes/generate.py`, `features/core/routes/board.py` + `board_pictures.py`, `refine/refine_steps.py`      | three of six picture intakes bypass `services/picture_in.one_picture`; `wire.Upload.data` has no `max_length`                                                                                                               |
| P3             | `board_chat.py`, `board_tools/tools.py`, `core/recipe_steps.py`, `routes/board.py`, `make/routes/recipes.py`, `board.py` | a board's name found by scanning `payload()["boards"]` seven times: `Boards.name_of`                                                                                                                                        |
| P4, P21        | `features/core/board_chat.py`, `recipes/planner.py`, `features/core/routes/agent.py`                                     | the agent turn set up twice; error codes read with `getattr` where `error_of` exists                                                                                                                                        |
| P5             | `services/llm_models.py`, `board_tools/web.py`, `llm_service.py`, `comfy_service.py`                                     | the llm audit line and the ms helper written four times: `@audited` on the search, `clock.ms_since`                                                                                                                         |
| P6             | `features/frames/recipe_steps.py`, `features/make/recipe_steps.py`                                                       | steps re-check their own JSON schema by hand; `recipe.no_frameset` raised three times                                                                                                                                       |
| P8, P9         | `jobs/line.py`, `recipes/recipes.py`, `refine/refine_runner.py`, `make/tabs.py`, `board.py`                              | 13 `_save()` + `notify_all()` pairs in the line; six per-game JSON row stores hand-rolled: one `KeptRows`                                                                                                                   |
| P10, C4        | `refine/routes/refine.py`, `make/routes/tabs.py`, `core/routes/board.py`; `core/routes/projects.py` = `sources.py`       | bodies re-declaring `wire.IdBody`; `AddBody` = `SourceBody`                                                                                                                                                                 |
| P11            | `features/core/routes/audit.py`, `sync.py`                                                                               | two hand-rolled SSE streams; the audit tail polls with `asyncio.sleep`, not `AuditLog.wait`                                                                                                                                 |
| P12            | `features/make/routes/recipes.py`, `recipes/recipes.py`                                                                  | a run starts two ways; `MAX_NAME` declared twice                                                                                                                                                                            |
| P13, P22       | `features/core/routes/board.py`, `board_pictures.py`, `board_chat.py`                                                    | a picture's file from its board source resolved twice; a chat turn reads the chat file twice                                                                                                                                |
| P14            | `features/make/refine_service.py`, `features/gallery/likeness_service.py`                                                | line-list checks duplicated under `refine.*` and `likeness.*`                                                                                                                                                               |
| P16, P17       | `features/refine/refine_runner.py` (741 lines), `features/catalog/catalog_service.py`                                    | the runner is store, steps and a test-only `line is None` path; 54 one-line pass-throughs in the catalog service                                                                                                            |
| P18, P19       | `catalog/repository/catalog.py` 1952, `generate_stage.py` 1456, `render_jobs.py` 1358, `board.py` 940                    | 18 modules over 600 lines (2026-12-20); 28 functions over 60 (`create_app` 108, `_write_set_locked` 100)                                                                                                                    |
| P20            | `make/routes/recipes.py`, `core/routes/board.py`, `frames/routes/build.py`, `catalog/routes/catalog.py`                  | recipe steps registered by importing routes; `web/app.py` should import the `recipe_steps` modules                                                                                                                          |
| C5, C6, C7     | `catalog/{prompt,library}_query.py`, `repository/{library,prompts}.py`; `board.py` / `make/tabs.py`; `catalog/db/*`      | parallel query parsers and `_matches`; two row cleaners; `source_kind` columns ×4 (only if a mixin round-trips)                                                                                                             |
| D9             | `features/catalog/routes/catalog.py` (13 `remove_*`), `routes/story.py` (6)                                              | same-shaped remove and reorder routes: a route factory                                                                                                                                                                      |
| B1-B6, L8, L9  | `SW/pick.py`, `SW/animate.py`, `SW/pack.py`, `SW/web/routes/`, `tools/frame-picker/.../pick.py`                          | `save.exists` ×3, `uniqueness_from_flags` ×4, thumb and frame routes per stage: one `frames.py` (`thumbs.py` shares the rest)                                                                                               |
| L10            | `SW` animate, compose, edit, layers, operations, pack, pick, resize, size                                                | "must be one of" refused long-hand 14 times: `refusals.one_of`                                                                                                                                                              |
| L1-L3, L5      | `libs/export-{godot,unity,aseprite,json,tiled}`, `libs/workbench-export/{names,bundle}.py`                               | five free-name counters; `PICTURES` per adapter (tiled has `.bmp` for `.webp`); `_render` shims                                                                                                                                         |
| L4, T1         | `libs/export-*/tests/golden/`                                                                                            | golden inputs copied per adapter, drifted from `libs/export-model/tests/fixtures/atlas.json`                                                                                                                                |
| L6, L7, L13    | `export-model/adapter.py`, `workbench-llm/registry.py`; `APP/services/llm_reply.py`; llm, audit, sync                    | registry words not aligned (`names()`, `_by_id`); `reply_object` copies `written_object`; unused `LayeredModels`, `audited_class`, `diff`                                                                                   |
| L11            | `libs/workbench-sync/src/workbench_sync/store.py`                                                                        | the set-aside name `.corrupt-<epoch>`, not workbench-fs's format                                                                                                                                                            |
| L15-L17, H1-H3 | `tools/prompt-forge`; `tools/sprite-packer`; `tools/frame-extractor/cli.py`                                              | an `Ask` for prompt-forge's 7 kwargs; `engines.py` re-checks what `Registry.writer` does; two brace scanners in `parse.py`; frame-extractor without `UsageError`; `pixelsnap.py` does not name its copy                     |
| BE-G3, BE-G4   | `recipes/planner.py`, `recipes/recipes.py`                                                                               | the planner rebuilds a plan instead of editing it; recipes have no rename and no name-taken check                                                                                                                           |
| BE-I2, BE-I3   | `features/core/routes/agent.py`, `features/make/routes/recipes.py`                                                       | `{forgotten}` where removes answer `{removed}`; recipe runs are verb paths where renders are REST paths                                                                                                                     |
| BE-I5, BE-I8   | `libs/workbench-agent/.../log.py`, `features/core/board_chat.py`                                                         | chat `at` is epoch seconds where the app stamps ISO; chats are per-project JSON outside the `STATE` registry                                                                                                                |
| A16, K3        | the `pyproject.toml`s, `ruff.toml`                                                                                       | `uvicorn` unbounded (app, workbench-core); `known-first-party` lacks `workbench_flags`, `palette_extractor`; 16 libs without `.python-version`; no basedpyright in `schemas/workbench-api`; fastapi and numpy floors differ |

### The page

| Id                  | Where                                                                                                                 | What is left                                                                                                                                                                                                                                            |
| ------------------- | --------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| U1, U9              | `catalog/directions.ts`, `use_run.ts`, `app/review.ts` and others                                                     | hand-rolled fetches left where `useAnswer` would do (the log's sessions and usage, assets review and gaps are done)                                                                                                                                     |
| U3, U4              | `panels/level/export.tsx` / `catalog/game_export.tsx`                                                                 | the two export plans and the dialog shell are copies (the engines are shared)                                                                                                                                                                           |
| U5, U7, U8          | `panels/log/log_state.ts`, `sessions.tsx`; nine hand-wired Escapes; `build/moves.tsx`, `prompts/describe_dialog.tsx`  | `useDebouncedValue`; `onEscape` on `TextField`/`TextArea`; two `.dialog-footer`s not on `DialogFoot`                                                                                                                                                    |
| U11                 | `lib/locales/cs/`                                                                                                     | one Czech under several English keys (search settings …)                                                                                                                                                                                                |
| U12-U14, E1, E2, E4 | `style.css`, `build.css`                                                                                              | one-flex rule bodies left in `build.css`, the landing and open (the rest take `.row`, `.stack`, `.gap-N`, `.one-line`); 39 raw `border-radius: 6px/8px`; the Drawer re-padded per instance; `.pdiff`/`.plib-diff`, raw checker gradients in `build.css` |
| U15                 | `panels/log/log_state.ts` (2), `log.tsx`                                                                              | three `tailAudit` EventSources per open dock: one source, many listeners                                                                                                                                                                                |
| U17                 | `build/compose.tsx` 408, `lib/hooks.ts` 509, `board/kinds.tsx` 376, `board/chat.tsx` 336                              | files grown past ~250 lines                                                                                                                                                                                                                             |
| C2, C16             | `state/progress_model.ts`                                                                                             | `"en-US"` outside `lib/format.ts`                                                                                                                                                                                                                       |
| D5                  | `ui/check_grid.tsx`                                                                                                   | an inline toggle                                                                                                                                                                                                                                        |
| reorder             | `panels/story/outline.tsx`, `panels/level/list.tsx`                                                                   | still on `useReorderDrag`, not `ReorderList` (component-catalog §7)                                                                                                                                                                                     |
| colours             | `style.css`, `build.css`                                                                                              | 29 hard-coded `#000`, `#172dd7`, `#17181c`, `rgba(0,0,0,.6)` …; drift.md lists only `#fff` on an accent                                                                                                                                                 |
| UI-P2               | `style.css` `.rc-planner`                                                                                             | the planner band is 380px where the pinned chat is 440 (design first)                                                                                                                                                                                   |
| UI-P6, UI-W4        | `.page-head`; `panels/board/chat.tsx`                                                                                 | each place pads `PageHead`; the chat's *none* where voice says *deselect*                                                                                                                                                                               |
| click               | `PAGE/lib/range_pick.ts` (2026-11-17)                                                                                 | a plain click picks one in the catalog's gallery and toggles everywhere else; to raise on a canvas                                                                                                                                                      |

### Tests, schema, scripts

| Id                | Where                                                                                                                                            | What is left                                                                                                                                                                 |
|-------------------|--------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| T3, T4, T5        | `tests/refine/test_looks.py`, `test_likeness*.py`; `tests/e2e/frames/test_edit_*.py`; `tests/conftest.py`, `libs/workbench-agent/tests/fakes.py` | looks and likeness fake replies ×5; the pixel editor's page helpers (`shown`, `tool`, `at`) ×2-4; `ScriptedModel` in lib and app                                             |
| T8, T10, T11, L12 | `e2e/make/test_pipeline_kind.py` (`_video_graph`), `_h3`/`_music` ×5, `refine/test_looks.py`; flags and agent lib tests                          | a video graph, a pipeline import and constant-reply completers for conftest; lib test helpers copied (T6, the board note helpers, went with the 2026-11-19 batch 5)          |
| S1-S4, S7-S9      | `schemas/workbench-api/schema/paths/`, `components/schemas/catalog.yaml`, `service.yaml`                                                         | `IdBody`/`Removed` wrappers inline in ~31 paths; thumb, media and peaks responses inline; `LinkInput` ×6; an inline `project`; two inline 415s; 13 components not registered |
| S6                | `bundle-schema.sh`, `generate-docs.sh`, `generate-types.sh`                                                                                      | the redocly wrapper copied, `generate-types.sh` re-bundles                                                                                                                   |

### Found while fixing the 2026-11-19 review's tests (batch 5)

- **Flaky under `-n 6`, unexplained:** `e2e/frames/test_edit_tools.py` (slowness),
  `e2e/frames/test_sheet_what_plays.py` (the playhead moved on).
- **Untested:** `line.running` from `POST /recipe-runs/remove`;
  `refine/test_refine_routes.py::test_more_rounds_than_auto_run_allows_are_refused` asserts English, not its code.
- **Two codes, one meaning:** `character.missing` and `catalog.missing` (what=character)
  (`catalog/rows.character_of` / `find_character` keep both).
- **Library rows untyped:** `GalleryService.require`/`still` answer `Entry = dict[str, Any]`
  (pyright ignore with a reason) until library rows get a TypedDict.

### From the plans that were built (`.claude/plans/`, removed)

- **Export adapters:** no exported `.tmx` has been opened in Tiled (what `tiled-set` writes was, by
  the command line of 1.12.2, never yet in its window). A synced Godot project (a sheet's
  SpriteFrames, and a level scene with its Parallax2D, TileMapLayer, TileSet and AnimatedSprite2D)
  was imported and loaded in Godot 4.5.1, headless, on 2026-11-22: all loaded, nothing under
  `smidja/` imported. Not yet looked at in the editor or played. A tile picture smaller than the
  tile size makes Godot refuse the tile ("outside the texture"); the level export could refuse it
  first. No sheet has been imported into a real Unity project: check there that its `.meta` gives
  point filtering, whether `nPOTScale: 0` and `textureCompression: 0` have to be written too, and
  note the version here. Unity and Aseprite level adapters would be new features.
- **Board chat:** *undo this turn* (row 2 of the canvas) is not built (board.md).
- **Tools for an agent only** (`mcp_only`, agent-tools.md), what is left: layers composed onto a set
  (the layers place works on the open set only, so it needs a way to name one first), a job queued on
  the page retried, disk use read. Skipped on purpose (2026-12-22): story and levels, a recipe run
  controlled. Never: settings and keys, opening or closing games, updates, quit, the disk prune, a
  catalog restore.
- **workbench-mcp:** the outside-change toast could name the writer from the batch's `client` (a
  canvas first); neither it nor smidjactl is in the installer (mcp.md, ctl.md).
- **Picture tools on plain files** ([canvas](https://claude.ai/artifact/WmxaWTcH8haa98eZexxRTm), both
  As built 2026-12-26), left: clips in the list (`cut-list` cuts single pictures; a clip still goes
  through a recipe or the `files_…` tools one by one), ground tiles cut from one drawing, a standing
  point per figure read by the engine exports. The line-up in the app takes what is chosen in assets,
  not a character's variations by themselves.
- **smidjactl** (ctl.md), left out on purpose: a command for each of the app's own routes, starting
  the app, shell completion.
