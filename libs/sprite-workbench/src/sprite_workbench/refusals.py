"""The one error shape, and the refusals that carry it: no web here, so a stage can raise them.

A failure is ``{"code", "message", "params", "errors"}``: a stable code the page keys a
translation on, the English sentence, the values it is built from, and the problems behind it
(docs/spec/errors.md). ``web.errors`` answers them over HTTP.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable, Mapping
from typing import ParamSpec, Protocol, TypeVar, cast

_P = ParamSpec("_P")
_R = TypeVar("_R")


def sub_error(
    code: str, message: str, field: str | None = None, params: Mapping[str, object] | None = None
) -> dict:
    """One entry of an error's ``errors``."""
    return {
        "code": code,
        "message": message,
        **({"field": field} if field else {}),
        "params": dict(params or {}),
    }


def error_body(
    code: str,
    message: str,
    params: Mapping[str, object] | None = None,
    errors: Iterable[Mapping[str, object]] = (),
) -> dict:
    """The Error object on its own: what an answer's ``error`` field holds too."""
    return {
        "code": code,
        "message": message,
        "params": dict(params or {}),
        "errors": [dict(e) for e in errors],
    }


def _plain(value: object) -> object:
    """A param as JSON carries it: a path or an enum by its words."""
    return (
        value if isinstance(value, (str, int, float, bool, type(None), list, dict)) else str(value)
    )


class Refusal(Exception):
    """A no with a code: ``Refusal("board.limit_reached", "a game holds at most {max} boards", status=409, max=8)``.

    The message is formatted from ``params``, so the sentence and the values the
    page translates from cannot drift apart. Every code is in ``CODES`` with the
    names of its params (a test reads the raises). Raise one of the kinds below
    where a builtin was raised, so a caller's ``except ValueError`` still holds."""

    status = 400

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status: int | None = None,
        errors: Iterable[Mapping[str, object]] = (),
        **params: object,
    ):
        self.code = code
        self.params = {k: _plain(v) for k, v in params.items()}
        self.message = message.format(**params) if params else message
        if status is not None:
            self.status = status
        self.errors = [dict(e) for e in errors]
        super().__init__(self.message)

    def __str__(self) -> str:  # a KeyError's own would quote it
        return self.message

    def body(self) -> dict:
        return error_body(self.code, self.message, self.params, self.errors)


class Invalid(Refusal, ValueError):
    """A bad value or something the state does not allow: 400, a ValueError to a caller."""


class Missing(Refusal, KeyError):
    """What was named is not there: 404, a KeyError to a caller."""

    status = 404


class Gone(Refusal, FileNotFoundError):
    """A file or folder that was named is not on disk: 404, a FileNotFoundError to a caller."""

    status = 404


class Exists(Refusal, FileExistsError):
    """It would overwrite or clash with what is there: 409, a FileExistsError to a caller."""

    status = 409


class NoFrame(Refusal, IndexError):
    """A frame addressed by a position the list does not have: 404 ``no_frame``, an IndexError
    to a caller."""

    status = 404

    def __init__(self, index: int) -> None:
        super().__init__("no_frame", "no such frame")
        self.index = index


class Conflict(Refusal):
    """Nothing is wrong with what was asked, only not now (no project open, already running): 409."""

    status = 409


class Coded(Protocol):
    """A tool's own complaint that carries a code (sprite-packer's ``AnchorError``)."""

    code: str
    template: str
    params: dict[str, object]


def invalid_from(error: Coded) -> Invalid:
    """A tool's coded complaint as an ``Invalid``: the same code, sentence and params.

    A tool knows nothing of this shape, so it raises its own ``ValueError``; the lib says it
    here, once, rather than the code being passed along at every call site."""
    refusal = Invalid(error.code, str(error))
    refusal.params = {name: _plain(value) for name, value in error.params.items()}
    return refusal


