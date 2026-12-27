"""A render asked by name rather than from a dialog: one more of an asset (again) or an edit of a
picture with a pipeline, put on the project's render line as the page would put it there.

The page asks an again with ``POST /generate/again`` and an edit by building the edit's body
itself (``shared/edit_pictures.tsx``: ``bodyOf``, with the knobs it remembers). Both reach here:
the again route through :func:`again_asked`, and the agent tool ``queue_render``
(``features/core/board_tools/renders.py``) through :class:`RenderAsks`, which ``web/deps`` hands
the core area's routes, so the core area never imports this one. An edit asked here is the
page's edit dialog left as it opens: the pipeline remembered (``frame_edit.workflow``), else the
first that edits; its seeds, seed, strategy, colour snap, enhancer and longest side sent as the
page remembers them; the picture's own size; references left empty unless the call fills them
(``slots``). One through a pipeline that makes a clip is make moves' ask instead: one clip, at the
pipeline's own size, or on a ``canvas`` and ``seconds`` long when the call says so.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import NotRequired, TypedDict, TypeVar, cast

from comfy_batch import media_of
from sprite_workbench.web.errors import Conflict, Gone, Invalid, Missing, Refusal
from workbench_files import Reason, Refused

from ... import uploads
from ...backdrops import NONE
from ...jobs.line import Filed
from ...preferences import Preferences
from ...services.comfy_service import SEED_LIMIT, ComfyService
from ...services.gallery_service import GalleryService
from ...services.media_knobs import length_override
from ...services.pipeline_takes import load_pipeline
from ...services.references import library_origin, ref_id, remember_origin, store_reference
from ...studio import Studio
from ...web.wire import Upload
from . import pipeline_settings
from .again import asked_again, filed_again
from .made_with import MadeAnswer, made_with_of
from .render_jobs import MORE_IMAGE_INDEX
from .render_queue import ITEM_KEYS, rest_of_edit

# What an edit's results are tagged with, as the page's edit mode tags them (edit_modes.ts).
EDITED = "edited"
# What a clip made of a picture is tagged with, and the dialog that asks it (moves_ask.tsx).
MOVES = "moves"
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
# The kinds of pipeline that make something to look at or listen to.
MAKES = ("image", "video", "audio")

T = TypeVar("T")
# A pipeline as ``ComfyService.workflows`` lists it.
Workflow = dict[str, object]


class PictureSlot(TypedDict):
    """One picture a pipeline takes: its node, which ``slots`` names, what it is called there,
    and whether it may be left out."""

    slot: str
    label: str
    optional: bool


class PipelineRow(TypedDict):
    """A pipeline as the agent tool ``list_pipelines`` says it."""

    ref: str
    name: str
    makes: str
    needs: list[str]
    slots: NotRequired[list[PictureSlot]]
    model: NotRequired[str]
    host: NotRequired[str]
    missing: NotRequired[list[str]]
    unset: NotRequired[list[str]]


class PipelineSettings(TypedDict):
    """What of one pipeline can be set, as ``list_pipelines`` says it when it is named."""

    ref: str
    settings: list[pipeline_settings.Setting]


class HostRow(TypedDict):
    """A saved ComfyUI host as ``list_pipelines`` says it, where a person has more than one."""

    id: str
    name: str
    in_use: bool
    answers: bool


class PipelinesListed(TypedDict):
    live: bool
    pipelines: list[PipelineRow]
    chosen: NotRequired[str]
    hosts: NotRequired[list[HostRow]]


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


def _no_source(refused: Refused) -> Refusal:
    """Why a dropped file is no source picture, in the API's codes."""
    if refused.reason is Reason.UNREADABLE:
        return Invalid("source.unreadable", "the dropped file could not be read")
    if refused.reason is Reason.TOO_LARGE:
        return Invalid(
            "source.too_large",
            "{name} is too large; a source image is at most {max_mb} MB",
            name=refused.name,
            max_mb=uploads.megabytes(refused),
        )
    return not_a_picture(Path(refused.name).name)


def dropped_picture(project: Path, upload: Upload) -> str:
    """A picture dropped from disk, checked and copied into the project's ``references/``: the
    stored name."""
    data = uploads.read(uploads.SOURCE_PICTURES, upload.name, upload.data, _no_source).data
    return store_reference(project, data, Path(upload.name).suffix)


