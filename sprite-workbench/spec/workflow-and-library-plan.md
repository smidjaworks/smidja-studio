# Workflow &amp; Library redesign — implementation plan

Companion to `workflow-and-library.html` (the approved visual mockup) and
`spec.md` (the living contract, updated last — Stage 11 below). This
file is the staged rollout checklist; check items off as they land.
Naming and structural decisions below were made during planning and are
not open for re-litigation mid-implementation — flag here if one turns
out to be wrong in practice, don't silently diverge from it.

## What's changing

Two destinations replace today's single sidebar: **Workflow** (Projects
switcher above four ordered stage tabs — Extract, Pick, Pack, Animate)
and **Library** (a sortable gallery of produced sprite sheets and
animations, populated only from saved outputs, with a preview panel and
an explicit "open project" action back into Workflow).

## Naming decisions taken

- `library.py` → `projects.py` (`projects.json`); new `gallery.py`
  (`gallery.json`) for produced outputs. Keeps "library" attached only
  to the new gallery concept, distinct filename avoids misreading an
  existing `library.json` as gallery data. One-time migration renames a
  legacy `library.json` to `projects.json` on first load if found.
- Section label "Workflow" (vs "Pipeline"/"Processing") — pairs
  naturally with "Library"; trivial to relabel later if needed.
- Projects listed above the stage tabs, not beside them.
- Extract renders as an in-page stage panel, not a modal.
- `POST /gallery/scan` backfill deferred to Stage 13, explicitly later.

## Stages

- [ ] **Stage 1 — `projects.py`.** Rename `src/sprite_workbench/library.py`
      → `projects.py` (`load`/`save`/`make_entry` unchanged,
      `default_path()` → `.../projects.json`); migrate a legacy
      `library.json` into place on first load if `projects.json` doesn't
      exist yet. Rename `tests/test_library.py` → `tests/test_projects.py`,
      add a migration test.

- [ ] **Stage 2 — route rename.** In `server.py`: `Registry`'s
      `library_path`/`projects.load`/`projects.save` calls renamed;
      `GET /library.json`→`/projects.json`,
      `POST /library/add|open|remove`→`/projects/add|open|remove`;
      `workbench_server`/`serve_workbench`'s `library_path` param →
      `projects_path`. Update route strings in `test_server.py`/`test_cli.py`.

- [ ] **Stage 3 — `gallery.py`.** New module mirroring `projects.py`'s
      shape: `default_path()` (`.../gallery.json`), `load`/`save` (same
      corrupt-is-empty, atomic-write contract),
      `make_entry(stage, manifest, output, *, project_path,
      project_output_root, project_label, project_id)` building a
      `GallerySave` dict: `id`, `kind` (`sheet`/`gif`/`apng`/`webp`),
      `file`, `manifest_file`, `width`, `height`, `count`, `file_size`,
      `created`, `project_path`, `project_output_root`, `project_label`,
      `project_id` (nullable). New `tests/test_gallery.py`.

- [ ] **Stage 4 — wire saves into the gallery.** In `server.py`, only the
      `/pack/save` and `/animate/save` handlers call a new
      `_record_save(stage, manifest, output)` that resolves the active
      project's id/label from `projects.json` (falling back to the
      folder name, `project_id: null`, for a CLI-bootstrapped workbench —
      never fabricated), appends via `gallery.make_entry`, then still
      invokes the existing `on_save` callback unchanged.

- [ ] **Stage 5 — gallery routes.** `GET /gallery.json` (entries
      annotated with a live `exists` stat per request, never persisted);
      `POST /gallery/remove` (`{"id"}`, index-only, silent no-op on an
      unknown id); `GET /gallery/thumb/<id>?w=N` (new
      `thumbs.thumbnail_of_file(path, width)`, LRU-cached keyed by
      `(id, mtime_ns, width)`); `GET /gallery/frame/<id>` (raw bytes,
      existing content-type map, `Cache-Control: max-age=3600`). Extend
      `test_server.py` for save→gallery round trips, thumb/frame content
      types and 404s, remove leaving the file on disk, a missing file
      flipping `exists` to false without erroring.

