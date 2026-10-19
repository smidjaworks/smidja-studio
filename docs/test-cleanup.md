# Test cleanup: audit results and what is left

Audit of every test in the repo (2026-10-19). There are no JS component tests (no node, no
build step): the frontend is checked by `apps/asset-workbench/tests/ui` and `tests/e2e`
(pytest-playwright). Paths are relative to `apps/asset-workbench/tests/` unless they start
with `tools/` or `libs/`. Line numbers were taken before the first commits and may have moved.

Branch `test-cleanup` (worktree `../scripts-test-cleanup`), fast-forwarded into `main`.

## Done (Phase 1, partial)

- `ui/test_ui_layers.py`: `layer()` returns None for an unknown folder, so the "known layer" test can fail.
- Removed redundant `assert page.problems == []` (the `page` fixture checks it) in `e2e/make/test_star_on_generate.py`.
- Removed screenshot scaffolding in `e2e/gallery/test_history.py`.
- Removed no-op lines: `make/test_prompt_library.py` (stray `library.remove`), `make/test_render_queue.py` (trivially true assert), `make/test_motion_service.py` (implied half of an assert), mtime `>=` asserts in `libs/sprite-workbench/tests/test_edit.py`.
- Deleted duplicate `tools/comfy-batch/tests/test_batch.py` "client without callbacks" test.
- `tools/comfy-batch/tests/test_describe.py`: removed the silent skip, renamed the stale test.
- Renamed `tools/animation-builder/tests/test_timing.py` "three base settings" test.
- Removed unused imports (comfy-batch `test_client.py`, frame-picker `test_pick.py`, `test_unique.py`).
- Added `tests/frames/__init__.py` and `tests/e2e/frames/__init__.py` (need `git add -f`: `frames/` is gitignored).

Checked and left alone: `e2e/core/test_shell.py:110` `assert meadow` (`meadow` is used right after);
`libs/sprite-workbench/tests/test_saves.py:76` (not confirmed to be a duplicate).

## Left to do

### Phase 1 remainder: weak assertions and names
- `make/test_h3_pipeline.py:52` name says "ComfyUI was not asked" but only checks `"live" in knobs`.
- `frames/test_build.py:93` "404 not a server error" asserts `in (400, 404)`: pin one.
- Loose `status >= 400`: `make/test_source_images.py:77`, `make/test_progress.py:195,307`, `refine/test_describe_routes.py:167`.
- `make/test_generate_stage.py:232` `pytest.raises(Exception)`.
- `core/test_concurrency.py:49` asserts one field of the "keeps every field" claim.
- `core/test_editors_routes.py:51` name says "needs no project", proves only a 404.
- `make/test_media_renders.py:68` name says project scoping, tests media type.
- `catalog/test_catalog.py:77` pins `version_num == "0001"`.
- `ui/test_importmap.py:39,71` misnamed test and a brittle `len(urls) == 4`.
- Hand-rolled `try/except/else: raise AssertionError` instead of `pytest.raises`: `catalog/test_catalog_routes.py:265,316,325,340` (also needs `import urllib.error`), `llm/test_providers_and_keys.py:306`.
- ~15 bare `pytest.raises` without `match=`: animation-builder `test_timing.py:151,189`; background-remover `test_color.py:21,41,107`, `test_cutout.py:135,313,324`, `test_grid.py:89`, `test_mask.py:119,222`; workbench-core `test_jsonstore.py:43`.
- Weak error assertions (only `"error"` in stderr): animation-builder `test_animate.py:377`, comfy-batch `test_cli.py:102`, contact-sheet `test_sheet.py:109`, sprite-packer `test_sheet.py:312`, prompt-forge `test_cli.py:95,109`.
- Weak/pinning tests: `prompt-forge/tests/test_cli.py:44` (rules never checked), `comfy-batch/tests/test_seeds.py:36`, `test_workflow.py:105`, `prompt-forge/tests/test_client.py:17,24` (private SDK attributes), `libs/sprite-workbench/tests/test_routes.py:150` (80-line mega-test).
- `comfy-batch/tests/test_describe.py` and `asset-workbench-api/tests/test_schema.py:28`: the schema test skips silently without `uv`; consider failing under `CI`.

