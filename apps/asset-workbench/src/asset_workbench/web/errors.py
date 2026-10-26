"""One error shape on the wire, from everything the services raise.

Every failure answers ``{"code", "message", "params", "errors"}`` (see
sprite-workbench's ``web.errors``, whose answers and ``Refusal`` are installed
first; ``docs/spec/errors.md``). This app adds its own failures' codes; the
tests assert on ``message``.
"""

from __future__ import annotations

import traceback

from comfy_batch.client import ComfyError
from fastapi import FastAPI, Request
from sprite_workbench.web.errors import CODES as STAGE_CODES
from sprite_workbench.web.errors import answer
from sprite_workbench.web.errors import install_handlers as install_stage_handlers
from workbench_audit import MUTATING, record

from ..catalog.db import CatalogUnreadable
from ..generate_stage import Busy
from ..services.llm_service import LlmError


# Every code this app's failures carry, the stages' with the app's own, each with the names of
# the params its message is built from. A Refusal raised with a code not here, or with other
# params, fails test_every_refusal_is_a_known_code; the schema's ErrorCode names the same.
CODES: dict[str, tuple[str, ...]] = {
    **STAGE_CODES,
    "busy": (),
    "catalog.unreadable": (),
    "upstream.comfy": ("host",),
    "upstream.llm": (),
    "llm.no_model": (),
    "llm.key_withheld": (),
    "llm.no_key": ("provider",),
    "export.failed": (),
    "write.failed": (),
    "board.missing": ("id",),
    "board.limit_reached": ("max",),
    "board.no_name": (),
    "board.name_taken": ("name",),
    "board.last": (),
    "board.not_removed": ("id",),
    "board.picture.not_image": (),
    "board.picture.missing": ("name",),
    "board.picture.not_on_disk": (),
    "board.picture.choose_one": (),
    "board.picture.unreadable": (),
    "board.picture.too_large": (),
    "board.picture.render_not_image": (),
    "library.missing": ("id",),
    "board.picture.library_not_image": (),
    "board.sentence.empty": (),
    "board.sentence.too_long": ("max",),
    "board.writer.no_answer": (),
    "board.writer.no_notes": (),
    "catalog.no_name": ("what",),
    "catalog.not_one_of": ("field", "allowed"),
    "catalog.not_entry_id": ("field",),
    "catalog.animation_name_too_long": ("max",),
    "catalog.not_whole": ("field",),
    "catalog.below_one": ("field",),
    "catalog.missing": ("what",),
    "catalog.name_taken": ("what", "name"),
    "catalog.duplicate": ("what",),
    "catalog.unsaveable": ("what", "reason"),
    "catalog.order_incomplete": (),
    "catalog.standing_height_too_large": ("max",),
    "catalog.variant_of_itself": (),
    "catalog.variant_of_variant": (),
    "catalog.reference_empty": (),
    "catalog.animation_owner": (),
    "catalog.unknown_direction": (),
    "catalog.not_a_direction": ("name", "count", "direction"),
    "catalog.slot_taken": ("slots", "count", "what"),
    "catalog.scene_owner": (),
    "catalog.scene_layer_empty": (),
    "catalog.cue_empty": (),
    "catalog.cue_not_number": (),
    "catalog.cue_before_start": (),
    "catalog.cue_gain_range": ("low", "high"),
    "catalog.background_owner": (),
    "catalog.scroll_not_number": (),
    "catalog.scroll_range": ("low", "high"),
    "catalog.out_of_range": ("field", "low", "high"),
    "level.folder_too_long": ("max",),
    "level.too_many": ("max", "things"),
    "level.sprite_not_number": (),
    "level.sprite_scale_range": ("low", "high"),
    "level.prop_not_entry": (),
    "level.prop_not_number": (),
    "level.prop_scale_range": ("low", "high"),
    "level.marker_not_number": (),
    "level.tileset_elsewhere": (),
    "level.collision_unknown": ("allowed",),
    "level.cells_malformed": (),
    "level.tile_size_range": ("low", "high"),
    "level.cell_range": ("max_at", "max_tile"),
    "catalog.type_under_itself": (),
    "catalog.dump.not_a_dump": (),
    "catalog.dump.no_tables": (),
    "catalog.dump.bad_row": ("table", "reason"),
    "prompts.too_long": ("max",),
    "prompts.lyrics_too_long": ("max",),
    "prompts.variation_loop": (),
    "prompts.empty": (),
    "prompts.duplicate": (),
    "prompts.style.no_name": (),
    "prompts.style.name_too_long": ("max",),
    "prompts.style.empty": (),
    "prompts.style.too_long": ("max",),
    "prompts.search.no_name": (),
    "prompts.search.name_too_long": ("max",),
    "prompts.search.empty": (),
    "prompts.search.too_long": ("max",),
    "prompts.collection.no_name": (),
    "prompts.collection.name_too_long": ("max",),
    "prompts.collection.too_long": ("max",),
    "tag_rule.field_unknown": ("allowed",),
    "tag_rule.no_value": (),
    "tag_rule.value_too_long": ("max",),
    "tag_rule.kind_unknown": ("allowed",),
    "tag_rule.size_not_whole": (),
    "tag_rule.size_too_small": (),
    "tag_rule.no_tag": (),
    "catalog.export.format_unknown": (),
    "catalog.export.group_unknown": (),
    "catalog.export.include_unknown": (),
    "catalog.has_content": (),
    "catalog.area_missing": (),
    "catalog.assign.not_a_sheet": (),
    "catalog.assign.no_such_animation": ("animation",),
    "library.entry_missing": (),
    "catalog.assign.wrong_kind": (),
    "catalog.assign.no_owner": (),
    "catalog.assign.animation_unnamed": (),
    "character.no_description": ("name",),
    "character.reference_gone": ("name",),
    "character.references_not_theirs": ("name",),
    "character.references_unused": (),
    "character.use_invalid": ("reason",),
    "coverage.scope_unknown": (),
    "coverage.priority_unknown": ("allowed",),
    "coverage.status_unknown": ("allowed",),
    "character.no_images": (),
    "character.portrait_not_chosen": (),
    "library.image_missing": ("id",),
    "catalog.link_malformed": ("kinds",),
    "catalog.link_no_project": (),
    "library.duplicate": ("id",),
    "lineage.no_project": (),
    "render.size_malformed": (),
    "render.size_too_small": (),
    "render.no_settings": (),
    "render.many_starts": ("pipeline", "count"),
    "render.prompt_without_start": ("pipeline", "numbers"),
    "render.field_invalid": ("field", "reason"),
    "render.body_invalid": ("reason",),
    "render.no_prompts": (),
    "render.images_per_prompt_too_small": (),
    "render.nothing_to_retry": (),
    "render.prompt_gone": ("number",),
    "render.no_prompt_known": (),
    "render.prompt_not_listed": ("number",),
    "render.text_for_one": (),
    "render.seed_too_high": ("count", "things", "highest"),
    "render.edit_needs_picture": ("pipeline",),
    "render.edit_nothing_sent": (),
    "render.no_such_set": ("set",),
    "render.no_such_frame": ("set", "count", "number"),
    "render.not_held": ("id",),
    "generate.unknown_source_node": ("nodes",),
    "generate.source_missing": ("labels",),
    "generate.sources_short": ("label", "chosen", "count"),
    "render.not_a_picture": ("media", "why"),
    "render.not_a_clip": ("media", "why"),
    "source.choose_one": (),
    "source.unreadable": (),
    "source.too_large": ("name", "max_mb"),
    "library.image_gone": (),
    "source.not_a_picture": (),
    "source.file_gone": (),
    "source.label_not_a_picture": ("label",),
    "source.not_addable": (),
    "source.not_stored": (),
    "line.kind_unknown": ("allowed",),
    "line.body_not_object": (),
    "line.bad_id": (),
    "line.full": ("max",),
    "line.running": (),
    "line.not_running": (),
    "render.missing": ("id",),
    "line.sweep_too_big": ("max", "count"),
    "pipeline.starter_kind": (),
    "pipeline.kind_unknown": ("allowed",),
    "pipeline.scope_unknown": ("scope",),
    "pipeline.no_folder": (),
    "pipeline.missing": ("ref",),
    "pipeline.starter_kept": (),
    "pipeline.import_scope": (),
    "pipeline.import_no_project": (),
    "pipeline.file_missing": ("path",),
    "pipeline.not_json": (),
    "tab.limit_reached": ("max",),
    "tab.last": (),
    "tab.rendering": (),
    "sweep.axes": ("count",),
    "sweep.same_field": (),
    "sweep.too_big": ("max", "count"),
    "palette.not_a_colour": ("colour",),
    "palette.slot_unused": (),
    "palette.no_slot": (),
    "palette.slot_off": (),
    "motion.no_prompt": (),
    "motion.prompt_too_long": ("max",),
    "motion.note_too_long": ("max",),
    "motion.rules_too_long": ("max",),
    "motion.no_answer": (),
    "source.folder_missing": ("path",),
    "source.game_folder": (),
    "project.none_open": (),
    "frameset.none_open": (),
    "describe.pipeline_gone": ("name",),
    "describe.no_pipeline": (),
    "describe.pipeline_unfit": ("name", "problem"),
    "describe.preset_missing": (),
    "describe.choose_one": (),
    "board.picture.gone": (),
    "describe.too_large": (),
    "render.gone": (),
    "describe.not_a_picture": (),
    "refine.lines_too_many": ("field", "max"),
    "refine.line_malformed": ("field",),
    "refine.line_too_long": ("field",),
    "refine.no_target": (),
    "refine.target_too_long": ("max",),
    "refine.no_prompt": (),
    "prompt.too_long": ("max",),
    "refine.seen_too_many": ("max",),
    "refine.nothing_described": (),
    "refine.keep_too_long": ("max", "max_text"),
    "prompt.rules_too_long": ("max",),
    "writer.empty_answer": (),
    "likeness.count": ("low", "high"),
    "likeness.lines_too_many": ("max",),
    "likeness.line_malformed": (),
    "likeness.line_too_long": (),
    "likeness.nothing_described": (),
    "writer.bad_format": (),
    "likeness.mostly_odd": (),
    "looks.writer_grouped_none": (),
    "looks.none_yet": (),
    "looks.writer_placed_none": (),
    "refine.loop_running": (),
    "refine.rounds_range": ("max",),
    "refine.prompt_busy": (),
    "refine.already_running": (),
    "refine.nothing_to_resume": (),
    "refine.loop_running_wait": (),
    "refine.no_round": ("n",),
    "refine.render_empty": (),
    "chat.no_prompt": (),
    "chat.no_ask": (),
    "chat.ask_too_long": ("max",),
    "chat.thread_full": ("max",),
    "chat.turn_malformed": (),
    "chat.turn_too_long": (),
    "clip.undescribable": ("reason",),
    "clip.described_nothing": ("name",),
    "clip.picture_not_stored": (),
    "clip.render_gone": (),
    "describe.no_question": (),
    "describe.question_too_long": ("max",),
    "describe.shape_unknown": ("allowed",),
    "describe.preset_no_name": (),
    "describe.preset_name_too_long": ("max",),
    "describe.detail_unknown": ("allowed",),
    "describe.temperature_range": ("low", "high"),
    "looks.tag_blank": (),
    "looks.no_group": (),
    "looks.merge_same": (),
    "looks.tag_taken": ("tag",),
    "looks.count": ("low", "high"),
    "looks.all_placed": (),
    "looks.nothing_grouped": (),
    "describe.no_pipeline_set": (),
    "prompts.nothing_to_save": (),
    "llm.no_model_set": (),
}


