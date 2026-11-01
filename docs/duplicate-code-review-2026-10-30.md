# Duplicate code in the repo: verified findings and proposed solutions

Date: 2026-10-30. Read-only scan of `tools/`, `libs/`, `apps/asset-workbench`, `schemas/`, `scripts/`, `site/`.
Three automated passes, then every finding below that proposes a change was re-read by hand
(file opened, copies diffed). Verdicts: **confirmed** (read both copies), **confirmed with
correction** (real, but the first report overstated it), **dropped** (not a duplicate, or the
rules forbid the fix).

## 0. Summary

| Group                                   | Findings | Action                                    | Lines saved (approx.) |
|-----------------------------------------|----------|-------------------------------------------|-----------------------|
| A. Documented copies                    | 6        | keep; one guard check                     | 0                     |
| B. `libs/sprite-workbench`              | 5        | one `frames.py` helper module             | 90                    |
| C. asset-workbench Python               | 9        | small helpers in base/web/services        | 150                   |
| D. asset-workbench JS                   | 8        | hooks in `lib/`, one shared component     | 120                   |
| E. CSS                                  | 4        | merge selectors; one checker token        | 40                    |
| F. asset-workbench tests                | 8        | helpers in `tests/conftest.py`            | 200                   |
| G. OpenAPI schema                       | 2        | shared fragments where shapes are equal   | 60                    |
| H. Tool-local                           | 3        | local helper, one comment                 | 25                    |

Recommended order: B, C, F (biggest, safest) → D, E → G, H. Each group is one branch; `main`
fast-forwarded after each (the user tests on main).

---

## A. Duplicates that stay

| # | What                                                                                     | Why it stays                                                                                              | Verdict   |
|---|------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------|-----------|
| A1 | `images.py` in animation-builder, contact-sheet, frame-picker, sprite-packer            | CLAUDE.md: copied on purpose, never factored out                                                          | confirmed |
| A2 | ~3,200 lines, 17 `.js` pairs between `libs/sprite-workbench/.../ui/static` and `apps/asset-workbench/.../ui/static`, plus `vendor/` | **Done, see I**: the lib's `ui/` moved into the app; the copies and their guard are gone. | superseded |
| A3 | Tool-to-tool: `parse_color` (22 lines), `parse_size`, `_make_progress`, `UsageError`, `_refuse_existing`, `_require_directory`, `_add_shared_flags`, `main()` skeleton, `test_style.py`, `run_cli` | tools stand alone                                                                                        | confirmed |
| A4 | Grid detection `background-remover/grid.py:47-75` ↔ `sprite-packer/pixelsnap.py:35-63` | diffed: only `_edge_profiles`' input type differs. Tools stand alone. → H3 adds a cross-reference comment | confirmed |
| A5 | Dark token block + toast CSS in both `style.css`                                         | `scripts/design-tokens.py` already checks the tokens                                                      | confirmed |
| A6 | audit vs catalog alembic `upgrade()` and `env.py` (~85 % alike)                          | the trail is kept apart from the catalog by design                                                        | confirmed |

---

## B. `libs/sprite-workbench` (one project, no rule crossed)

**Solution: a new module `src/sprite_workbench/frames.py`** holding what a stage that serves a
folder of frames needs. `PickStage`, `AnimateStage`, `SheetStage` and `PackStage` use it.

```python
# frames.py
BROWSER_TYPES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"})


def browser_bytes(path: Path) -> tuple[bytes, str]:
    """The file as a browser can show it: its own bytes, or PNG when it cannot decode the type."""


class ThumbCache:
    """JPEG thumbnails by (index, width), LRU of THUMB_CACHE, thread-safe."""

    def get(self, key, make: Callable[[], bytes]) -> bytes: ...


def refuse_existing(output: Path, force: bool) -> None:
    """Exists("save.exists", ...) unless force."""
```