### Phase 2: redundant tests
- Unit: `core/test_server.py:83` vs `core/test_studio.py:4`; Host check `core/test_editors_routes.py:171` vs `core/test_local_only.py:6`; tag-length refusal re-proved in four places (keep `gallery/test_marks.py:10` plus one route 400); prompt-library, settings/provider, describe-validation and picture-field route tests repeat unit tests (shrink to one route case each); `make/test_render_queue.py:61`; `make/test_review_stage.py:4/28` merge; `catalog/test_catalog_routes.py:311/324` parametrize; `:163` vs `catalog/test_catalog.py:370`; `frames/test_frameset.py:224/310` dup; waiting.json assertions in `core/test_projectdir.py:25`; offline-compat pair `make/test_comfy_health.py:68` + `make/test_pipeline_cards.py:39`; H3 knob node-by-node repeat in `make/test_h3_pipeline.py`.
- e2e: merge `e2e/core/test_routing.py` into `test_routing_deep.py` and dedupe (`:25/:101`, `:81/:137`); merge `e2e/frames/test_pack_exports.py` + `test_pack_pixel_snap.py` + `test_pack_play.py` into `test_pack.py`; merge `test_remove_set.py` + `test_mirror_set.py` into `test_set_menu.py`; `test_edit_resize.py:14` overlaps `test_edit_methods.py:19`; parametrize `e2e/make/test_pipeline_kind.py:90/107`; merge `test_prompts_follow_pipeline.py:102/141` and `:119/153` setup; merge `e2e/core/test_shell.py:132/144`; one Dialog Escape/scrim test in `e2e/core/test_controls.py` instead of per-feature steps (`test_mirror_set.py:65`, `test_remove_set.py:49`, `test_delete.py:38`, `test_page_smoke.py:1113`, `test_catalog_portrait.py:78,142`); drop server-state asserts in e2e that regular tests already pin (render controls, source images, comfy status, editors, preferences); `e2e/core/test_journey.py` duplicates page-smoke steps; `tests/frames/test_build_ui.py:36` subsumed by `:63`.
- Tools/libs: `tools/sprite-packer/tests/test_sheet.py:199` dup of `test_layout.py:148` (and the 64x64 folder rebuilt at `:359`); `tools/prompt-forge/tests/test_variations.py:58/74/80` merge; animation-builder `test_animate.py:58,290/298` and CLI error rows overlapping `test_timing.py:151,189`; `libs/sprite-workbench/tests/test_edit.py:160,328,414` fold into neighbours; `test_pick.py:106/116` vs `test_animate.py:82/111` (test shared code once if shared); `tools/background-remover/tests/test_cutout.py:34/215`.
- `images.py` per-tool test copies are expected, but make them uniform: natural order, `name`, `none`, `mtime`, unknown sort with `match=`, recursion, missing folder (contact-sheet has only one test).

### Phase 3: shared helpers instead of copies
- `tests/conftest.py`: add `render_ids` (8 copies), `with_prompts` (5), `import_workflow` (7), workflow builders, one `until()` (3 copies), `get_response`; move `_img2img` out of `make/test_source_images.py`; reuse `Answers`, `make_folder`, `write_clip`, `capture_comfy` instead of local copies; move `SIZE`/`open_section` to `e2e/` (frames only); merge duplicate `from conftest import` lines; hoist inline imports; `llm/test_llm_failures.py:61` should import `InMemoryKeyStore` from `asset_workbench.keystore`.
- `e2e/conftest.py`: `_video_graph`, `_write`, `_choose`, one `OddFrame(frames, reason)` (3 copies), `current_step` (3 variants), `RENDER` regex (~11 copies), `open_project` (5 variants), the pipeline-dialog locator (9 copies), use existing `step()` instead of ~13 raw locators; stop importing private helpers across test files; `viewer_ready(page)`.
- Tools/libs: comfy-batch builders (`txt2img`, `img2img`, `custom_sampler_video`) to conftest; `run_cli` copies into conftest (comfy-batch, prompt-forge, frame-picker); background-remover `sprite_on` to conftest and use the `cli` fixture consistently; duplicate `frames` fixtures (frame-picker, sprite-packer, four in sprite-workbench); `prompt-forge/tests/test_client.py:30` own HTTPServer vs `chat_server`; dead `SIZE` in frame-picker `test_pick.py:24`.

