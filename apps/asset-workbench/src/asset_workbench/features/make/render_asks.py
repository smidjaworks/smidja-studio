"""A render asked by name rather than from a dialog: one more of an asset (again) or an edit of a
picture with a pipeline, put on the project's render line as the page would put it there.

The page asks an again with ``POST /generate/again`` and an edit by building the edit's body
itself (``shared/edit_pictures.tsx``: ``bodyOf``, with the knobs it remembers). Both reach here:
the again route through :func:`again_asked`, and the agent tool ``queue_render``
(``features/core/board_tools/renders.py``) through :class:`RenderAsks`, which ``web/deps`` hands
the core area's routes, so the core area never imports this one. An edit asked here is the
page's edit dialog left as it opens: the pipeline remembered (``frame_edit.workflow``), else the
first that edits; its seeds, seed, strategy, colour snap, enhancer and longest side sent as the
page remembers them; the picture's own size; references left empty.
"""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import TypedDict, TypeVar, cast

from comfy_batch import media_of
from sprite_workbench.web.errors import Conflict, Gone, Invalid, Missing, Refusal

from ... import uploads
from ...jobs.line import Filed
from ...preferences import Preferences
from ...services.comfy_service import SEED_LIMIT, ComfyService
from ...services.gallery_service import GalleryService
from ...services.references import library_origin, ref_id, remember_origin, store_reference
from ...studio import Studio
from .again import asked_again, filed_again
from .made_with import MadeAnswer, made_with_of

# What an edit's results are tagged with, as the page's edit mode tags them (edit_modes.ts).
EDITED = "edited"
# The size an edit asks for when none is typed: the first picture's own.
SOURCE_SIZE = "source"
# How many colours "snap to its colours" moves every result to (edit_render.tsx).
SNAP_COLOURS = 16
# The page's seeds per picture, when it remembers none (edit_pictures.tsx); its choices.
SEEDS = 4
SEED_CHOICES = (1, 2, 4, 8)
# The longest sides the page offers to send (send_side.tsx); 0 sends a picture as it is.
SIDES = (0, 768, 1024, 1536)
QWEN_SIDE = 1024
MAX_LABEL = 80

T = TypeVar("T")
# A pipeline as ``ComfyService.workflows`` lists it.
Workflow = dict[str, object]


class Again(TypedDict):
    """A render asked again, ready for the line: its kind, body, label and where it is filed."""

    kind: str
    body: dict[str, object]
    label: str
    filed: Filed


def is_here(entry: dict[str, object], studio: Studio) -> bool:
    """Whether a library entry is a render of the open project."""
    path = entry.get("project_path")
    return bool(entry.get("render_id")) and (
        not path or Path(str(path)).resolve() == Path(studio.folder).resolve()
    )


def asset_named(
    render: str | None, library: str | None, studio: Studio, gallery: GalleryService
) -> dict[str, object]:
    """The one asset named: a held render, or a library entry."""
    if (render is None) == (library is None):
        raise Invalid("variant.choose_one", "name one picture: a render or a library entry")
    if render is None:
        return gallery.require(library or "")
    return studio.generate.with_tags([studio.generate.image(render)])[0]


def made_with_answer(
    entry: dict[str, object], studio: Studio, held: dict[str, object] | None
) -> MadeAnswer:
    """``held`` is the render of the open project the asset is: a kept copy from before
    ``made_with`` was kept asks it what made it (``made_with_of``)."""

    def is_held(image_id: str) -> bool:
        try:
            return studio.generate.source_file(image_id).is_file()
        except (KeyError, ValueError):
            return False

    return made_with_of(entry, is_held, held)


def held_render(
    entry: dict[str, object], render: str | None, studio: Studio
) -> dict[str, object] | None:
    """The render of the open project an asset is, None when it is no longer held."""
    render_id = render or (str(entry["render_id"]) if is_here(entry, studio) else None)
    try:
        return studio.generate.image(render_id) if render_id else None
    except Missing:
        return None