| # | Finding                                                                                                                | Evidence                                                                                 | Solution                                                                                                      | Verdict |
|---|------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------|---------|
| B1 | `BROWSER_TYPES` defined twice                                                                                          | `pick.py:55`, `animate.py:62`; `web/routes/compose.py:19` imports it from `animate`      | one definition in `frames.py`; `animate` re-exports it so the route import keeps working                      | confirmed |
| B2 | `frame_bytes` body identical (8 lines)                                                                                 | `pick.py:275-283`, `animate.py:240-248`                                                  | both call `browser_bytes(path)`                                                                               | confirmed |
| B3 | `thumbnail()` LRU identical (18 lines), `_thumbs`/`_lock` set up in 3 constructors                                     | `pick.py:248-266`, `animate.py:250-268`, `animate.py:419` (SheetStage)                   | `self._thumbs = ThumbCache()`; `thumbnail()` becomes `return self._thumbs.get((index, width), lambda: ...)`. Note `pick` uses `RLock` for its other state; `ThumbCache` carries its own lock, so `pick` keeps its `RLock` for `_sizes`. | confirmed |
| B4 | `save.exists` guard, 6 lines                                                                                           | `animate.py:383-388`, `animate.py:485-490`, `pack.py:367`, `compose.py:1142`             | `refuse_existing(output, force)`. **Correction:** 4 copies, not 2.                                            | confirmed with correction |
| B5 | `PackStage.__init__` and `AnimateStage.__init__` share 5 assignments + `find_images`                                   | `pack.py:207-219`, `animate.py:199-211`                                                  | **leave**: 5 plain assignments; a mixin would hide more than it saves                                        | dropped |
| B6 | `uniqueness_from_flags(given=None, unique=…, threshold=…, compare=…, scenes=…, scene_threshold=…)` twice               | `pick.py:100-107`, `pick.py:188-195` (and `tools/frame-picker/.../pick.py:192, 277`)     | a `_test_for(**knobs)` staticmethod in `PickStage`; same local fix in frame-picker's `pick.py`                | confirmed |

Docs: none of this changes behaviour; no section spec changes. `libs/sprite-workbench/README`
gets one line naming `frames.py` in its module map if it has one.

---

## C. asset-workbench Python

Boundary rules (`tests/core/test_boundaries.py`): new helpers go in base (`web/`, `services/`,
`catalog/`), never in a route; a route never imports a route.

