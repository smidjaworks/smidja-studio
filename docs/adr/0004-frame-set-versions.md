# ADR 0004: a frame set's frames have versions; the picks and cutouts chain goes

- **Status:** accepted (2026-11-17), amended (2026-11-22: going back switches the current; 2026-11-23: an edit save keeps its hand work, a take is a version, versions can be removed; 2026-11-24: replace; 2026-11-30: frames taken out are a version)
- **Deciders:** ppincak
- **Touches:** `libs/sprite-workbench` (`versions.py` new, `chain.py`, `services/saves.py`,
  `web/routes/versions.py`), `apps/asset-workbench` (`studio.py`, `services/set_admin.py`,
  `features/core/prune.py`, `features/catalog/catalog_links.py`, `features/frames/layers.py`,
  `features/frames/build_flow.py`, the build pages), `schemas/workbench-api`
- **Related:** `docs/spec/sections/build.md` (*Versions*), the build places rethink canvas
  (2026-11-17, boards K, K2, O, B)

## Context

A set's build half was a chain of folders, each written over in place: `picked/<set>` (pick's
save), `cutouts/<set>` (edit's save), then the sheet. What edit and pack read was worked out
from which of these existed and whether the cutouts were still *current* for the picks
(`chain.stage_inputs`, `work.cutouts_of`); picks saved again left the cutouts *behind*, and the
page carried a band to cut out again. A pick or an edit could not be undone, nothing showed
what a set had been through, and the canvas's new places (edit and sheet as places of their
own, the assets place showing a set's history) needed a history to show.

## Decision

1. **A set's frames have versions.** v1 is the set's own folder (nothing copied). Every pick
   save, edit save and going back makes the next version: a folder
   `<output_root>/versions/<set>/<n>/`, never written again. `versions.json` beside them lists
   each (`n`, `what`, `detail`, `at`, `count`, `by`: import, pick, edit or revert, `base`) and
   says which is `current` and which one edit works on (`edit_base`).
2. **Every stage reads the current version, except edit and pick.** Pick chooses from what the
   current version was picked from, when it is a pick, so picking again offers every frame. Edit reads `edit_base`, lays its
   kept hand work on it and writes `cutouts/<set>/` as before; its save copies the cutouts in as
   the next version. So the hand work is never laid on twice, and edit's engine is unchanged.
3. **Going back is a new version on top**, never a rewind: the versions after it stay.
4. **A set from before** is read into versions once, when its stages are first built:
   `picked/<set>` as v2, the cutouts as v3 when they were current. Nothing is deleted.
5. **A sheet is named** by the workbench (`sheet=`, the set's name by default), not after the
   folder pack reads, so a version folder never names a sheet.

## How it works with the rest

- The stage routers gain `/versions.json`, `/versions/{n}/current` and `DELETE /versions/{n}`.
- The footprint and disk sizes count `versions` instead of `picks`; prune's `built-versions`
  clears older versions (not the current one or edit's); a version whose folder is gone drops
  out of the list.
- The catalog's stage check reads `versions.json` (a pick or an edit version) besides the old
  folders.

## Costs

- Disk: every version is a copy of its frames (going back hard-links when it can). Prune clears
  the older ones.
- A version cannot be edited; a mistake is undone by going back, not by fixing the version.

## Amendment (2026-11-22): going back switches the current

Point 3 is replaced: **going back to a version switches the current to it**, and no version is
made. The versions after it stay; the next save (a pick, an edit save) on top of it is the newest
number plus one, made from it. Edit then works on what it was made on when it was an edit save,
else on it.

Why: the set bar's version select is how a person looks at an older version, and each look made a
copy on top (v2 chosen made v6, v3 then v7, ...). The list filled with *back to v<n>* rows nobody
meant to make, and what was the newest moved every time. A switch is what choosing in a select
says.

So: `versions.json` also keeps `last`, the newest number made, so a number is never made twice
now that a version after the current can be forgotten or pruned. What is protected follows the
switch (the current, edit's base, the current pick's base). Rows `by: revert` made before this
stay as they are, versions like any other; nothing makes them any more, and going back no longer
hard-links.

## Amendment (2026-11-23): an edit save keeps its hand work, a switch restores it

An edit save's version keeps the hand work it was saved with (`versions/<set>/<n>/.edit/`, a copy
of `cutouts/<set>/.edit/`), and switching to a version makes edit's cutouts and work that
version's: an edit save's own cutouts and work, laid again on what it was made on; any other
version with no work, edit working on it itself. An edit save from before this keeps no work, so
edit works on its cutouts as they are. Work no version keeps (changed since its last save, or the
newest such edit save's) is set aside first (`cutouts/<set>/.unsaved/<when>/`), never dropped.

Why: the work lived only in `cutouts/<set>/.edit/`, one for the set, so edit laid the newest
save's work on whichever version was switched to. v2, v3 and v4 saved from edit, then v2 chosen,
showed v4 in edit, and saving there made a copy of v4: every older version looked overwritten by
the newest, though their folders were never written (reported 2026-11-23).

## Amendment (2026-11-23 b): a take of the set is its next version

Removing the background, resizing and normalising (the derives) now make the open set's **next
version**, `by: derive`, through `versions.derived`, not a new set named `<set>-<suffix>`. The row
says what made it (`what`: *background removed · pixel*, *resized · 32x32*), with the knobs in
`detail`, and its kind in `mark`: the operation's suffix (`nobg`, `32`, `art`, `h64`); every other
row's mark is its `by` (`import`, `pick`, `edit`, `back`; an edit save that removed the background
is `nobg`). The version select shows the mark as a small tag. A derive's version is what edit then
works on, its unsaved hand work set aside first as an edit save's would be.

What is still a new set: a copy (duplicate), a mirror, a recolour, layers made into a set, a split,
and a derive asked for as one (`into: "set"`, with a `name`: edit's *save as a new set…*). These
record where they came from (`made_from_set` and `made_from_version`, ADR 0007).

A set made the old way (`made_how` a remove-background, resize or normalise, from a set that is
still there) is offered once, on its own row in the set list (`fold`), to fold into its source: its
versions are copied in as the source's next ones, oldest first and its current last, so that one is
the newest and the current (`Versions.folded`). Its own frames are `by: fold`, the mark the suffix
of its name, *was Fox-nobg* in the detail; each version after them stays the pick or the edit save
it was, its base renumbered and its kept hand work with it (*was Fox-nobg v3*). The catalog's links,
the library's provenance and the sheets naming it move to the source, each to the number the version
it named has there; every atlas, animation record and scene naming the set names the source, as
after a rename (`set_admin.renamed_outputs`); its scene moves when the source has none; then it is
removed (`removed_at`), its sheets and animations kept under the source. What cannot come along (hand
work no version keeps, a scene when the source has its own) is asked about first and goes with the
set. *Keep it as a set* is remembered in the row (`fold_kept_at`) and the offer is not made again.
(Until 2026-12-27 a fold copied the current version alone, dropped the rest without a word and left
the old name in the atlases, so a sheet of the set could lose its animations at its next save.)

Why: a set's takes grew into a family of sets (`Fox`, `Fox-nobg`, `Fox-nobg-32`, `Fox-nobg-32-h64`)
that the set bar listed side by side, each with its own links and sheets, while versions already
held a set's history with a way back (canvas 2026-11-22, A1). One set with its takes as versions is
what a person means by "the fox".

## Amendment (2026-11-23 c): versions can be removed, and what holds one stays

Every version is a full copy of its frames, so a set worked on for a while takes room. A version
can now be removed where it is chosen and for the whole game (sets and characters canvas
2026-11-23, D1 and D2, https://claude.ai/artifact/DzsSbTgnRG5vT1o92MpQuU):

- **What stays.** The set keeps its first version (its own frames), the current, the one edit
  works on and the one the current pick was made from (`versions.kept_why`, each with why). The
  app adds what else names a version (`services/version_holds.py`): a sheet packed from it (its
  atlas's `source.dir`), a catalog link naming the set at that version (`<prefix>_version`, a
  gallery picture's `version`) and a sheet or animation kept in the library whose provenance says
  it was made from it. sprite-workbench takes these as `holds` (the workbench's `version_holds`,
  set by the studio) and refuses forgetting one (`versions.in_use`, a conflict), as it refuses its
  own (`versions.keep_this_one`).
- **Removing** is all or none (`Versions.forget_all`): `POST /build/versions/forget` for the open
  set, `POST /framesets/versions/forget` for a set of any project; `DELETE /build/versions/{n}`
  goes the same way. A number is never made again (`last`).
- **Sizes.** `GET /build/versions/space.json` and `GET /framesets/versions/space` answer each
  version's bytes and why it stays (`versions.space`); v1 counts 0 there, its frames being the
  set's own.
- **The set bar** shows each version's size in its select and an × on the ones that can go, and
  *this set › remove older versions…* asks with the shared `RemoveDialog`: a tick per version, the
  ones that stay locked with why. The disk place's set row asks the same.
- **The disk place's prune** clears the older versions of every set, not only of sets built into
  a sheet, keeping each set's newest few besides the ones in use (a knob, 2 by default). Its rule
  keeps the id `built-versions`. Nothing is removed on its own: only when the person prunes.

Why: "we should also have option to prune versions, as it may take quite a lot of space"
(2026-11-23). The server could forget a version, but the page offered it nowhere, and the prune
cleared versions only of sets that had a sheet. A version a sheet or a link names was not
protected, so a prune could leave a sheet whose frames were gone or a link pointing at nothing.

## Amendment (2026-11-24): replacing the current is a save, then a forget

A save of the set (edit's save, and a take: remove background, resize, normalise, `into: version`)
can be asked to **replace** the current version (`replace: true` on `POST /build/edit/save` and
`POST /build/frames/derive`; TODO canvas 2026-11-24, 3A,
https://claude.ai/artifact/FnC4qLxPQhir4APUMTxx7M). It still makes the next version exactly as
before, then, in the same request, forgets the version that was current before it
(`Versions.replace`), unless something keeps it: the set's first version, edit's base, the current
pick's base, or what the host says holds it (a sheet, a catalog link, the library;
`versions.every_kept`). The answer's `replaced` says which way it went (`{n, kept}`, `kept` null
when it went), and the new row records `replaced: <n>`.

So nothing is written over and point 1 holds: a version is never written again. The number of the
one forgotten is never made again (`last`, as for any removed version). A replace that something
holds is no refusal: the save stands, and the page says why the old version stayed.

Edit's page also offers *after each save keep the newest N* (a page pref, off by default): after a
save it removes, through the same all-or-none forget, the versions past the newest N that nothing
holds. The server does nothing of it on its own.

Why: a person cleaning a set saves many times, and every save left a version behind. Writing the
current over in place would break the promise that a version a sheet or a link names never
changes; saving and then forgetting keeps that promise and keeps the list short.

## Amendment (2026-11-30): frames taken out are a version too

Edit removes frames from a set (F1, `POST /build/edit/remove`, `remove.remove_frames`): the frames
edit works on but those are copied as they are into the next version, `by: remove` (mark
`remove`), made on edit's base, and edit then works on it. Nothing is re-keyed by position: edit's
hand work and the anchors are kept by the frames' names, so they carry over and the frames after
a removed one keep theirs; the removed frames' go. When the current is an edit save on edit's base
(its frames are the hand work baked in, what pack reads), the frames kept are cut out again at once
as a second version, an edit save on the first, so the current never loses the hand work to a
removal. `replace` works as a save's does. A set keeps at least one frame.

Nothing that counts the set's frames by position shifts by one. Compose's layers made of the set's
frames follow them in the same request (window, start, pin; a pin on a frame gone hides the layer
there, a window with none left hides the layer). The saved sheet is a version's frames as packed
and is not written: its animations still play them. Packed again, a sheet carries each
animation's frames by file name when the set's files are all among the sheet's, so a removed
frame drops out and the rest keep theirs, the knobs' positions following; an animation left with
no frame goes, said in `animations_changed`, never kept empty.

Why: "pick again…" was the only way to drop a frame, and it starts from the frames picked from, so
a set that was edited lost its place. A removal is a version like any save, so it is undone by
going back.