def _missing(exc: KeyError) -> str:
    """What a KeyError says to the page: its own words when it was raised with a sentence
    ("no such area", "render 3 is no longer held"), else "no such item" -- a bare key (an id, a
    set's name) means nothing to read on its own."""
    said = exc.args[0] if exc.args and isinstance(exc.args[0], str) else ""
    return said if said.startswith(("no ", "not ")) or " is " in said else "no such item"


def install_handlers(app: FastAPI) -> None:
    install_stage_handlers(app)

    @app.exception_handler(Busy)
    async def _already_rendering(request: Request, exc: Busy):
        return answer(409, "busy", str(exc))

    @app.exception_handler(CatalogUnreadable)
    async def _catalog_unreadable(request: Request, exc: CatalogUnreadable):
        # The file is left alone; the message names it so it can be restored from a dump.
        return answer(409, "catalog.unreadable", str(exc))

    @app.exception_handler(ComfyError)
    async def _comfy_failed(request: Request, exc: ComfyError):
        # ComfyUI being down or rejecting the workflow is not this server's bug;
        # without this the page would only ever see "Internal Server Error".
        return answer(502, "upstream.comfy", str(exc))

    @app.exception_handler(LlmError)
    async def _llm_failed(request: Request, exc: LlmError):
        # The writer's model being unreachable or refusing the key is not this server's bug either.
        return answer(502, "upstream.llm", str(exc))

    @app.exception_handler(IndexError)
    async def _no_such_frame(request: Request, exc: IndexError):
        # sprite-workbench's stages address frames by position and say so.
        return answer(404, "no_frame", str(exc) or "no such frame")

    @app.exception_handler(KeyError)
    async def _no_such(request: Request, exc: KeyError):
        return answer(404, "not_found", _missing(exc))

    @app.exception_handler(Exception)
    async def _bug(request: Request, exc: Exception):
        # Anything unexpected is our bug; keep the one shape for it. A changing
        # request's crash is already in the audit trail (the middleware saw it); a read's is not.
        if request.method not in MUTATING:
            record("server", f"{request.method} {request.url.path}", level="error", status="500",
                   target=f"{type(exc).__name__}: {exc}"[:300],
                   detail={"traceback": "".join(traceback.format_exception(exc))[-6000:]})
        return answer(500, "internal", f"internal error: {type(exc).__name__}: {exc}",
                      {"type": type(exc).__name__})