def invalid_on(kind: type[Exception]) -> Callable[[Callable[_P, _R]], Callable[_P, _R]]:
    """A tool's function whose coded complaint (``kind``, a ``Coded``) is said as an ``Invalid``:
    ``survey = invalid_on(SizeError)(frame_sizer.size.survey)``."""

    def said(work: Callable[_P, _R]) -> Callable[_P, _R]:
        @functools.wraps(work)
        def run(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            try:
                return work(*args, **kwargs)
            except kind as error:
                raise invalid_from(cast(Coded, error)) from None

        return run

    return said


# Every code a failure can carry, with the names of the params its message is built from. The
# fallbacks are the handlers' own; a stage's refusals follow. The app adds its own to these
# (asset_workbench.web.errors.CODES), and the schema's ErrorCode names the same.
CODES: dict[str, tuple[str, ...]] = {
    "bad_request": (),
    "validation.missing": ("field",),
    "validation.invalid": (),
    "validation.json": (),
    "validation.not_object": (),
    "forbidden": (),
    "not_found": (),
    "no_route": ("path",),
    "no_frame": (),
    "conflict": (),
    "conflict.exists": (),
    "conflict.stale": (),
    "conflict.no_sheet": (),
    "disk": (),
    "internal": ("type",),
    "edit.grid_unknown": ("value",),
    "edit.method_unknown": ("allowed", "value"),
    "edit.sample_from_unknown": ("allowed", "value"),
    "edit.outline_dark_range": ("max",),
    "edit.not_a_checkerboard": (),
    "edit.edge_clear": (),
    "edit.indices_not_whole": (),
    "edit.index_not_whole": ("value",),
    "edit.layer.not_data_url": ("layer", "frame"),
    "edit.layer.too_large": ("layer", "frame"),
    "edit.layer.not_base64": ("layer", "frame"),
    "edit.layer.not_png": ("layer", "frame"),
    "edit.layer.unreadable": ("layer", "frame"),
    "edit.layer.wrong_size": ("layer", "frame", "width", "height", "frame_width", "frame_height"),
    "edit.layout.malformed": (),
    "edit.layout.layer_count": ("max",),
    "edit.layout.layer_not_object": (),
    "edit.layout.bad_id": ("id",),
    "edit.layout.duplicate_id": ("id",),
    "edit.layout.name_length": ("id", "max"),
    "edit.layout.opacity_range": ("id",),
    "edit.layout.active_missing": ("id",),
    "edit.anchors_not_object": (),
    "edit.anchors_frames_not_object": (),
    "edit.anchors_no_frame": ("frame",),
    "edit.key_no_frame": ("frame",),
    "edit.resize_and_normalise": (),
    "edit.preview_no_size": (),
    "edit.keep_no_frame": ("frame",),
    "edit.no_frame": ("frame",),
    "edit.spec_not_object": ("frame",),
    "edit.source_not_object": ("frame",),
    "edit.source_unknown": ("frame", "allowed"),
    "edit.layers_not_list": ("frame",),
    "edit.too_many_layers": ("frame", "max"),
    "edit.layer_not_object": ("frame",),
    "edit.layer_bad_id": ("frame", "id"),
    "edit.layer_duplicate_id": ("frame", "id"),
    "edit.layer_opacity_range": ("id", "frame"),
    "save.not_empty": ("path",),
    "versions.no_version": ("version",),
    "versions.keep_this_one": ("version",),
    "versions.in_use": ("version", "by"),
    "frameset.nothing_to_remove": (),
    "frameset.no_such_frame": ("frame",),
    "frameset.last_frame": ("count",),
    "edit.anchors_before_resize": (),
    "edit.name_clash": ("name",),
    "compose.picture_bad_name": (),
    "compose.picture_too_large": (),
    "compose.picture_unusable": (),
    "compose.picture_too_wide": ("max",),
    "compose.sheet_frames_gone": ("sheet", "folder"),
    "compose.not_number": ("field",),
    "compose.not_whole": ("field",),
    "compose.out_of_range": ("field", "low", "high"),
    "compose.not_one_of": ("field", "allowed"),
    "compose.holds_not_object": (),
    "compose.hold_bad_position": ("position",),
    "compose.window_malformed": ("field",),
    "compose.window_reversed": ("field",),
    "compose.malformed": (),
    "compose.no_base_animation": ("animation",),
    "compose.layer_not_object": (),
    "compose.layer_bad_id": ("id",),
    "compose.layer_duplicate": ("id",),
    "compose.layer_no_set": ("id", "set"),
    "compose.layer_no_point": ("id",),
    "compose.pin_not_object": ("id",),
    "compose.pin_bad_position": ("id", "position"),
    "compose.frames_not_object": ("id",),
    "compose.key_no_frame": ("id", "frame"),
    "compose.key_not_object": ("id", "frame"),
    "compose.too_many_layers": ("max",),
    "compose.no_picture_store": (),
    "compose.base_empty": (),
    "save.exists": ("path",),
    "animate.bad_name": (),
    "animate.resize_malformed": ("value",),
    "animate.resize_too_small": (),
    "animate.rate_twice": (),
    "animate.fps_invalid": ("value",),
    "animate.duration_too_short": (),
    "animate.durations_malformed": ("value",),
    "animate.durations_misfit": ("given", "count"),
    "animate.hold_malformed": ("value",),
    "animate.hold_backwards": ("range",),
    "animate.hold_outside": ("index", "count"),
    "animate.repeat_malformed": ("value",),
    "animate.repeat_backwards": ("range",),
    "animate.repeat_outside": ("index", "count"),
    "animate.repeat_too_few": (),
    "animate.scale_and_resize": (),
    "animate.scale_not_number": ("value",),
    "animate.scale_not_positive": (),
    "animate.format_unknown": ("allowed",),
    "animate.resample_unknown": ("allowed",),
    "animate.colors_range": ("low", "high"),
    "animate.quality_range": ("low", "high"),
    "animate.frames_not_list": (),
    "animate.no_frame": ("frame", "count"),
    "animate.sizes_differ": ("sizes",),
    "animate.webp_too_large": ("max", "width", "height"),
    "animate.bad_flip": (),
    "animate.flip_of_flip": ("name", "source"),
    "animate.flip_of_parts": ("name",),
    "animate.parts_flipped": ("name",),
    "animate.runs_not_list": (),
    "animate.bad_run": ("value",),
    "animate.run_outside": ("start", "end", "count"),
    "animate.runs_overlap": (),
    "animate.two_untils": (),
    "animate.until_turns": (),
    "animate.flip_of_itself": (),
    "animate.name_taken": ("name",),
    "animate.name_reserved": ("name",),
    "animate.no_such_animation": ("name",),
    "animate.unsaved": ("name",),
    "animate.order_mismatch": ("names",),
    "anchors.not_whole": ("field",),
    "anchors.point_malformed": ("field",),
    "anchors.point_outside": ("field", "x", "y", "width", "height"),
    "anchors.box_malformed": ("field",),
    "anchors.box_too_small": ("field",),
    "anchors.box_outside": ("field", "x", "y", "w", "h", "width", "height"),
    "anchors.shape_corners": ("field", "max"),
    "anchors.shape_doubled": ("field",),
    "anchors.shape_flat": ("field",),
    "anchors.shape_crossed": ("field",),
    "anchors.area_malformed": ("field",),
    "anchors.shape_unknown": ("field", "shape"),
    "anchors.too_many_points": ("max",),
    "anchors.bad_point_name": ("name",),
    "anchors.frame_not_object": ("frame",),
    "anchors.points_not_object": ("frame",),
    "anchors.point_unlisted": ("frame", "name"),
    "pack.cell_malformed": ("value",),
    "pack.cell_too_small": (),
    "pack.grid_too_small": ("columns", "rows", "holds", "count"),
    "pack.margin_too_wide": ("margin", "max_width"),
    "pack.sprite_too_wide": ("name", "width", "usable"),
    "pack.sprite_over_cell": ("name", "width", "height", "cell_width", "cell_height"),
    "pack.not_a_colour": ("value",),
    "pack.not_whole": ("field",),
    "pack.below_minimum": ("field", "min"),
    "pack.engine_unknown": ("allowed", "value"),
    "pack.colors_too_many": ("max",),
    "pack.mode_unknown": ("allowed",),
    "pack.data_with_snap": (),
    "pack.nothing_to_preview": (),
    "pack.sets_malformed": (),
    "pack.sets_too_many": ("max",),
    "pack.set_twice": ("set",),
    "pack.no_such_set": ("set",),
    "pack.set_empty": ("set",),
    "pack.data_with_sets": (),
    "pack.animation_twice": ("name",),
    "pack.own_at_outside": ("max",),
    "pack.order_malformed": (),
    "pack.left_out_malformed": (),
    "pack.all_left_out": ("set",),
    "pack.no_picture_store": (),
    "pack.picture_too_large": (),
    "pack.picture_unusable": (),
    "pack.picture_too_wide": ("max",),
    "pack.no_such_picture": ("picture",),
    "size.not_whole": ("field",),
    "size.not_whole_value": ("field", "value"),
    "size.out_of_range": ("field", "low", "high", "value"),
    "size.target_range": ("max", "value"),
    "size.frames_not_list": ("field",),
    "size.not_object": (),
    "size.anchor_unknown": ("allowed", "value"),
    "size.resample_unknown": ("allowed", "value"),
    "size.reference_range": ("count", "value"),
    "size.reference_empty": ("frame",),
    "size.no_character": ("name",),
    "size.mixed_sizes": ("sizes",),
    "resize.not_whole": ("field",),
    "resize.not_whole_value": ("field", "value"),
    "resize.out_of_range": ("field", "max", "value"),
    "resize.not_object": (),
    "resize.fit_unknown": ("allowed", "value"),
    "resize.anchor_unknown": ("allowed", "value"),
    "resize.resample_unknown": ("allowed", "value"),
    "crop.not_whole": ("field",),
    "crop.not_one_of": ("field", "allowed", "value"),
    "crop.box_malformed": (),
    "crop.box_empty": ("w", "h"),
    "crop.room_range": ("max", "value"),
    "crop.not_object": (),
    "crop.box_outside": ("x", "y", "w", "h", "width", "height"),
    "crop.no_frame": ("frame", "count"),
    "crop.no_frames": (),
    "crop.keep_some": (),
    "crop.nothing_found": (),
    "clean.negative": ("field",),
    "clean.out_of_range": ("field",),
    "clean.grid": (),
    "clean.no_frame": ("frame",),
    "clean.keep_malformed": (),
    "clean.nothing_found": (),
    "place.malformed": ("field", "shape"),
    "place.not_whole": ("field",),
    "place.size_range": ("max", "width", "height"),
    "place.no_places": (),
    "place.too_far": ("max",),
    "place.count": ("places", "frames"),
    "place.no_frames": (),
    "place.misses": ("x", "y", "frame", "width", "height"),
    "warp.choose_one": ("allowed", "given"),
    "warp.only_with": ("field", "ways"),
    "warp.malformed": ("field", "shape"),
    "warp.not_number": ("field",),
    "warp.not_above": ("field",),
    "warp.not_whole": ("field",),
    "warp.too_far": ("field", "max"),
    "warp.no_tile": (),
    "warp.tile_shape": ("width", "height"),
    "warp.wall_unknown": ("allowed",),
    "warp.no_width": (),
    "warp.no_from": (),
    "warp.resample_unknown": ("allowed",),
    "warp.corners_order": ("field",),
    "warp.size_range": ("width", "height", "max"),
    "warp.no_frames": (),
    "warp.misses": ("frame", "width", "height"),
    "sequence.empty": (),
    "sequence.malformed": ("part",),
    "sequence.step": ("part",),
    "sequence.too_long": ("max",),
    "sequence.no_frame": ("frame", "count"),
    "redraw.no_frame": ("frame",),
    "redraw.nothing_chosen": (),
    "pick.method_unknown": ("allowed",),
    "pick.threshold_range": ("max",),
    "pick.compare_unknown": ("allowed",),
    "pick.scene_threshold_range": (),
    "pick.no_frame": ("frame",),
    "pick.range_outside": ("count",),
    "compose.frame_unshowable": (),
    "compose.no_such_set": (),
    "extract.no_video": ("path",),
    "extract.not_empty": ("path",),
    "edit.op_unknown": ("allowed",),
    "edit.op_needs": (),
    "recolour.table_invalid": ("reason",),
    "recolour.look_invalid": ("reason",),
    "recolour.look_name": ("max",),
    "stage.no_folder": (),
    "edit.layer_kind_unknown": ("allowed", "value"),
}