class RenderAsks:
    """What ``queue_render`` puts on the open project's render line: an again or an edit, each
    answered at once with the line's entry."""

    def __init__(
        self,
        studio: Studio,
        comfy: ComfyService,
        gallery: GalleryService,
        preferences: Preferences,
        *,
        backdrop: str = NONE,
    ) -> None:
        self.studio, self.comfy, self.gallery = studio, comfy, gallery
        self.shared = preferences
        # The background asked for when the call says none: the setting's.
        self.backdrop = backdrop

    def again(
        self,
        *,
        render: str | None,
        library: str | None,
        prompt: str | None,
        seed: int | None,
        host: str | None = None,
    ) -> dict[str, object]:
        chosen = seed if seed is not None else secrets.randbelow(SEED_LIMIT)
        asked = again_asked(
            self.studio, self.gallery, render=render, library=library, seed=chosen, prompt=prompt
        )
        filed: Filed = {**asked["filed"], **self._host(asked["kind"], asked["body"], host)}
        line = self.studio.renders
        return line.submit(asked["kind"], asked["body"], asked["label"], filed=filed)

    def edit(
        self,
        *,
        render: str | None,
        library: str | None,
        instruction: str,
        pipeline: str | None,
        seeds: int | None,
        seed: int | None,
        backdrop: str | None = None,
        slots: Mapping[str, str] | None = None,
        canvas: Mapping[str, object] | None = None,
        seconds: float | None = None,
        host: str | None = None,
    ) -> dict[str, object]:
        """A picture changed by a pipeline that edits pictures, or made a clip by one that makes
        clips. ``slots`` says what else the pipeline is given (a held render per node),
        ``canvas`` what the picture is laid on first, ``seconds`` how long a clip is."""
        workflow = self._pipeline(pipeline)
        own_seed, name = self._picture(render, library)
        filed = self._host("edit", {"workflow": workflow["ref"]}, host)
        image = render if render is not None else self._held_id(library or "")
        asked = {
            "workflow": workflow["ref"],
            "images": [image],
            "instruction": instruction.strip(),
            # The page sends every reference node it shows; one not named here gets nothing.
            "slots": dict(slots or {}),
            **({"canvas": dict(canvas)} if canvas else {}),
            **self._length(workflow, seconds),
        }
        if workflow["type"] == "video":
            count = seeds or 1
            body = {
                **asked,
                "maker": MOVES,
                "seeds": count,
                "tags": [MOVES],
                "backdrop": backdrop,
                **self._seed(seed, own_seed, count),
            }
            return self.studio.renders.submit(
                "edit", body, f"clip: {name}"[:MAX_LABEL], filed=filed
            )
        count = (
            seeds if seeds is not None else self._pref("picture_edit.seeds", SEEDS, SEED_CHOICES)
        )
        body = {
            **asked,
            "seeds": count,
            "tags": [EDITED],
            # A canvas is the size already.
            **({} if canvas else {"size": SOURCE_SIZE}),
            "backdrop": backdrop or self.backdrop,
            **self._knobs(workflow),
            **self._seed(seed, own_seed, count),
        }
        if workflow.get("enhancer") and self._pref("frame_edit.skip_enhancer", True, (True, False)):
            body["skip_enhancer"] = True
        return self.studio.renders.submit("edit", body, f"edit: {name}"[:MAX_LABEL], filed=filed)

    def fresh(
        self,
        *,
        prompt: str,
        pipeline: str | None,
        count: int,
        seed: int | None,
        size: str | None,
        lyrics: str | None,
        backdrop: str | None = None,
        host: str | None = None,
        settings: Mapping[str, object] | None = None,
    ) -> dict[str, object]:
        """Something new from a prompt: exact images of the words given, apart from the project's
        prompts and its last run, and filed in no tab, as an asset asked again is. ``settings``
        are the pipeline's own, by the names :meth:`settings` lists."""
        workflow = self._from_words(pipeline)
        if lyrics and workflow["type"] != "audio":
            raise Invalid(
                "render.lyrics_for_audio",
                "lyrics are for a pipeline that makes audio only; {pipeline} does not",
                pipeline=workflow["name"],
            )
        first = seed if seed is not None else secrets.randbelow(SEED_LIMIT - count)
        if first + count > SEED_LIMIT:
            raise Invalid(
                "render.seed_too_high",
                "seed is too high for {count} {things}; the highest is {highest}",
                count=count,
                things="images",
                highest=SEED_LIMIT - count,
            )
        filed: Filed = {"tab": None, **self._host("items", {"workflow": workflow["ref"]}, host)}
        words = prompt.strip()
        if not words:
            raise Invalid("again.no_words", "the words it was made with are not known; write some")
        items = [
            {
                "prompt_index": 0,
                "image_index": MORE_IMAGE_INDEX + at,
                "seed": first + at,
                "prompt": words,
                "lyrics": lyrics,
            }
            for at in range(count)
        ]
        body = {"workflow": workflow["ref"], "items": items, "size": size, "apart": True}
        if workflow["type"] == "image" or backdrop:
            body["backdrop"] = backdrop or self.backdrop
        if settings:
            graph, info = self._graph(workflow, cast("str | None", filed.get("host")))
            name = str(workflow["name"])
            body["overrides"] = pipeline_settings.overrides(graph, info, settings, name)
        label = f"new: {words}"[:MAX_LABEL]
        return self.studio.renders.submit("items", body, label, filed=filed)

    def retry(self, job_id: str, host: str | None = None) -> dict[str, object]:
        """What an ended job did not make, in line again: the same words and seeds, the images it
        made left out. One whose images were never planned is put in line again as it was asked.
        It goes to the ComfyUI host it was asked for, or to another one named."""
        line = self.studio.renders
        entry = line.get(job_id)
        if entry["state"] in ("waiting", "running"):
            raise Invalid("render.not_ended", "job {id} has not ended", id=job_id)
        kind, body = str(entry["kind"]), cast("dict[str, object]", entry["body"])
        items = cast("list[dict[str, object]]", entry.get("items") or [])
        left = [item for item in items if item.get("status") != "done"]
        if not left and (items or entry["state"] == "done"):
            raise Invalid("render.nothing_failed", "job {id} made everything asked", id=job_id)
        filed: Filed = {"tab": cast("str | None", entry.get("tab"))}
        label = f"again: {entry.get('label') or kind}"[:MAX_LABEL]
        if kind == "edit":
            made = [item["image_index"] for item in items if item.get("status") == "done"]
            asked = {key: value for key, value in body.items() if key != "made"}
            # With no seed written down yet, nothing was made: it is asked again whole.
            body = rest_of_edit(asked, items, made) or asked
        elif left and entry.get("plan"):
            keys = [key for key in ITEM_KEYS if key != "prompt_id"]
            kind = "items"
            body = {
                **cast("dict[str, object]", entry["plan"]),
                "items": [{k: item[k] for k in keys if item.get(k) is not None} for item in left],
            }
        elif kind != "items":
            raise Invalid(
                "render.retry_on_page", "job {id} was asked on the page; retry it there", id=job_id
            )
        asked_of = cast("str | None", entry.get("host"))
        filed = {**filed, **self._host(kind, body, host or asked_of)}
        return line.submit(kind, body, label, filed=filed)

    def host_names(self) -> dict[str, str]:
        """Each saved ComfyUI host's name by its id, asking none of them."""
        return self.comfy.host_names()

    def pipelines(self) -> PipelinesListed:
        """Every pipeline here that makes a picture, a clip or a track, what each needs a picture
        for, what its ComfyUI lacks to run it, and the one :meth:`fresh` chooses; and, where more
        than one ComfyUI host is saved, the hosts and which of them a pipeline runs on."""
        compat = self.comfy.compatibility(self.studio.folder)
        hosts: list[HostRow] = [
            {
                "id": host["id"],
                "name": host["name"],
                "in_use": host["in_use"],
                "answers": bool(host["health"]["ok"]),
            }
            for host in self.comfy.hosts(self.studio.folder)
        ]
        names = {host["id"]: host["name"] for host in hosts}
        rows: list[PipelineRow] = []
        listed = self._makers()
        for workflow in listed:
            ref = str(workflow["ref"])
            row: PipelineRow = {
                "ref": ref,
                "name": str(workflow["name"]),
                "makes": str(workflow["type"]),
                "needs": self._needs(workflow),
            }
            if workflow.get("needs"):
                row["slots"] = self._slots(workflow)
            if workflow.get("model"):
                row["model"] = str(workflow["model"])
            if workflow.get("host"):
                row["host"] = names[str(workflow["host"])]
            if compat["missing"].get(ref):
                row["missing"] = [str(node) for node in compat["missing"][ref]]
            if compat["unset"].get(ref):
                row["unset"] = [
                    f"{one['class_type']}.{one['input']}" for one in compat["unset"][ref]
                ]
            rows.append(row)
        answer: PipelinesListed = {"live": bool(compat["live"]), "pipelines": rows}
        chosen = self._chosen(listed)
        if chosen is not None:
            answer["chosen"] = str(chosen["ref"])
        if len(hosts) > 1:
            answer["hosts"] = hosts
        return answer

    def settings(self, asked: str) -> PipelineSettings:
        """What of one pipeline can be set, whether it works from words alone or not."""
        found = next((w for w in self._makers() if _is_named(w, asked)), None)
        if found is None:
            raise Missing("pipeline.missing", "no such pipeline: {ref}", ref=asked)
        graph, info = self._graph(found)
        settings = pipeline_settings.listed(graph, info, str(found["name"]))
        return {"ref": str(found["ref"]), "settings": settings}

    def _graph(
        self, workflow: Workflow, host: str | None = None
    ) -> tuple[pipeline_settings.Graph, dict[str, object] | None]:
        """A pipeline's graph, and the node info of the ComfyUI it runs on when that answers."""
        with self.comfy.on(host or cast("str | None", workflow.get("host"))):
            info = self.comfy.object_info()
        return load_pipeline(Path(str(workflow["path"]))), info

    def _makers(self) -> list[Workflow]:
        """The pipelines that make something to look at or listen to."""
        return [w for w in self.comfy.workflows(self.studio.folder) if w.get("type") in MAKES]

    def _needs(self, workflow: Workflow) -> list[str]:
        """What a pipeline cannot do without a picture for; a reference may be left out."""
        if not workflow.get("needs"):
            return []
        sources = self.studio.generate.sources(Path(str(workflow["path"])))
        return [str(source["label"]) for source in sources if source.get("role") != "reference"]

    def _slots(self, workflow: Workflow) -> list[PictureSlot]:
        """Every picture a pipeline takes, by its node, the ones it can do without among them."""
        sources = self.studio.generate.sources(Path(str(workflow["path"])))
        return [
            {
                "slot": str(source["node"]),
                "label": str(source["label"]),
                "optional": source.get("role") == "reference",
            }
            for source in sources
        ]

    def _length(self, workflow: Workflow, seconds: float | None) -> dict[str, object]:
        """The clip's length as the knobs of its pipeline's graph; one that has none is refused."""
        if seconds is None:
            return {}
        length = length_override(load_pipeline(Path(str(workflow["path"]))), seconds)
        if length is None or workflow["type"] != "video":
            raise Invalid(
                "render.no_length",
                "{pipeline} has no length to set; leave seconds out",
                pipeline=workflow["name"],
            )
        return {"overrides": length}

    def _chosen(self, listed: list[Workflow]) -> Workflow | None:
        """The open generate tab's pipeline when it works from words, else the first that makes a
        picture from words."""
        fits = [w for w in listed if not self._needs(w)]
        tab = self.studio.pipeline
        return next(
            (w for w in fits if tab in (w["ref"], w["name"])),
            next((w for w in fits if w["type"] == "image"), None),
        )

    def _from_words(self, asked: str | None) -> Workflow:
        """The pipeline a new prompt renders with; one named that needs a picture, or is not
        here, is refused."""
        listed = self._makers()
        if asked is None:
            chosen = self._chosen(listed)
            if chosen is None:
                raise Invalid(
                    "render.no_prompt_pipeline",
                    "no pipeline here renders from words alone; import one in game › pipelines",
                )
            return chosen
        found = next((w for w in listed if _is_named(w, asked)), None)
        if found is None:
            raise Missing(
                "render.pipeline_not_listed",
                "there is no pipeline {pipeline}; these render from words alone: {listed}",
                pipeline=asked,
                listed=", ".join(str(w["name"]) for w in listed if not self._needs(w)) or "none",
            )
        needs = self._needs(found)
        if needs:
            raise Invalid(
                "render.pipeline_needs_picture",
                "{pipeline} needs a picture ({needs}); to change one, use queue_render with "
                "way: edit",
                pipeline=found["name"],
                needs=", ".join(needs),
            )
        return found

    # ---- what the page would choose ----------------------------------------------------------

    def _pref(self, key: str, fallback: T, valid: tuple[T, ...]) -> T:
        """The project's choice, then the one every project shares, then ``fallback``; a value
        that is not one of ``valid`` (or not of the fallback's type) is passed over."""
        return self._remembered(lambda held: held.get(key), fallback, valid)

    def _remembered(
        self, read: Callable[[dict[str, object]], object], fallback: T, valid: tuple[T, ...]
    ) -> T:
        """What ``read`` finds in the project's choices, then in the shared ones, as ``_pref``."""
        for held in (self.studio.preferences.get(), self.shared.get()):
            value = read(held)
            if type(value) is type(fallback) and value in valid:
                return cast("T", value)
        return fallback

    def _side(self, ref: str, fallback: int) -> int:
        """The longest side sent the page keeps for a pipeline (``send_side``, by its ref)."""

        def read(held: dict[str, object]) -> object:
            sides = held.get("send_side")
            return cast("dict[str, object]", sides).get(ref) if isinstance(sides, dict) else None

        return self._remembered(read, fallback, SIDES)

    def _pipeline(self, asked: str | None) -> Workflow:
        """The pipeline an edit renders with: the one asked (by its ref or its name), else the one
        the edit dialogs remember, else the first that can edit (an image pipeline that takes a
        picture). One that makes a clip of a picture is taken only when it is asked by name."""
        workflows = self.comfy.workflows(self.studio.folder)
        edits = [w for w in workflows if w.get("type") == "image" and w.get("needs")]
        if asked:
            clips = [w for w in workflows if w.get("type") == "video" and w.get("needs")]
            return _asked_pipeline(asked, workflows, edits, clips)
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
        """The picture's own seed and its name; a clip, a track or an animation is refused (a sheet is
        a picture, edited whole, as the page edits one)."""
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
        side = self._side(str(workflow["ref"]), QWEN_SIDE if qwen else 0)
        if side:
            knobs["max_side"] = side
        return knobs

    def _host(self, kind: str, body: Mapping[str, object], asked: str | None) -> Filed:
        """Where a render goes, as the line files it: the saved ComfyUI host ``asked`` for (by its
        name or its id), else the one its pipeline runs on, else the one in use (nothing said).

        It is asked before anything is put in line, which it could only fail; one that does not
        answer is refused with ComfyUI's own reason (not set up, down, a key refused)."""
        host = self.comfy.host_called(asked) if asked else self.studio.renders.host_of(kind, body)
        with self.comfy.on(host):
            health = self.comfy.health()
        if not health["ok"]:
            raise Conflict(
                "render.comfy_down",
                "ComfyUI is not answering, so nothing was put in line: {why}",
                why=health["error"]["message"],
            )
        return {"host": host} if host else {}


def _is_named(workflow: Workflow, asked: str) -> bool:
    """Whether ``asked`` is the pipeline's ref or its name, any case, with or without ``.json``."""
    said = asked.strip().casefold()
    name = str(workflow["name"]).casefold()
    return said == str(workflow["ref"]).casefold() or (
        said.removesuffix(".json") == name.removesuffix(".json")
    )


def _asked_pipeline(
    asked: str, workflows: list[Workflow], edits: list[Workflow], clips: list[Workflow]
) -> Workflow:
    """The pipeline named by its ref (``project:img2img.json``) or its name, any case, with or
    without ``.json``; one that takes no picture is refused."""
    found = next((w for w in (*edits, *clips) if _is_named(w, asked)), None)
    if found is not None:
        return found
    if any(_is_named(w, asked) for w in workflows):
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