def again_asked(
    studio: Studio,
    gallery: GalleryService,
    *,
    render: str | None,
    library: str | None,
    seed: int,
    prompt: str | None,
    lyrics: str | None = None,
) -> Again:
    """One more render of an asset, asked as it was (its ``made_with``) with ``seed``, or with the
    words given (``again.py``), filed beside the asset and saying what it renders."""
    entry = asset_named(render, library, studio, gallery)
    held = held_render(entry, render, studio)
    kind, asked = asked_again(
        entry,
        made_with_answer(entry, studio, held),
        seed=seed,
        prompt=prompt,
        lyrics=lyrics,
        held=held,
    )
    label = str(entry.get("label") or "") or f"seed {seed}"
    return {
        "kind": kind,
        "body": asked,
        "label": f"again: {label}",
        "filed": filed_again(kind, asked, library=library, render=render),
    }


def not_a_picture(label: str) -> Refusal:
    return Invalid("source.label_not_a_picture", "{label} is not a picture", label=label)


def library_picture(studio: Studio, gallery: GalleryService, library_id: str) -> tuple[str, str]:
    """A library picture copied into the project's ``references/``, so a render, its retry and a
    resume after a restart can all load it: the stored name and the name to show. The copy
    remembers the entry, so what is made from it is linked back to it in the history."""
    entry = gallery.require(library_id)
    file = Path(entry["file"])
    if entry.get("kind") == "animation" or media_of(file.name) != "image":
        raise Invalid(
            "source.not_a_picture", "a source image has to be a picture, and that is not one"
        )
    if not file.is_file():
        raise Gone("source.file_gone", "that image's file is gone")
    data, label = file.read_bytes(), entry.get("label") or file.name
    if not uploads.opens_as_picture(data):  # a text file kept under a picture's name
        raise not_a_picture(label)
    stored = store_reference(studio.folder, data, file.suffix)
    remember_origin(studio.folder, stored, library_origin(entry))
    return stored, label