| # | Finding                                                                                                                  | Evidence                                                                                                                                | Solution                                                                                                                                                                                      | Verdict |
|---|--------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------|
| C1 | `render_jobs.py`: seed-limit check + `base` seed + `items` skeleton repeated                                            | `_prepare_frames` 630-662 vs `_prepare_pictures` 689-717: identical except the `hold` label/edit keys                                   | `_seed_base(body, dry) -> int \| None` (raises `render.seed_too_high`, returns `None` when dry) and `_edit_items(body, base, holds: list[dict])` where each caller passes its `hold` dicts     | confirmed |
| C2 | `render_jobs.py`: queued-row dict repeated                                                                               | `_run_edit` 761-778 vs `_run_items` 861-875: 9 identical keys, different tail                                                           | `_queued_row(at, item, **extra) -> dict` with the 9 common keys; callers add `frame` / `lyrics`,`from_id`                                                                                     | confirmed |
| C3 | `resolve_reference` → `KeyError` → coded refusal, 4 copies                                                               | `routes/describe.py:117-122, 232-237` (`Missing`, `source.not_stored`); `routes/generate.py:296-299` (`Gone`, same code); `routes/prompts.py:351-357` (`Gone`, `clip.picture_not_stored`) | `services/references.py`: `stored_reference(folder, ref, *, refuse=Missing, code="source.not_stored", message=...) -> Path`. Keeps each route's own class and code; no error-code change, no schema change | confirmed |
| C4 | `AddBody` and `SourceBody` identical (11 lines)                                                                          | `routes/projects.py:22-33`, `routes/sources.py:18-29`                                                                                   | one `FolderBody` in `web/wire.py` (beside `IdBody`); both routes import it. Field names unchanged → schema unchanged                                                                         | confirmed |
| C5 | `LibraryQuery` and `Query` share 6 fields, `is_empty`, the parse loop; repositories repeat the SQL condition builder    | `catalog/library_query.py:21-47`, `catalog/prompt_query.py:25-47`; `repository/library.py:107-116` ↔ `repository/prompts.py:158-167`     | `prompt_query.py`: `@dataclass class SearchQuery` with the 6 fields + `is_empty()` built on `dataclasses.fields` (so subclasses' extras count); `Query(SearchQuery)` adds `flags`, `LibraryQuery(SearchQuery)` adds `kinds, starred, missing`. Shared `common_conditions(q, *, project_col, label_col, has_tag)` in `catalog/repository/_shared.py`? **No** — `_name` modules are forbidden; call it `catalog/repository/search.py`. The two parse loops stay (they differ in shape) | confirmed |
| C6 | `board._rows` ↔ `tabs._clean.rows`: same dedupe-by-digit-id loop, different kept keys                                   | `board.py:305-321`, `tabs.py:84-98`                                                                                                     | `tabs.py` is base; move `_rows(value, *keys, cap)` there as `clean_rows` and let `board.py` call it, passing a key→max-length map. `tabs` keeps its `name.strip()` special case as a post-step | confirmed |
| C7 | SQLModel columns repeated: `source_kind/source_ref/source_project` ×4, `artist/license/notes` ×2, `created/updated` everywhere | `catalog/db/asset.py:46-54`, `place.py:70-78`, `character.py:159-162`, `scene.py:42-47`                                              | **Risk:** a `Field(sa_column=Column(...))` in a mixin binds one `Column` to the first table and fails on the second. Mixins must use `Field(sa_type=VARCHAR(16), nullable=True)` style instead. Columns stay the same, so no alembic revision; `tests` that diff models vs migrations must still pass. Do this only if the `sa_type` form round-trips identically; otherwise **leave** | confirmed, conditional |
| C8 | `generate_stage.py`: `_queue` and `_retry` share the 7-line prologue (`load_workflow`, `_batch_params`, `sweep`, `_source_roles`) | 386-396 vs 549-556                                                                                                                 | `_prepared(workflow_path, node_map_overrides, overrides, size, sweep) -> tuple[graph, batch_params, roles]`. The long kwargs signatures stay: they are the public API                          | confirmed |
| C9 | 8-dependency `Depends` list ×3 (`looks.py` ×2, `build.py`)                                                               | reported by the scan; not re-read (grep output too large)                                                                               | **leave** unless touched for another reason; FastAPI `Annotated` aliases in `web/deps.py` would do it                                                                                       | plausible, low value |
| C10 | `service.snapshot(link_check(registry, gallery))` ×4; `lineage.py` repeats `imaging.py`'s `FileResponse` pair; `ComfyService`/`LlmService` `__init__` shape; `render_queue`/`refine_runner` `_find` | from the scan                                                                                                        | **leave**: 2-4 lines each                                                                                                                                                                     | not re-read |

---

## D. asset-workbench JS

| # | Finding                                                                                                   | Evidence                                                                                                                                     | Solution                                                                                                                                               | Verdict |
|---|-----------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------|---------|
| D1 | `useDrag(onDrop)` identical (10 lines)                                                                    | `panels/level_list.js:61-70`, `panels/story_outline.js:22-31`                                                                                | `lib/hooks.js`: `export function useReorderDrag(onDrop)`; both import it. `lib/hooks.js` is **not** a guarded copy, so adding to it is safe           | done 2026-11-01 |
| D2 | `moved(list, from, to)` ×2 (+ inlined in `board/swatch.js`)                                               | `panels/level_editor.js:93-98`, `panels/story_outline.js:33`                                                                                 | `lib/format.js` (or beside D1): `export function moved(list, from, to)`                                                                                | done 2026-11-01 |
| D3 | Visibility-recheck effect identical (5 lines); health timers 70 % alike                                   | `state/comfy.js:49-54`, `state/server.js:68-73`                                                                                              | `lib/hooks.js`: `useRecheckOnVisible(check)`. Timers stay (different delays)                                                                           | done 2026-11-01 |
| D4 | `item_drawer.js`: `PriorityField`, `LinkField`, artist/license `TextField`, `TagsField`, `NotesField` ×2  | lines 57-65 and 95-103 (7 identical lines each)                                                                                              | local `ProvenanceFields({ d, set })` in the same file; it is a form fragment, not a design-system part                                                 | done 2026-11-01 |
| D5 | Immutable toggle-in-Set idiom, ~13 inline copies                                                          | e.g. `story_outline.js:39`; list in scan                                                                                                     | `lib/format.js`: `toggled(set, key)`; replace the copies; add a pattern to `tests/ui/test_no_hand_rolled.py` only if it can be matched without false positives | done 2026-11-01 |
| D6 | `ViewPick` ↔ `ClipLanding` 70 % alike (~25 lines)                                                         | `shared/rotate_dialog.js:316-343`, `stages/catalog/directions.js:254-278`                                                                    | a shared column component under `shared/` with a header slot. **Do last and eyeball:** these are user-facing panels; `docs/spec/sections/catalog.md` may name them | plausible, not re-read |
| D7 | `clamp` and `hex2` duplicated in `ui/color_box.js`                                                        | `color_box.js` was in `COPIES`; after I it is an ordinary module                                                                             | reopened: `color_box.js` may import `clamp` from `lib/format.js` (`test_no_hand_rolled.py` lists it under the clamp pattern; drop it there) | done 2026-11-01 |
| D8 | `canEdit`/`pipelineLabel`, `useWorkflows`, `num`, `tagsOf`, KeepButton                                    | from the scan, 2-5 lines each                                                                                                                | `canEdit`/`pipelineLabel` → `shared/pipeline_kind.js` (already holds `kindOf`); `useWorkflows()` → `state/`; the rest **leave**                       | plausible |

i18n: no new sentences. Design system: no new parts (D4 is a fragment, D6 reuses existing ones).

---

## E. CSS (`apps/.../ui/static/style.css` unless noted)

| # | Finding                                                                                              | Evidence                                                                          | Solution                                                                                                                            | Verdict |
|---|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|---------|
| E1 | `.pdiff ins/del` ≡ `.plib-diff ins/del`                                                              | 2442-2443 and 2476-2477, identical                                                | both render `PromptDiff`: give the component one class (`.pdiff`) and let the library panel add `.plib-diff` only for its layout rules | confirmed |
| E2 | Checker-board backgrounds: `repeating-conic-gradient(var(--bg-panel-raised) 0% 25%, var(--bg-app) 0% 50%)` ×6 at sizes 10/12/16 px, plus a different `linear-gradient` `.checker` at 3422 | 831, 2275, 2347, 2459, 3274, 3738, 3422; library `style.css` 605-607 and 801-803 | one `--checker` custom property per theme (the gradient) and a `--checker-size`; `.checker` and the six rules use it. This **is a design-system token**: add to every theme, rerun `python scripts/design-tokens.py`, row in `docs/design/foundations/colour.md` | confirmed |
| E3 | `.story-card .chip.*` re-declares `.fchip` tones                                                      | 4065, 4084-4086                                                                   | use `Chip` from `ui/chip.js` with its tone prop in the story card; delete the rules                                                | plausible |
| E4 | Identical rule-body pairs (`.tab .close`/`.run-tab .close`, `.sides-sprite`/`.anim-actor`, focus ring ×4, …) | from the scan                                                                 | group selectors where the two are the same thing; otherwise **leave** (rules sit beside their component on purpose)                 | plausible |

---

## F. asset-workbench tests

All into `tests/conftest.py` (non-e2e) or `tests/e2e/conftest.py`. No private cross-module
imports afterwards.

| # | Finding                                                                                           | Evidence                                                                                                                                                       | Solution                                                                                                     | Verdict |
|---|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|---------|
| F1 | `_h3(workbench, tmp_path)` / `_music(...)`: copy a sample workflow, import it, set it as pipeline | `make/test_h3_pipeline.py:14`, `make/test_music_pipeline.py:26`, `e2e/make/test_song_prompts.py:20`, `e2e/make/test_track_card.py:18`, `e2e/make/test_video_knobs.py:17` (two also seed prompts first) | `import_pipeline(workbench, tmp_path, source: Path, name: str) -> None`; the two e2e ones call `seed_prompts` first themselves | confirmed |
| F2 | Video graph fixture: `json.loads(json.dumps(WORKFLOW))`, `del graph["9"]`, add `VHS_VideoCombine`  | `e2e/gallery/test_history.py:24`, `gallery/test_lineage_routes.py:14`, `e2e/make/test_pipeline_kind.py:18`, `make/test_media_knobs.py:21`                     | `video_graph(*, start_frame=False) -> dict` in `tests/conftest.py`                                           | confirmed |
| F3 | Wait helpers ×6                                                                                   | `core/test_audit.py:27 until`, `e2e/conftest.py:22 eventually`, `make/test_render_queue.py:29 _until`, `refine/test_refine_runner.py:91 _until`, `e2e/core/test_board_place.py:36 _saved`, `test_board_drawing.py:22 _saved` | `wait_until(check, seconds=5.0, every=0.05)` returning the truthy value in `tests/conftest.py`; `eventually` becomes an alias; `_saved` ×2 → `saved_board(base, check)` in `e2e/conftest.py` | confirmed |
| F4 | PNG factories ×4 + `_picture` ×3                                                                  | `core/test_board.py:32`, `export/test_board_export.py:35`, `catalog/test_level_layers.py:20`, `e2e/make/test_source_well.py:18`; `gallery/test_lineage.py:12`, `export/test_bundle.py:66`, `e2e/core/test_board_place.py:25` | `png_bytes(w=12, h=8, colour=(200,80,40), mode="RGB")`; `test_level_layers`' half-alpha one stays local (different picture) | confirmed |
| F5 | `_kept_picture` ≡ `_picture` (render, keep, save, find in library)                                 | `catalog/test_level_layers.py:50`, `catalog/test_levels.py:159`                                                                                                 | `kept_entry(workbench)` in `tests/conftest.py`                                                               | confirmed |
| F6 | `_gallery(workbench, page)` ×3                                                                    | `e2e/gallery/test_add_to_catalog.py:15`, `test_open_in_editor.py:15`, `test_delete.py:18` (one adds a click)                                                    | `open_gallery(workbench, page)` in `e2e/conftest.py`                                                         | confirmed |
| F7 | `two_sets`, `frames`, `rows`, `_prompts`, `_renders` seeding helpers                               | from the scan                                                                                                                                                  | promote `seed_prompts`/`rendered` from `e2e/conftest.py` to `tests/conftest.py` (e2e re-exports); `two_sets` → `e2e/conftest.py` | plausible |
| F8 | 21 one-line `FakeCompleter.complete` overrides; 6 `await_prompt` stubs in comfy-batch tests        | from the scan                                                                                                                                                  | `ReplyWith(text)` completer in `tests/conftest.py`; one `await_prompt` fake in `tools/comfy-batch/tests/conftest.py` | plausible |

---

## G. OpenAPI schema (`schemas/workbench-api/schema/`)

| # | Finding                                                                                      | Evidence                                                                                                              | Solution                                                                                                                                                         | Verdict |
|---|----------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------|
| G1 | `generate@export-folder.yaml` ≡ `library@export-folder.yaml`                                 | diffed: tags, summary, `operationId` and one `409` differ                                                             | **Correction:** not an exact duplicate; the operation must stay per path (its id names the client method). Share only the `requestBody` schema and the `200` response as `components/` fragments if they are not already `$ref`s | confirmed with correction |
| G2 | `components/schemas/catalog.yaml`: 13 fragments of 8-28 lines repeated                       | line list in the scan; not re-read                                                                                    | read them; where a fragment is the same object (provenance fields: `source`, `artist`, `license`, `notes`) make one named schema and `$ref` it. Mirrors C7. Regenerate `openapi.yaml`, `api.html`, `types/api.d.ts` (`bundle-schema.sh`, `generate-docs.sh`, `generate-types.sh`) | plausible |

Only `$ref` changes: the wire shape does not change, so no API version bump.

---

## H. Tool-local

| # | Finding                                                                 | Evidence                                                                      | Solution                                                                                   | Verdict |
|---|-------------------------------------------------------------------------|-------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------|---------|
| H1 | `prompt-forge/parse.py`: string-aware brace scanner ×2                  | `_object_end` 94-106 and `_first_json_value` 188-200, same loop               | `_scan_balanced(text, start, opener, closer) -> int \| None`; both call it                  | confirmed |
| H2 | `frame-extractor/cli.py:70-85` checks inline with `print`/`return 2`    | from the scan                                                                 | use the same `UsageError` pattern as the other seven tools (tool-local, no sharing)        | plausible |
| H3 | Grid detection kept in step by hand                                     | A4                                                                            | one comment at the top of each: "kept in step with sprite-packer/pixelsnap.py (and vice versa)" | confirmed |

---

## Rules touched

- Worktree + branch per group; fast-forward `main` after each.
- `python scripts/affected-tests.py --run` per group; `--all` once before the last fast-forward.
- `uvx ruff@0.17.3 format` and `check` before each commit.
- E2 changes a token: every theme + `tokens.json` regenerated + `docs/design/foundations/colour.md`.
- G: regenerated schema outputs are untracked; commit only `schema/`.
- No new `_name` modules (`test_boundaries.py`); C5's shared builder is `catalog/repository/search.py`.
- D7 and A2: never edit a guarded copy on one side only.

## Verification

1. Per group: `affected-tests.py --run`; for D/E also the e2e area (`-m "not e2e"` is not enough since D1/D3/D4 are rendered).
2. `tests/ui/test_copies.py`, `tests/core/test_boundaries.py`, every tool's `test_style.py`.
3. C7 only: the model-vs-migration test must pass with no new revision.
4. G: `bundle-schema.sh` then the schema test that checks routes against the schema.
5. Eyeball D4 and D6 in the running app (`/run`): the catalog drawer and the rotate dialog's pick column.