- [ ] **Stage 6 — frontend nav restructure.** `app.js`: `view` state
      (`?view=workflow|library`, default `workflow`); `PAGES` gains
      `extract`; restructure `main` so Extract renders regardless of
      `hasFolder` while pick/pack/animate stay gated; rename
      `refreshLibrary`→`refreshProjects`, fetch targets to `/projects/*`;
      drop `browsing` state and the `BrowseDialog` render; add
      `openProjectFromGallery(entry)`. `sidebar.js`: top view-switch;
      rename library section to "projects" (`/projects/*`), positioned
      above stage tabs; stage tabs gain `extract` first, always rendered
      (pick/pack/animate disabled, not hidden, until a folder is open);
      remove `BrowseDialog` — "add a project" navigates to
      `?view=workflow&stage=extract`.

- [ ] **Stage 7 — Extract stage.** New `ui/static/stages/extract.js`,
      `ExtractStage({ onExtracted })`: browse `GET /browse`, video
      selection reveals the trim form and swaps the primary action to
      "extract & open" (`POST /extract` → `POST /projects/add` →
      `POST /projects/open`), a plain folder's action is "open"
      (`POST /projects/add` → `POST /projects/open`). `onExtracted(state)`
      lands the user on Pick.

- [ ] **Stage 8 — Library page.** New `ui/static/library.js`,
      `LibraryPage({ onOpenProject })`: fetches `/gallery.json`;
      client-side sort (date saved default, name/label, dimensions/frame
      count, format/file size) and filter (kind, free-text on
      label/file); `GalleryTile` grid (thumbnail, kind badge, label,
      `WxH`, count, size, date; muted + "missing" badge when
      `exists:false`); `GalleryPreview` overlay using a native
      `<img src="/gallery/frame/<id>">`, metadata table, "remove"
      (`POST /gallery/remove`), explicit "open project" calling
      `onOpenProject(entry)`.

- [ ] **Stage 9 — icons and CSS.** `icons.js`: Library/gallery icon,
      Workflow icon for the view switch (reuse `IconFilm` for Extract), a
      sort-direction icon, an "open externally" icon. `style.css`:
      `.view-switch`; rename `.lib-list`/`.lib-item` →
      `.project-list`/`.project-item`; `.gallery-grid`/`.gallery-tile`;
      `.gallery-preview` (reuse `.dialog`'s shape). Fold the still-needed
      declarations from the dead `.btn.tab`/`.btn.tab.on` rule into
      `.sidebar .btn.tab` before deleting the orphaned bare rule — verify
      the sidebar visually before/after.

- [ ] **Stage 10 — CLI touch-ups.** `cli.py` needs no functional change
      beyond the `serve_workbench(..., projects_path=...)` rename
      threading through from Stage 2.

- [ ] **Stage 11 — `spec.md` updates.** File-tree comment (`projects.py`,
      `gallery.py`, `library.js`, `stages/extract.js`); "The HTTP
      interface" route tables; "The page" section rewritten for the
      two-view model; an Invariants bullet on the gallery index being
      metadata-only; a note in "Extracting frames from a video" on the
      new first-class Extract page.

- [ ] **Stage 12 — spec doc reconciliation.** `spec/workbench-layout.html`:
      replace only the "Page Composition"/"Region Dimensions" sections
      with a pointer to `workflow-and-library.html`, keep the rest.
      `spec/navbar-and-library.html`: short redirect notes atop its
      Sidebar and Extraction sections. Flip `workflow-and-library.html`'s
      `status later` badges to `status now` once each piece ships.

- [ ] **Stage 13 (optional, later) — `POST /gallery/scan`.** Opt-in
      backfill walking each known project's `output_root/sheets/` and
      `output_root/anims/` for unindexed files, reading metadata from
      each file's manifest sidecar (or image header via Pillow if none),
      gated behind an explicit UI action.

Backend stages (1–5) land with their own tests before frontend stages
(6–9) begin. Stages 11–12 (spec docs) are done last, once routes/
components are final.

## Verification

- `uv run pytest` after each backend stage and again at the end.
- Manual walk: open on Extract with nothing open → browse to a test
  video → extract & open → lands on Pick → pick frames → Pack → Save a
  sheet → Animate → Save an animation → switch to Library → confirm both
  entries appear with correct metadata → open the animation's preview,
  confirm it plays natively → "open project" → confirm it lands back on
  the Animate stage with the same project active.
- Sidebar collapse/expand still persists; theme toggle still works;
  removing a Project or Library entry never touches disk; deleting an
  output file out-of-band flips its Library tile to "missing" without
  erroring; a legacy `library.json` migrates to `projects.json` on first
  run.
