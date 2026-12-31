# Build (frame sets and the host of the frame places)

The frame places are three places of the rail (edit, sheet, layers); pick is a mode of edit's tab
of a set, beside edit (*pick | edit* in the set bar; a clip's *decode frames…* makes a set and
opens it on pick). Their pages sit beside
this host (`stages/build/`) and their stages and routes are `libs/sprite-workbench`'s. This file is the
host: frame sets, the tabs of what a place has open, the bar
above the pages, and how each step finds its frames. Each step has its own spec
([pick](pick.md), [edit](edit.md), [pack](pack.md) (the sheet step, whose animations view is
[animate](animate.md)), [compose](compose.md)). `?stage=animate` and old "open animate" links
open the sheet step on its animations (`app/stage.ts`, `setStage`).

## Purpose
A **frame set** is the unit the frame places work on: a folder of frames plus a manifest saying
where each came from. The host makes sets (from renders, a folder, a video), takes a set's next
version (remove background, resize, normalise), makes new ones from it (mirror, duplicate, recolour,
or a take saved as a new set), opens one at a time (the game has one open set; the places hold the
sets opened lately as tabs), removes them, and mounts the step pages on whichever is open.

## What the person sees
- **Tabs of what the place has open** (editor tabs canvas 2026-12-22, https://claude.ai/artifact/KarCExcPb3a4Fnd7Be9sBf,
  the base and Q4 B), a `TabStrip` over the set bar, in place of the set select it had:
  - on edit and layers, **the sets open** (`stages/build/set_tabs.tsx`, `SetTabs`): a tab per set,
    its first frame, its name and its frames (the open one counting its current version's), the
    open set's tab pressed, *made from <set>* as its title. A tab opens its set (`POST
    /build/frames/open`), on the mode it was left on (below). × closes a tab, the last one too: the
    next tab opens (the one after it, else before), and closing the last leaves no set open (`POST
    /build/frames/close`). A right-click closes the tab, the others, those to its left or right, or
    all, as one step (every `TabStrip` but the board's has these). *open a set ▾* lists the game's sets with no tab, grouped by character
    once a set has one (sets and characters canvas 2026-11-23, C1, `setGrouping`: a character's
    sets under its name, a variation's under *<base> · <variation>*, in family order, *no
    character* last; with no set of a character, by game and footage), each with its frames and
    *made from <set>*; then *+ add footage to <game>…* and *all frame sets, in assets →* (the
    assets' frame sets chip). Edit and layers hold one list: both open sets, and the game has one
    open set;
  - on the sheet place, **the sheets open** (`stages/build/sheet_tabs.tsx`, `SheetTabs`, see
    [pack](pack.md)).
  - What is open is the game's (`stages/build/open_tabs.ts`; the game's own preferences
    `frames.open_sets` and `frames.open_sheets`, read only from the game, not the shared file): the
    tabs, the one last open and each set's mode, and the sets closed lately (8). The open set always
    has a tab: a set opened anywhere (a clip decoded, the assets, the palette, a set just made or
    renamed) comes in at the end, and a set removed or renamed away drops out. A set's tab is on
    **pick** or **edit** (Q3 B): *pick | edit* (a `Segmented`) heads the set bar on the edit place,
    and the mode is the step, so it has its address (`#/projects/<game>/edit/pick`): a reload, Back
    and the rail's edit land on it again. Each tab keeps the mode it was left on and opens on it.
  - With no set open (a restart forgets which was), a place opens the tab the game was last on (the
    sheet place its sheet); a game that never had tabs opens its newest set, as before. With every
    tab closed nothing opens: under the tab row (only *open a set ▾*) the place says **no frame
    set open** (`stages/build/recent_sets.tsx`, `NothingOpen`; Q2 B): the sets closed lately,
    newest first, as the games page lists the games opened lately, a `ListRow` each (its first
    frame, the name, *v<n> · <mark>* when it was the open one, *N frames · closed <when>*, *open
    →*), opening on the mode it was closed on; then *all frame sets, in assets →* and *pick frames
    from a clip →* (the assets on clips). With none closed lately (their sets gone), Q2 A's doors:
    *pick frames from a clip →*, *open a frame set →* and *import a folder…*.
- **Set bar** under the tabs, on the open set (`stages/build/build_setbar.tsx`, `SetBar`):
  - on edit, *pick | edit* (above); then, but on the sheet place, the open set's **version** (`VersionSelect`, `shared/frameset_versions.tsx`,
    dialog consistency canvas 2026-11-18, 2B: always shown, also with v1 alone; each option the
    version's first frame, *v<n>*, its kind as a small mono tag (`.chip.mark`: `import`, `pick`,
    `edit`, `back`, `nobg`, `32`, `art`, `h64`, …, the row's `mark`), what made it, and its line;
    sets and characters canvas 2026-11-23, D1: each version's size on disk at the row's end
    (`GET /build/versions/space.json`, read again as the versions change) and an × (*remove v<n>*,
    the `SelectBox` row's `remove`) on each one that can go, which asks first). Choosing another one switches the
    current to it (`POST /build/versions/{n}/current`, edit's hand work on its way saved first; no
    version is made, nothing lost); `a folder of frames, not built from renders` for an external
    folder; `↩ from <set>` to open the set this one was made from;
  - under the bar, once, on a set made the old way (a derive as a new set, `fold` on its row): the
    **fold band** (`stages/build/fold_band.tsx`, a `.clip-band.fold-band`), *<set> was made from
    <source> as a set of its own. Fold it into <source> as v<n>?* with *fold into <source> as v<n>*
    and *keep it as a set* (`POST /build/frames/sets/{name}/fold`, `answer: fold | keep`); *v<n>–v<m>*
    in the question, the button, its tooltip and the toast for a set with versions of its own (the
    offer's `version` and `last`, the answer's `versions`). A fold copies every version of it in as
    the source's next ones, oldest first and its current last, so that one is the current: its own
    frames `by: fold` (the mark its name's suffix, *was <set>* in the detail), the others the picks
    and edit saves they were, with their hand work (*was <set> v<k>*). The catalog's links, the
    library's provenance and the sheets naming its id move to the source, each at the number the
    version it named has there; the atlases, animation records and scenes (any set's) that name it or
    its folders name the source, as after a rename (`set_admin.renamed_outputs`), and so does a
    sheet's copy in the library folder, so saving a sheet of it again keeps its animations and renews
    the copy. A sheet that had joined the source already then names it twice, and its next save is
    refused (`pack.set_twice`) until one is taken off. Its scene, with the pictures dropped on it,
    becomes the source's when that has none. All of it is carried out of its place before anything
    else is done (`set_admin.folding`), so a file of it open in another program (Windows) stops the
    fold with nothing changed, and a fold that fails later puts it back and forgets the versions it
    added. Then its folders go, its row is stamped removed, and the
    source opens. What cannot come along goes with the set and is asked about first: the press reads
    `GET /build/frames/sets/{name}/fold` (`{hand_work, scenes, pictures}`: frames with hand work no
    version keeps, the scene and its pictures when the source has a scene) and, when any is not 0,
    opens the shared `RemoveDialog` (*fold <set> into <source>?*) with those rows; with nothing to
    lose it is one press. A keep is the row's `fold_kept_at`, and the band is not offered again. It lives on the
    child's own bar because that is where the person looks at the set it is about, and only there:
    the set list stays quiet;
  - a chip `+N kept renders not in the set` that previews them and adds them in one click
    (`add N to <set>`) or sends the person to assets. Nothing changes until the click;
  - the **replace without asking** switch (remembered, `build.replace`), sent as an `X-Overwrite`
    header on every write the pages make. Off, a sheet or a preview file that would overwrite an
    earlier one is refused and comes back as a question
    (`ReplaceAsk`: keep the old one / replace). A pick or an edit saved never asks: it is the
    set's next version;
  - **+ import…** (a folder of images, a video, your renders) and **this set ▾** (character size…
    and recolour…, on edit only; what the set can become, in the words and order
    its card in the assets' frame sets chip has, `shared/set_make.tsx`: edit with a pipeline…, mirrored copy…, make moves…
    (from its first frame); duplicate; rename set… (`RenameSetDialog`, as the
    [frame sets](framesets.md) chip has it; not for a footage set); manage sets…, which opens the
    assets on their [frame sets](framesets.md) chip; belongs to… (`BelongsToDialog`, a `rows` dialog of one *belongs to* row, a set with an id: whose it is,
    *belongs to <name>…* when it has one; `POST /framesets/character`); on the sheet place, assign to catalog…
    (not while the catalog is turned off in settings › features),
    the newest sheet saved from the set onto a character's anim type
    ([catalog](catalog.md); a set with none saved says to save first); remove set…). A set made from another
    shows `made from <set>` under its name in the select.
- With no set yet, a start page with the same three doors (folder, video, renders).
- **Clip band** (`clip_band.tsx`, `ClipPickBand`; pick from a clip canvas 2026-11-22, P1): under
  the set bar, while pick is open on a set a clip's *decode frames…* just made ([assets](assets.md)),
  one line in the info colour (`role="status"`): *made <set> from frames a – b of the clip, N
  frames. Keep the ones you want.* (*from the clip* for the whole clip), then *change the range…*
  (removes the set and goes back to the assets with the clip open in its player, to set the range
  again), *remove <set>* (removes it and goes back to the assets as they were), for each set made
  from the same clip before *or a new version of <set>* (removes it and opens that set, whose
  saved picks are its next version), and × (dismiss). It reads a note the assets hold for it
  (`shared/clip_pick.ts`, in memory, not across a reload), shows only while that set is open on
  pick, and goes once the picks are saved or it is dismissed. The host's `onBack` (the shell's
  `visitPlace`) is the way back.
- Sheets: `framesource.tsx` (import, and a clip's frames decoded: a form of rows, `FormRows` in a
  `rows` dialog, 680 wide (approved 2026-12-19, "Dialogs, one set", L2, the decode frames board):
  *from* a video or a folder of images as chips, its hint what each takes, and the path across its
  row, typed (in the desktop window *choose…*, or *choose files…* for a video, opens the system's window); a
  clip given is named over the rows instead (its picture, prompt, seed and the clip's facts, *2.0 s ·
  24 fps · 48 frames*, from `GET /generate/clip/{id}`, the probe the player reads); then the set's
  name with *free* or *taken* as its hint, a video's *range* (start *to* end, in seconds), *at most*
  so many frames (empty keeps all), a clip's *start the pick with* (*suggested frames* / *every
  frame*, `stages/build/clip_decode.tsx`) and *then* (on to a sheet), and `IfTaken` in a fold,
  *if the name is taken: <mode>*, held open while the name is taken. A clip's dialog is *decode
  frames* (TODO canvas 2026-12-19, item 5): its foot says what the decode keeps, worked out from the facts, range and cap
  (*48 frames → deer-walk · pick opens on the suggested ones*), and its commit *decode · go on to
  pick →* (*decode · on to a sheet →* with the lane). While a video decodes the dialog stays: the
  frames kept so far, of how many, and the time; the foot says *nothing is added if you stop*, and
  its cancel reads *stop* and ends it), `shared/mirror_sheet.tsx` (*mirror <set>*: flip left-right or upside down,
  into a set of its own; a form of three rows, approved 2026-12-19 D8: flip, the new set's name with
  *free* or *taken* as its hint, *if the name is taken*; the foot says *a new set · <set> stays as it
  is* and the yes is *make <name>*, *add to <name>* or a red *replace <name>*, `setCommitWords`),
  `frame_edit.tsx` (edit with a pipeline…, below),
  `shared/removeset.tsx` (says what goes, from the footprint routes, before a red delete; the
  frame sets chip uses it too), `normalise.tsx` (see
  [edit](edit.md)), `likeness.tsx` (see [pick](pick.md)).

- **Frames redrawn in place** (the set's next version, not a new set) are edit's *with AI*: see
  [edit](edit.md#what-the-person-sees); the derive op is `redraw`.
- **Edit with a pipeline…** (`frame_edit.tsx`, `FrameEditSheet`; *edit with Qwen…* until canvas G2):
  frames of the open set's current version through an edit pipeline, with an instruction (a text area). The sheet shows the frame that goes in and a strip to choose
  another; a pipeline select of the image pipelines that take a picture (the last one used is kept,
  pref `frame_edit.workflow`); the workflow's Load Image slots, each `← the frame`; the
  instruction with preset chips (`EDIT_PRESETS` in `shared/edit_render.tsx`, shared with the gallery's edit: seen
  from behind / from the front / 3/4 view / change what it holds… / change a colour… / remove… / fix hands), each also suggesting the new set's name (`<set>-back`, …); this frame
  (with 1, 2, 4 or 8 seeds, in the shared render options fold, see [assets](assets.md)) or every frame (one seed for all, so they stay alike); snap to the set's
  colours (16, from the first frame sent, pref `frame_edit.snap`); for a pipeline with a prompt
  enhancer, *skip the prompt enhancer (faster)* (pref `frame_edit.skip_enhancer`, on), which
  sends `skip_enhancer`. `render N` puts one `edit`
  render on the project's render line (so it pauses, stops and shows on the jobs page), and the
  sheet turns into its results as they land. Beside the result tiles a large pane
  (`frame_edit_compare.tsx`, canvas Fn4GGNfo S2; *frame N · against result R*) shows the frame sent
  (`catalog/frameset/thumb` at 640, that frame) against the result looked at, through the shared
  `BeforeAfter` (`ui/before_after.tsx`): *before / after* (the frame left of a `SplitHandle`, the
  result right), *side by side* (scaled the same) or *flicker* (twice a second), pref
  `frame_edit.compare` (*before / after* first). The first result to land is looked at; a click on
  a tile looks at another (its square bordered in `--accent-info`; its enlarge button still opens it
  in the viewer), and ← → (keymap scope `frame_edit`, fixed) step through them; with every frame
  sent each result is set against the frame in its place. One frame: tick the result to keep, or
  *use result R for frame N* in the pane (filled) for the one looked at (result tiles,
  `shared/edit_tiles.tsx`; *compare N…* lays the seeds side by side as before; see
  [assets](assets.md)). Every frame: all of them, in order. *make <name>* (*add to <name>*, or a
  red *replace <name>*, by the name and `IfTaken`) builds the set from them (`frames/build` with
  `from_set`), so it shows `↩ from <set>`; the source set is never touched, and every result
  stays in assets as a render labelled `<set> · frame N · edited`. Closing the sheet leaves
  the render running.
- **Could not read**: when edit, sheet or layers cannot read the frame sets as it opens, the
  place is a `CouldNotLoad` (*the frame sets could not be read*, the reason, *try again*); with
  the sets shown, a failed read again is a toast (desktop look canvas 2026-12-04, A4).

## Rules that are not obvious
- A set is a **copy**; renders are never touched. Names are 1-64 of letters, digits, space,
  `.`, `-`, `_` (`frameset.clean_name`); reserved device names, a trailing dot and staging
  suffixes are refused (`sprite_workbench.names`, Windows' rules on every system). A name that
  differs from another set's only by case (`hero` beside `Hero`) is refused in every mode and in
  a rename (`frameset.exists`, naming the other), so a game moves between Windows and Linux; a
  rename to another case of its own name is allowed, and its outputs move with it unless a file
  of their own already holds the new name (`frameset.outputs_taken`). The copies in the library
  folder follow too (`<game>-<sheet>`, `set_admin.copies_renamed`): each goes to the name the next
  save looks for, its entry with it, and its atlas names the set as it is called now, so that save
  renews the copy the catalog's slots play. One whose new name is taken there, or that is open in
  another program, keeps its name.
- `mode` is `new` (refuse an existing name), `add` (append) or `replace` (swap the whole set;
  the old one is kept until the new one is complete). Replacing a set also deletes its versions
  and cutouts, because they address frames by position, and with the cutouts everything kept beside
  them: edit's hand work (`.edit/`), `anchors.json`. Wherever a set is made (the import sheet,
  build sprites, the mirrored copy, frame edit's results) the mode is one `ChipGroup` captioned
  *if the name is taken*, *add to it · replace it · new name* (`IfTaken`, `shared/replace_set.tsx`,
  dialog consistency canvas 2026-11-18, 3A; in a form of rows the two are `SetNameRow` and
  `IfTakenRow`), always in the same place, *new name* chosen to begin
  with; it is sent only while the name is taken (else `new`), and the yes waits while a taken name
  is on *new name*. Once *replace it* is chosen on a taken name, a warn line under the chips says
  what goes (*Replacing <set> drops what was made of its frames: N versions, N cutouts, hand work on
  N frames*; the footprint route's counts, `hand_work` being the frames `.edit/` keeps work for).
  The choice is the answer: nothing is asked a second time. The server does not ask either: a
  `replace` sent by anything else (a recipe, the API) replaces.
- **Versions** ([ADR 0004](../../adr/0004-frame-set-versions.md), sprite-workbench
  `versions.py`). A set's frames have versions: v1 is the set's own folder, and every pick save
  and edit save is the next version (the newest number made plus one, `last` in `versions.json`,
  never made again even when that version was forgotten), a folder `versions/<set>/<n>/` that is never
  written again (`versions.json` beside them lists them and says which is `current` and which
  one edit works on, `edit_base`). Pick, pack, compose, a layer from the set and the catalog read
  the current version; edit reads `edit_base` and lays its kept hand work (`cutouts/<set>/.edit/`)
  on it, writes its cutouts to `cutouts/<set>/`, and its save copies them in as the next version
  (a real copy: edit writes over its cutouts in place). A pick save writes to the scratch
  `versions/<set>/.pick/`, which is moved in, and edit works on it from then on. Pick chooses from
  what the current version was picked from when it is a pick (its `base`), so picking again offers
  every frame, not only the ones kept (`Versions.pick_source`); a base whose folder is gone falls
  back to the pick itself. The pick stage's `input`, `count` and `revision` in the state are of
  what it chooses from. Going back to
  version k only switches the current to k (ADR 0004, amended 2026-11-22): no version is made and
  the ones after k stay, so the next save on top of k is the newest plus one, made from k (a pick
  from what k was picked from when k is a pick, else from k; an edit save from edit's base). Edit
  then works on what k was made on when k was an edit save (a base no longer kept, or an edit save
  from before 2026-11-23 that kept no work, falls back to k), else on k itself. An edit save keeps
  the hand work it was saved with (`versions/<set>/<n>/.edit/`), and a switch to k makes edit's
  cutouts and work k's (ADR 0004, amended 2026-11-23): an edit save's own cutouts and work, any
  other version none, so edit never lays a later save's work on an older version. Work no version
  keeps (changed since its last save, or a pre-2026-11-23 save's) is set aside first (`cutouts/<set>/.unsaved/<when>/`), not dropped. The assets band's and the viewer's *make v<n> the current* is the same
  switch (`POST /framesets/versions/{n}/current`). Rows `by: revert` (*back to v<n>*) are the
  copies going back made before then; they stay versions like any other. What is protected follows
  the switch. A version can be removed (its folder goes; ADR 0004, amended 2026-11-23 c)
  but not v1, the current one, edit's or the one the current pick was made from
  (`versions.kept_why`, refused `versions.keep_this_one`), nor one something else names
  (`services/version_holds.py`: a sheet packed from it, a catalog link naming the set at that
  version, a sheet or animation in the library made from it; the studio hands these to the
  workbench as `version_holds`, refused `versions.in_use`). Removing is all or none, and a number
  is never made again. **Removing versions** (sets and characters canvas 2026-11-23, D1): a
  version row's × and *this set › remove older versions…* ask with `RemoveVersionsDialog`
  (`shared/version_remove.tsx`; since 2026-12-19 the one set's D3, a form of rows 680 wide):
  *remove older versions of <set>* (named *remove N older versions of <set>?*), a *keep newest*
  row (1 to begin with: every older one that can go is ticked; raised, that many of the newest
  stay unticked; not on the × or edit's versions tab), then one list, newest first, scrolling
  inside the dialog with its head held: a tick, the version with its mark and what made it, when,
  its size, every one that can go ticked (the ×: only its own), the ones that stay a locked row in
  their place with why beside the lock, in the board's words (*the current*, *the set's own
  frames*, *edit works on it*, *the current pick was made from it*, *sheet <name> uses it*,
  *<name> links it*, *<name> in assets was made from it*; edit's versions tab and a save's note keep
  `keptText`'s *kept: …*). *versions* has a `HelpTip`, the guide's help line on removing versions
  (`app-build#removing-versions`); the foot says what the ticked ones free and *cannot be undone*, then
  *cancel* and the red *remove N versions*. The disk place's prune clears the
  older versions of every set, keeping each set's newest few ([disk](disk.md)), and a
  version whose folder is gone drops out of the list. A set from before versions is read in once
  when its stages are first built: `picked/<set>` as v2 (picked from v1), and `cutouts/<set>` as
  v3 while they were saved from the frames edit read then (`work.cutouts_of`). Nothing is deleted
  on the way. A look (the set listings, the frame sets place's versions, a thumbnail, the
  catalog's stages, a prune) reads `versions.json` as kept (`versions.stored`) and never reads a
  set in; the catalog's thumbnail, the game export and the levels find such a set's cutouts or picks
  where they are (`chain.shown_frames`). A mirrored copy and a duplicate read it in first, so they
  have its picks and cutouts.
  `GET /build/versions.json`, `GET /build/versions/space.json`, `POST /build/versions/{n}/current`,
  `POST /build/versions/forget {numbers}`, `DELETE /build/versions/{n}`.
- **A sheet is named.** `Workbench(sheet=)` packs `sheets/<sheet>.png` (the set's own name by
  default), never named after the version folder it reads.
- **A take of the set is its next version** (sets and characters canvas 2026-11-22, A1; ADR 0004,
  amended 2026-11-23 b). Remove background, resize and normalise (`POST /build/frames/derive`,
  `into: version`, the default) make the open set's next version, `by: derive`, through
  `versions.derived`: the row's `what` says what made it (*background removed · pixel*, *resized ·
  32x32*, *normalised …*), `detail` the knobs, `mark` the operation's suffix; edit then works
  on it, its unsaved hand work set aside first. The answer is the set as built, with `version`.
  Edit's background removal in a host is keyed on the page and saved as an edit save, the version
  reading *background removed · <method>* and marked `nobg` ([edit](edit.md)). Nothing is edited in
  place: the versions before it are the way back.
- **Frames taken out are the next version** (F1). Edit's *remove this frame…* (`POST
  /build/edit/remove {indices, anchors, revision, replace}`, `remove.remove_frames`) copies edit's
  frames but those into the next version through `versions.removed`, `by: remove`, mark `remove`,
  `what` *removed frame 2* (*removed 3 frames*, `detail` *frames 2, 4, 5*), made on edit's base, and
  edit works on it. Nothing kept by frame is re-keyed by hand: the hand work and the anchors are
  kept by the frames' names, so the frames after a removed one keep theirs. Over an edit save (the
  current is not edit's base) the frames kept are cut out again as a second version, an edit save
  on the first, so the current still carries the hand work. `replace` forgets the version current
  before as a save's does. Logged as `built` (`mode: version`, `source: remove`). Refused for no
  frame, one the set has not and every frame: a set keeps at least one ([edit](edit.md#removing-frames)).
  Compose's layers made of the set's frames follow them in the same request; the saved sheet is
  not touched, and packed again carries its animations by file name, so nothing shifts by one.
- **A sheet packed again carries its animations by file name** (F1). When every file a set has now
  was on the sheet before (the same, some removed from the set, or some left off the sheet), each
  animation frame moves with its picture and one whose file is gone drops out; the knobs' `frames`,
  `runs`, `holds`, `repeats` and `durations` follow the positions kept (a range shrinks to its frames
  kept, one with none goes). An animation with no frame left goes, named in `animations_changed`.
  Otherwise a set's n-th frame is its n-th while it has that many (`pack.carried_animations`).
- **A save can replace the current** (TODO canvas 2026-11-24, 3A; ADR 0004, amended 2026-11-24).
  Edit's save and a take as a version take `replace: true`: the next version is made as always,
  then the version that was current before it is forgotten in the same request
  (`Versions.replace`, `Workbench.replace_version`), unless something keeps it (`every_kept`: the
  first, edit's base, the current pick's base, or a sheet, a catalog link or the library through
  `services/version_holds.py`). The answer's `replaced` is `{n, kept}` (`kept` null: it went; else
  why it stayed), null when not asked or for a new set; the new row records `replaced: <n>`. The
  number is never used again. A held version is no refusal: the save stands and the toast says
  *saved v6 · v5 kept: sheet fox uses it* (else *saved v6 · replaced v5*). Where the page chooses it,
  and *after each save keep the newest N*, is [edit](edit.md).
- **A new set** is still made by mirror, duplicate, recolour, layers → set, a split, and a derive
  asked for as one (`into: set`, an optional `name`: edit's *save as a new set…*). Each opens the
  new set and leaves the source as it was; the row records `made_from_set` and `made_from_version`
  ([ADR 0007](../../adr/0007-frame-sets-are-catalog-rows.md)). A derive's name, when none is given,
  comes from `frameset.free_name(<source>-<suffix>)`: `nobg`, `art` / `64` / `64x48`, `h<height>`;
  a name given is cleaned, and a set of it is refused (`frameset.exists`). An `into` neither
  `version` nor `set` is `frameset.into_unknown`; a recolour is always a new set.
  Mirror and duplicate (`POST /build/frames/{mirror,duplicate}`) take the frames of the source's
  current version (its picks, its cutouts), each keeping the render, seed and prompt its frame
  records, whatever version it is read from (`frameset.frame_records`: a version holds PNGs, a
  sequenced one its frames' places before their names); duplicate's `current: false` copies the
  frames the set was first made with. Duplicate takes a `mode` like any set made.
  Mirror, duplicate and `POST /build/recolour/sets` carry the version's `anchors.json` (`services/set_anchors.py`), each
  frame's marks under the name it has in the new set, a mirror's turned over with its frames; a set
  added to keeps the marks it had.
- Recolour is a derive op too (`recolour`, suffix the look's name; the new set's manifest keeps
  the moves and the group table, so it can be made again), and edit's only op that can also
  land in place ([edit](edit.md)). `POST /build/recolour/sets` runs it over several sets: the
  open one first, then any set of the same family (sets sharing a root in the item history,
  walked up 12 steps), each by the look's own table. The anchors go along, as a copy's do. With `pack`, a new set whose source has a saved sheet is packed as that sheet was:
  the knobs are read back from the source's atlas (layout, trim, padding, columns, background,
  engine files, pixel snap, the other sets on it) and its animations carried; a pack that is
  refused leaves the set made and a `note`. With `variant`, the catalog character whose
  animations use the sets gains *<character> · <look>* (`variant_of` it, status in progress),
  with a slot per recoloured set and no sheet until the pack fills it; made again, the same
  variant is updated.
- The set bar's *this set › recolour…* (on edit) shows edit's colours tab.
- An edit (render kind `edit`, `RenderJobs._prepare_edit`) keeps each frame it sends as a
  reference of the project first (`references/`), so a set changed or removed while the render
  waits does not change what it edits. The node the workflow edits gets the frame; a reference
  beside it gets nothing (taken out of the workflow), the frame again or another picture, chosen
  per slot in the dialog (`SlotStage`, `slots`) as a picture's edit does. The results are held under no
  prompt and out of the last run (`retry(merge=False)`), each with `edit: {set, frame,
  instruction}`, and are recorded in the history as `edited from` the set. A restart re-asks
  an edit whole; it keeps no plan to resume from. An edit may send held pictures (`images`)
  instead of a set's frames, with its own `label`: each result is then linked to its picture as
  its start frame (the catalog's missing directions make their clips this way). `tags` are only
  the edit's own words (`edited`, `rotate` and a side, `moves` and a move, a character's name,
  at most 12); the server puts on each result first what its picture carries by hand or by a
  rule (a held render's row, the library entry a kept `ref:` copy came from, a frame's render),
  then these as the app's (`TagService.inherit`). A word too long to be a tag is left off and
  the edit runs; one that does not fit is cut, never a tag of the picture.
- A set that is only a folder of frames (an "external" set) has no manifest: it can be mirrored
  but not duplicated or removed.
- A new set, or one renamed, cannot take the name of a sheet named apart
  (`frameset.sheet_exists`): its own sheet would be that sheet's file. A name the app makes up
  steps past it (`Studio.free_set_name`).
- Deleting a set removes its `versions/`, `picked/`, `cutouts/`, and every file of its sheets
  (its own and the ones started from it, `services/sheets.py` `of_set`: `sheets/<sheet>.*`, the
  engines' files too) with their `anims/<sheet>.*`; the sheets it started drop out of
  `sheets/sheets.json`. A file of another set or sheet whose name starts with the name and a dot
  (`fox.2.walk.gif` beside set `fox`) is not its. The footprint, a rename and the prune rules read
  the same list; sets made from it keep their own frames. It goes whole or not at all: the set's
  folder and all of that are carried aside first (`services/carried.py`, as a rename), so a file open
  in another program (Windows) refuses the removal with nothing gone, and it can be asked again.
- Every made set is recorded in the lineage store, so item history can walk back through it.
- A step's page is imported the first time it opens (`build_host.tsx`, `PAGES`); a session that only
  makes images never pays for it.
- The build pages' stylesheet (`static/build.css`, served as `/build-ui/style.css` by
  `features/frames/routes/build_ui.py`) is scoped to `.build-scope` (`web/scopecss.py`). Its
  `:root` tokens are wrapped in `:where()`, so this app's tokens win; and no scoped rule reaches
  inside this app's own pieces on the page: dialogs (`.dialog-scrim`), viewers (`.lbx-scrim`) and
  the toolbar, menu, gallery and empty state the host hands a stage, each in a `.host-ui` box
  (`display: contents`). A piece of this app given to a stage goes through `island()` in `build_host.tsx`.
- The pages ask the host through hooks their `api.ts` exports and `build.tsx` sets: `onExists` (a
  refused overwrite: replace it?) and `onConfirm` (`askFirst`: a step that cannot be undone,
  answered with a `ConfirmDialog`), plus `setExtraHeaders` for the "replace without asking"
  switch.
- The page is made again (a React-style `key`) when the folder, the stage revision, or the
  count of frames added changes. Stage `revision` is a stamp of the frames a stage reads; a write
  made on stale frames is refused with 409 (`Workbench.require_revision`): picks, edit's work and
  saves, a sheet, the sheet's animations (`animate`'s revision, which each of their answers names
  anew, since a flip writes the picture again), the scene's layers and *make a set of it…*. So is
  a read of the frames by position: `edit/source`, `edit/frame`, `edit/work.json`,
  `pick/sizes.json`, and the pictures the browser keeps (`thumb` and `frame` of pick and animate,
  `compose/base` and `compose/base-thumb`) take it as `v`. A 409 for frames the page is itself
  leaving is not said (`movedPast`, `lib/looks.ts`).
- What still waits to be sent goes before another set opens (`beforeProjectChange`, `lib/api.ts`):
  edit's hand work and the scene's layers. So every call that can move the open set (open, close,
  build, import, mirror, duplicate, rename, remove, recolour, a layered set, the picture editor, …)
  goes through `changingSet`; an import, which may take minutes, sends what waits first and counts
  as the change once it answers. `tests/ui/test_open_set_changes.py` lists them.
- Edit's looks (the size survey, the resize preview, a keyed frame, the methods a frame refuses)
  read the open set's frames too, so they go through `lib/looks.ts`: a change of what is open
  (another game, set, sheet or version, a derive) waits for the looks on their way, and a look
  asked during one waits for it and the next build state read, then goes only if its revision is
  still the edit stage's; otherwise it is dropped unanswered, its page about to be made again.
  When no read follows a change within 3 s, `looks.ts` makes one itself; if that says nothing,
  the looks go anyway (a 409 is seen, a freeze is not).

## State
- Sets: `<project>/frames/<name>/` with `frame_000.png ...` and `frameset.json`, and a row of the
  game's catalog ([ADR 0007](../../adr/0007-frame-sets-are-catalog-rows.md), `set_rows.py`): its
  `id` (what links, a library sheet's provenance, `sheets.json` and the history name), whose it is
  (`character_id`: a character's render or a set made from one, or the first character whose slot,
  portrait or picture links it), and what it was made from (`made_from_set`, the source's version
  then, `made_how`, the clip). Every studio path that writes a set records its row (`_opened`); the
  set lists give one to a set found without (`with_rows`), and answer `id`, `character_id`,
  `made_from_*` and the clip beside the name, `from` read from the row. The manifest's
  `source` is for the tools and is not read for *made from* where a row says it. A frame
  records the render it was copied from (`render_id`), its seed and prompt, never tags (an
  older manifest's are ignored and left out of a copy): a sheet's or an animation's tags are
  derived when it is saved (`gallery.frame_tags`), its frames' renders' tags as their assets
  rows carry them then, the ones most frames share first, then in the order first met, at
  most 12, as the app's. A tag renamed or removed after the set was built is renamed or gone
  on the sheet too; a frame from no render brings none.
- Stage outputs under the project's output root: `versions/<name>/` (`versions.json`, `<n>/`), `cutouts/<name>/`,
  `sheets/<name>.png` + `.json`, `anims/<name>.<ext>`. All gitignored.
- The open set (`Studio.active_set`) and each set's built stages (`Studio._benches`, one
  sprite-workbench `Workbench` per set, measuring every frame on first use).
- Measuring a new set is watched through the progress board (`measuring frames`), and said once
  (`stages/build/use_opening_sign.ts`): with no set on screen yet, a bar and a count under the place's
  anvil (*reading the frame sets…*); with another still there, in the one toast *opening fox…*, which
  stands from the click on the tab until the new frames show, with *jobs →* and *stop* while it measures.
- A save belongs to the game whose set it ran on (`Studio.holds`, `Registry.studio_holding`):
  its log, library entry and catalog slots are that game's, even when another game was opened
  meanwhile (a recipe's pack); a game closed meanwhile answers `project.none_open`. A slot names
  the library copy of the sheet only when that copy's atlas `source.dir` is this set's frames,
  one of its versions or its cutouts.

## Routes
`features/frames/routes/build.py`, prefix `/build`: `state.json`, `frames/{sets,newer,build,import,mirror,
duplicate,footprint,open,close,derive,shown}`, `DELETE frames/sets/{name}`, `frames/sets/{name}/{rename,fold}`,
`layers/make-set`, `sheets`, `sheets/{open,new}`, `likeness`;
`features/frames/routes/recolour.py`, prefix `/build/recolour` (see [edit](edit.md#routes)). The step routes
(`/build/pick/*`, `/build/edit/*`, `/build/pack/*`, `/build/animate/*`, `/build/compose/*`,
`/build/versions*`) are
sprite-workbench's own routers mounted whole under the prefix. Contract: `schemas/workbench-api/schema/`.

## Code map
- `static/stages/build/` (`build.tsx` host, with `set_tabs.tsx`, `sheet_tabs.tsx`, `use_open_sets.ts`
  and `open_tabs.ts` (the tabs and what the game has open), `recent_sets.tsx` (nothing open),
  `build_setbar.tsx` (the set bar), `build_host.tsx`
  (what the pages are handed), `build_actions.ts`, `build_sheets.tsx` and `clip_band.tsx`; `framesource.tsx`,
  `clip_lane.tsx` with `lane.ts`, `static/shared/mirror_sheet.tsx` (the mirror dialog), `frame_edit.tsx`, `normalise.tsx`, `likeness.tsx`,
  `moves.tsx` with its `moves_*` parts; the pages `pick.tsx` (with `pick_parts.tsx`,
  `pick_model.ts`), `edit/`, `pack/`, `animate/` (each
  `pack.tsx` / `animate.tsx` with its `pack_*` / `animate_*` parts), `compose.tsx` with its `compose_*` parts, with `api.ts` their routes' client,
  `zoom_box.tsx`, `frame_lightbox.tsx` (`Slider` is `static/ui/slider.tsx`), `stage_hooks.ts` (`useKnobs`;
  the undo history is `static/lib/history.ts`),
  `stage_keys.ts`), `static/build.css`, `features/frames/routes/build_ui.py` (the scoped stylesheet), `features/frames/build_flow.py` (`BuildFlow`: what a save records), `features/frames/layers.py` (the sets a layer may come from), `features/make/render_jobs.py` (the `edit` render), `static/shared/removeset.tsx`, `static/shared/version_remove.tsx` (removing versions), `services/set_admin.py` (footprint and removal), `services/set_anchors.py` (the anchors a copy carries), `services/version_holds.py` (what holds a version)
- `studio.py` (sets, derive, bench), `frameset.py` (the on-disk format), `set_rows.py` (the
  rows), `lineage.py`
- `libs/sprite-workbench/src/sprite_workbench/chain.py` (`Workbench`: what each stage reads;
  `current_frames`, which `features/frames/layers.py` asks too), `versions.py`, `work.py`
- `static/shared/replace_set.tsx`
- `features/frames/sprite_work.py` (a set made, picked, keyed, cleaned, sized and packed for
  someone who is not on the page: the agent's sprite tools and the sheet recipes' steps)
- Tests: `tests/frames/` (`test_sprite_tools.py` the agent's), `tests/make/test_frame_edit.py`, `tests/e2e/frames/`
  (`test_open_tabs.py`, `test_mirror_set.py`, `test_remove_set.py`, `test_frame_edit.py`,
  `test_replace_set.py`, `test_set_versions_remove.py`), `tests/frames/test_version_removal.py`,
  `libs/sprite-workbench/tests/test_chain.py`.

## Decisions and open
- 2026-12-22, the agent's sprite tools (group `sprites`, [agent-tools](../agent-tools.md)): an
  agent or a recipe takes a set through the same pages' saves with nobody on them
  (`sprite_work.py`). It never changes the set the person has open (`Studio.build`,
  `import_folder` and `import_render` take `opens=False`) and each step is the set's next version,
  as a page's save is. Picks take the pick page's suggestions (spread over the set) or a set
  number of poses (`PickStage.poses`, `loop` from one round); one size is normalise with every
  frame forced and the cell grown, so the feet land on one line; a set with no strays to clean
  goes on as it is; the sheet's animation is every frame, made again in its place when the sheet
  has one of that name.
- 2026-12-22, editor tabs canvas (https://claude.ai/artifact/KarCExcPb3a4Fnd7Be9sBf): picked Q1 B (a
  clip's first click stays the decode frames dialog, then pick), Q2 B (nothing open: the sets open
  lately, Q2 A's doors without any), Q3 B (pick a mode of the set's tab, its address the step's)
  and Q4 B (sheet and layers take the editor's tab row), on the base's core (edit's tabs, one per
  open set, no set select). Chosen where the boards are silent: the game has one open set, so edit
  and layers share their tabs and the open set always has one, wherever it was opened; closing the
  last tab closes the set on the server (`POST /build/frames/close`) rather than hiding it on the
  page, so a set opened from elsewhere always shows; the sheet place keeps the sheets as tabs but
  offers the sets closed lately when nothing is open; the tabs live in the game's preferences
  (no new store); *this set › pick again…* went, the switch is the way to pick; the recent rows
  are `ListRow`s with the games page's *… ago* words, not its cards. Not built: Q3 A's crumb, the
  base's rail renames (*render*, *editor*), the frames place's removal.
- 2026-11-18, review batch 2 (BE-U1): the build half saves no composed animation any more
  (`compose/save` and the app's `BuildFlow.compose` are gone); layers makes a set
  ([compose](compose.md)), and catalog scenes are kept but not made from it.
- 2026-11-15, cutouts behind the picks: with cutouts of earlier picks on disk the sheet packed
  the new picks until a restart and the old cutouts after it. Of the two, the picks win: what
  was picked last is what is packed, and the band says the hand work is not in it yet. Not
  chosen: packing the old cutouts (a sheet missing the frames just picked), a mix of cutouts
  and picks per frame (two sizes on one sheet after a resize), cutting out again by itself on a
  pick save (it would write cutouts nobody looked at). Replacing a set asks instead of keeping
  the hand work: it is addressed to frames the set no longer has. The remove-set dialog
  counts hand work as a row of its own (*frames with hand work*), when there is any.
- 2026-11-15, gaps canvas (https://claude.ai/artifact/NSo3cvjqZ7989fa8nuoXXo), 8: a set and a
  frame are on the make list. A frame in pick has it on right-click (`pick_menu.tsx`; *make from
  this picture*, on `<set> · frame N`): a make that starts from it keeps the frame in assets
  first (`POST /library/keep` with `frames`, once per frame). Pick shows what the current pick was
  made from, so its menu names that version (`stages.pick.version` in `state.json`), and a frame
  named without one is the current version's. A set's edit with a pipeline is a
  session dialog (`FRAME_EDIT`): launched it closes, the jobs page opens it on its results (*make the
  set…*), *let it go* leaves the results in assets and makes no set, and any place opens it on
  any set of the game (`openFrameEdit`; its frames are read by the set's name,
  `/catalog/frameset/thumb` without `project`). The mirror dialog is `shared/mirror_sheet.tsx`
  and names its set (`source`).
- 2026-10-30, generate + compose ideas canvas (https://claude.ai/artifact/RDb7iQSugTfJyhZZPWK6D7), G2: *edit with Qwen…* is
  *edit with a pipeline…*, named for no one model; it lists every image pipeline that takes a
  picture, and the renders in assets have it too ([assets](assets.md)).
- The standing height of the catalog character the set belongs to (`/catalog/standing.json`) is
  passed to the pages as `standing`, so pick, edit and normalise offer it as a target; normalise
  also takes a frame of the set as the target (TODO canvas 2026-11-18-b, S3, [edit](edit.md)).
- Edit with a pipeline, asked (`frame_edit.tsx`, `EditAsk`): a tool (`Dialog size="tool"`,
  `TwoPane`; approved 2026-12-19, D22), titled *edit <set> with a pipeline*. The left is *what goes
  in*: the pictures the pipeline takes stand on a stage in its order, each with *picture N · …* and
  its node (`<title> · <id>`) under it (`SlotStage`, `shared/edit_slots.tsx`); the frame worked on
  large, a reference a slot (dashed and saying it is taken out while it gets nothing) with its
  switch under it (*nothing*, *the frame*, *another picture…*; a click on the other picture chooses
  another). The set's frames are a strip under the stage: with *this frame* it chooses the frame
  sent, with *every frame* the one shown. The column: pipeline, instruction and its presets,
  *frames* (*this frame*, *every frame (N)*) with one line of what it means, render options. The
  foot says what goes on the line (*you pick one* or *one seed for all*, *a new set*). The results
  step is a tool too, titled the same: the results and the comparison on the left, the new set's
  name in the column; its foot *close*, *let it go* (once done) and *make <name>* (or *add to* /
  *replace*). Closed, either step keeps where it was, by the set: what was asked for until it is
  sent (`askDrafts`), the result picked and the name typed until the set is made (`pickDrafts`).
- Edit with a pipeline (feature ideas canvas, 4A·1 and 4A·2, 2026-10-24) is a general edit, not a
  turnaround: the catalog's missing-directions dialog (4A·3) is built on it
  ([catalog](catalog.md)). Not built yet: a slot left out of
  the graph from the sheet, the flicker check between neighbouring frames, "the start of a clip…",
  adding a pick to the character's references, likeness scores on the results, "back to the
  set's size" and "cut out like the set". Untried on a real ComfyUI with the Qwen-Image 2.1 edit
  workflow.
- sprite-workbench was a standalone app; it is now a stages library (git tag
  `sprite-workbench-standalone`). 2026-10-30: its pages moved here (`stages/build/`), ending the
  copies of the shared controls it kept so they could run alone, the import map that swapped
  those copies for this app's, and the `/build-ui/` module route (the copies that stay are in `CONTRIBUTING.md`, *Copies that stay*).
- 2026-10-26, UI consistency canvas (https://claude.ai/artifact/CuWEhZbkfKfDPbBHTzbjJc), board 3
  (I2, S2, N2, L2): *edit with a pipeline* without an image pipeline is a needs note going to the
  pipelines tab; normalise and the build host wait with a `Loading` saying what they read.