### Phase 4: placement and naming
- Split `core/test_server.py` (539 lines): settings/keys to `llm/`, prompts/library/pipelines to `make/`, marks/export/delete/thumbnails to `gallery/`, static/logo/imports to `ui/`; only the 404 shape stays.
- Split `e2e/core/test_page_smoke.py` (1640 lines, stale docstring) into `e2e/make`, `e2e/refine`, `e2e/gallery`, `e2e/core`; move the `page.evaluate` JS-unit tests (`stripDetail`, `costLine`, undo history) to `e2e/core/test_js_units.py`.
- Strays: `frames/test_backgrounds.py` (not a frames test), `make/test_newer_renders.py` to `frames/`, `frames/test_build_ui.py` with `ui/`, board tests together in `make/test_progress.py`, `refine/test_more_like_this.py:57` into `make/test_generate_stage.py`, `refine/test_refine.py:98` into `make/test_render_prompts.py`, `core/test_events.py:77`, `llm/test_providers_and_keys.py` split, `gallery/test_exporter.py:109` contact sheet.
- Rename terse tests to the sentence style (`make/test_review_stage.py`, `core/test_studio.py`, `core/test_fsbrowse.py`, `make/test_comfy_service.py`, `frames`/`extractor` tests); `stages/open.js` is now a dialog; update `tests/README.md` (e2e list, naming, shared helpers) and `docs/spec/ui-components.md:241`.
- Test modules importing each other: comfy-batch `from test_workflow import ...`, `e2e/frames/test_undo.py`, `test_pack_play.py`, `e2e/gallery/test_gallery_top.py`, `e2e/make/test_writer.py`.

### Phase 5: fixed sleeps
- e2e `wait_for_timeout`: `test_page_smoke.py:148,1639`, `test_routing_deep.py:40,42,113`, `test_pick_tray.py:69,107`, `test_edit_resize.py:88`, `test_pack_play.py:37`, `test_render_controls.py:98,197,276`, `test_catalog_portrait.py:89,153`, `test_delete.py:84`; lightbox key-handler race worked around in four places.
- Unit sleeps: `make/test_render_queue.py:100,105,120,277` (event gates instead).

### Needs a product change (not a test change)
- `tools/background-remover` refusal to overwrite exits 1; cli-conventions says 2 (`test_cutout.py:360`).
- `tools/sprite-packer` "grid holds N sprites" exits 1; a library `ValueError` should be 2 (`test_sheet.py:296`).
- `background-remover` `parse_color` returns RGB where the spec's copied-helper table says RGBA.

### Missing coverage (additions, follow-up)
- Shared CLI flags through the CLI: `-q` untested in every tool; `--dry-run` missing for frame-extractor and frame-picker; `--force` success missing for frame-extractor, frame-picker, background-remover; `--sort`/`--recursive` untested via CLI in animation-builder, contact-sheet, frame-picker, sprite-packer; `mtime` sort untested anywhere.
- `--help`/`build_parser` smoke test per tool; `error:` prefix assertion per tool; direct tests of the copied helpers (`parse_color`, `parse_size`, `_make_progress`, `_require_directory`, `_refuse_existing`).
- `libs/sprite-workbench` `services/extraction.py` has no direct test; `libs/workbench-core` `serve` is untested.

## Verification when continuing
Per project: `cd <project> && uv run pytest`. asset-workbench has `tests/` (about 736 tests, ~2.5 minutes) and `tests/e2e/` (needs Chrome). Compare test counts before and after so only the intended tests vanish. Check `git status` for generated files before committing; finish by fast-forwarding `main`.