class RenderAsks:
    """What ``queue_render`` puts on the open project's render line: an again or an edit, each
    answered at once with the line's entry."""

    def __init__(
        self,
        studio: Studio,
        comfy: ComfyService,
        gallery: GalleryService,
        preferences: Preferences,
    ) -> None:
        self.studio, self.comfy, self.gallery = studio, comfy, gallery
        self.shared = preferences

    def again(
        self, *, render: str | None, library: str | None, prompt: str | None, seed: int | None
    ) -> dict[str, object]:
        chosen = seed if seed is not None else secrets.randbelow(SEED_LIMIT)
        asked = again_asked(
            self.studio, self.gallery, render=render, library=library, seed=chosen, prompt=prompt
        )
        self._answers()
        line = self.studio.renders
        return line.submit(asked["kind"], asked["body"], asked["label"], filed=asked["filed"])

    def edit(
        self,
        *,
        render: str | None,
        library: str | None,
        instruction: str,
        pipeline: str | None,
        seeds: int | None,
        seed: int | None,
    ) -> dict[str, object]:
        workflow = self._pipeline(pipeline)
        own_seed, name = self._picture(render, library)
        self._answers()
        image = render if render is not None else self._held_id(library or "")
        count = (
            seeds if seeds is not None else self._pref("picture_edit.seeds", SEEDS, SEED_CHOICES)
        )
        body = {
            "workflow": workflow["ref"],
            "images": [image],
            "instruction": instruction.strip(),
            "seeds": count,
            "tags": [EDITED],
            "size": SOURCE_SIZE,
            # The page sends every reference node it shows; left as it opens, each gets nothing.
            "slots": {},
            **self._knobs(workflow),
            **self._seed(seed, own_seed, count),
        }
        if workflow.get("enhancer") and self._pref("frame_edit.skip_enhancer", True, (True, False)):
            body["skip_enhancer"] = True
        return self.studio.renders.submit("edit", body, f"edit: {name}"[:MAX_LABEL])

    # ---- what the page would choose ----------------------------------------------------------

    def _pref(self, key: str, fallback: T, valid: tuple[T, ...]) -> T:
        """The project's choice, then the one every project shares, then ``fallback``; a value
        that is not one of ``valid`` (or not of the fallback's type) is passed over."""
        for held in (self.studio.preferences.get(), self.shared.get()):
            value = held.get(key)
            if type(value) is type(fallback) and value in valid:
                return cast("T", value)
        return fallback

    def _pipeline(self, asked: str | None) -> Workflow:
        """The pipeline an edit renders with: the one asked (by its ref or its name), else the one
        the edit dialogs remember, else the first that can edit (an image pipeline that takes a
        picture)."""
        workflows = self.comfy.workflows(self.studio.folder)
        edits = [w for w in workflows if w.get("type") == "image" and w.get("needs")]
        if asked:
            return _asked_pipeline(asked, workflows, edits)
        remembered = self._pref("frame_edit.workflow", "", tuple(str(w["ref"]) for w in edits))
        found = next((w for w in edits if w["ref"] == remembered), None)
        if found is None and not edits:
            raise Invalid(
                "render.no_edit_pipeline",
                "no pipeline here can edit a picture; import one that takes a picture in "
                "game › pipelines",
            )
        return found or edits[0]

    def _picture(self, render: str | None, library: str | None) -> tuple[int | None, str]:
        """The picture's own seed and its name; a clip, a track or a sheet is refused."""
        if (render is None) == (library is None):
            raise Invalid("variant.choose_one", "name one picture: a render or a library entry")
        if render is not None:
            image = self.studio.generate.picture(render, "only a picture can be edited")
        else:
            image = self.gallery.require(library or "")
            if image.get("kind") == "animation" or media_of(Path(image["file"]).name) != "image":
                raise Invalid(
                    "source.not_a_picture",
                    "a source image has to be a picture, and that is not one",
                )
        seed, name = image.get("seed"), str(image.get("label") or image.get("id") or "")
        return (seed if isinstance(seed, int) else None), name

    def _held_id(self, library: str) -> str:
        """A library picture as the render line loads it: its render when this project still holds
        it, else a copy kept in the project (as the page's ``heldId`` does)."""
        entry = self.gallery.require(library)
        held = held_render(entry, None, self.studio) if is_here(entry, self.studio) else None
        if held is not None:
            return str(held["id"])
        stored, _ = library_picture(self.studio, self.gallery, library)
        return ref_id(stored)

    def _seed(self, asked: int | None, own: int | None, count: int) -> dict[str, object]:
        """The seed asked; else the picture's own when the page keeps it (``same seed``) and its
        seeds fit; else none, and the line draws one."""
        if asked is not None:
            return {"seed": asked}
        same = self._pref("picture_edit.same_seed", True, (True, False))
        fits = own is not None and own + count <= SEED_LIMIT
        return {"seed": own} if same and fits else {}

    def _knobs(self, workflow: Workflow) -> dict[str, object]:
        """The knobs the page remembers: the seed strategy, the colour snap and the longest side
        sent (1024 for a Qwen-Image pipeline unless the person chose otherwise)."""
        knobs: dict[str, object] = {}
        if self._pref("picture_edit.strategy", "increment", ("increment", "random")) == "random":
            knobs["seed_strategy"] = "random"
        if self._pref("picture_edit.snap", False, (True, False)):
            knobs["snap"] = SNAP_COLOURS
        qwen = str(workflow.get("model") or "").startswith("qwen image")
        side = self._pref(f"send_side.{workflow['ref']}", QWEN_SIDE if qwen else 0, SIDES)
        if side:
            knobs["max_side"] = side
        return knobs

    def _answers(self) -> None:
        """ComfyUI asked before anything is put in line, which it could only fail; one that does
        not answer is refused with ComfyUI's own reason (not set up, down, a key refused)."""
        health = self.comfy.health()
        if not health["ok"]:
            raise Conflict(
                "render.comfy_down",
                "ComfyUI is not answering, so nothing was put in line: {why}",
                why=health["error"]["message"],
            )


def _asked_pipeline(asked: str, workflows: list[Workflow], edits: list[Workflow]) -> Workflow:
    """The pipeline named by its ref (``project:img2img.json``) or its name, any case, with or
    without ``.json``; one that cannot edit a picture is refused."""
    said = asked.strip().casefold()
    bare = said.removesuffix(".json")

    def named(workflow: Workflow) -> bool:
        name = str(workflow["name"]).casefold()
        return said == str(workflow["ref"]).casefold() or bare == name.removesuffix(".json")

    found = next((w for w in edits if named(w)), None)
    if found is not None:
        return found
    if any(named(w) for w in workflows):
        raise Invalid(
            "render.pipeline_cannot_edit",
            "{pipeline} does not take a picture, so it cannot edit one",
            pipeline=asked,
        )
    raise Missing(
        "render.pipeline_unknown",
        "there is no pipeline {pipeline}; these can edit a picture: {edits}",
        pipeline=asked,
        edits=", ".join(str(w["name"]) for w in edits) or "none",
    )
