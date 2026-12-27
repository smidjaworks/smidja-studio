"""The generate stage: render the prompts through ComfyUI.

It drives the ``comfy-batch`` library with whatever client the caller hands
it, rendering into ``<folder>/renders/`` and holding the produced images so
the gallery can show and cull them. Each image gets an id the page addresses.
A render may be a video clip or an audio track rather than a picture (``media``);
those are held and shown the same way, but :meth:`GenerateStage.picture` refuses
them wherever a picture is needed.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import TypedDict, cast

from comfy_batch import (
    ComfyClient,
    Unreachable,
    auto_map,
    drop_nodes,
    find_source_images,
    media_of,
    other_params,
    param_fields,
    run_batch,
)
from comfy_batch.params import Param
from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import JsonFile

from ... import lineage, prompt_outputs
from ... import media as media_kinds
from ...busy import Busy
from ...projectdir import project_file
from ...services import tag_service
from ...services.catalog_database import CatalogDatabase, for_project
from ...services.comfy_service import comfy_failure
from ...services.file_facts import file_facts
from ...services.library_keeper import write_whole
from ...services.pipeline_takes import load_pipeline, mapped
from ...services.references import is_ref, origin_of, ref_name, resolve_reference
from ...sources import norm_file
from ...stored_paths import from_stored, to_stored
from .filed_renders import FiledRenders
from .made_with import MadeWith
from .sent_size import shrunk_png
from .sweep import SweepCell
from .tabs import MAIN

_log = logging.getLogger(__name__)

# The index keeps the newest this many renders, since it is written whole at each one. It is no
# limit on a game's renders: an older one is read from its assets row (``filed_renders``).
MAX_IMAGES = 500


# How a render that is not a picture is named when it is refused as one.


def _is_entry(entry) -> bool:
    return isinstance(entry, dict) and bool(entry.get("id")) and bool(entry.get("file"))


# The sampler widgets worth showing beside an image, by the key the page reads.
_SHOWN_WIDGETS = {
    "steps": "steps",
    "cfg": "cfg",
    "sampler_name": "sampler",
    "scheduler": "scheduler",
    "denoise": "denoise",
}


def _batch_params(
    graph: dict,
    node_map_overrides: dict[str, str] | None,
    overrides: dict | None,
    workflow_name: str,
    size: tuple[int, int] | None,
) -> dict:
    """What every image in a batch was rendered with.

    The workflow's own values, with the batch's overrides laid over them. Anything
    the workflow does not expose stays ``None`` rather than being guessed, the size
    asked of a workflow that has none to set included.
    """
    params: dict = {
        "workflow": workflow_name,
        "negative": None,
        "width": size[0] if size else None,
        "height": size[1] if size else None,
        **dict.fromkeys(_SHOWN_WIDGETS.values()),
    }
    try:
        node_map = auto_map(graph, node_map_overrides)
        fields = param_fields(graph, node_map)
    except Exception:  # noqa: BLE001 -- a workflow we can't read just shows less
        return params
    if node_map.latent is None:
        params["width"] = params["height"] = None
    for field in fields:
        value = (overrides or {}).get(field["node"], {}).get(field["widget"], field["value"])
        if field["label"] == "negative":
            params["negative"] = value
        elif field["widget"] in _SHOWN_WIDGETS:
            params[_SHOWN_WIDGETS[field["widget"]]] = value
    return params


def source_ids(chosen: dict | None, count: int) -> list[dict[str, str]]:
    """Which held render each of ``count`` prompts starts from, by ``LoadImage`` node.

    The ids behind what :meth:`GenerateStage.use_sources` uploads (one image for every
    prompt, or a list with one per prompt), so each render can say what it was made from.
    """
    per_prompt: list[dict[str, str]] = [{} for _ in range(count)]
    for node, pick in (chosen or {}).items():
        ids = [pick] * count if isinstance(pick, str) else list(pick)
        for index in range(min(count, len(ids))):
            per_prompt[index][node] = ids[index]
    return per_prompt


def _seconds_between(start: str | None, end: str | None) -> float | None:
    """Seconds from one ISO timestamp to another, or ``None`` if either is missing."""
    if not start or not end:
        return None
    try:
        return round(
            (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds(), 1
        )
    except ValueError:
        return None


def without_unfilled_references(graph: dict, prompt_overrides: list[dict] | None) -> dict:
    """``graph`` without the reference pictures :meth:`GenerateStage.use_sources` left unfilled.

    A ``"reference"`` source (a later picture of an encoder that takes several, see comfy-batch's
    ``find_source_images``) is optional: when no prompt points it at a picture, its ``LoadImage``
    and every wire from it are taken out, so the render uses only the pictures it was given
    instead of the file the workflow was saved with.
    """
    if not prompt_overrides:
        return graph
    filled = {node for entry in prompt_overrides for node in (entry or {})}
    try:
        unfilled = [
            s["node"]
            for s in find_source_images(graph)
            if s.get("role") == "reference" and s["node"] not in filled
        ]
    except Exception:  # noqa: BLE001 -- a graph we can't read is rendered as it is
        return graph
    return drop_nodes(graph, unfilled) if unfilled else graph


def _source_roles(graph: dict) -> dict[str, str]:
    """What each ``LoadImage`` node of a workflow is for, by its title ("start frame")."""
    try:
        return {source["node"]: source["label"] for source in find_source_images(graph)}
    except Exception:  # noqa: BLE001 -- a graph we can't read names its sources plainly
        return {}


# How often a render with only held prompts left asks again whether one was released.
HOLD_POLL_S = 0.2


def _next_to_run(todo: list, gate) -> tuple[int, str]:
    """Where in ``todo`` to go on, and the gate's verdict for it ("go", "skip" or "stop").

    A held entry is passed over for the next; with every one left held this waits and asks
    again, so a resume or a stop is seen within a fraction of a second.
    """
    while True:
        for position, entry in enumerate(todo):
            verdict = gate(entry)
            if verdict != "hold":
                return position, verdict
        time.sleep(HOLD_POLL_S)


class RenderPage(TypedDict):
    """A page of a game's renders, oldest first: ``next`` is the older page's offset."""

    count: int
    total: int
    next: int | None
    images: list[dict[str, object]]
    last_run: dict[str, object] | None


class GenerateStage:
    """One project's rendered images, and where they came from."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.renders_dir = self.folder / "renders"
        self.index_file = project_file(self.folder, "images")
        self.index_path = self.index_file.path
        # Every entry the index holds, files relative to the project. ``images`` is
        # the subset whose file still exists, with absolute paths for the routes.
        self._index: list[dict] = [e for e in self.index_file.read() if _is_entry(e)]
        # A render's tags live on its assets row (``retag``); a hold's that could not be written
        # wait here until the row takes them, once (``TagService.renders``).
        self._unseeded: dict[str, list[str]] = {}
        self.images: list[dict] = self._restore()
        self._skipped: list[str] = []
        # Every render with an assets row, those out of the index among them.
        self._filed = FiledRenders(self.folder, self._catalog)
        # Each generate tab's newest render outcome, so the page can show it after the person
        # has been elsewhere while it ran. Kept in memory: a restart forgets it.
        self._last_runs: dict[str, dict | None] = {}
        self._lock = threading.Lock()  # the render thread appends while requests read
        self._rendering = threading.Lock()  # held for the length of one queue()
        # Which generate tab a render is for, and where that tab keeps its recipe (tabs.py);
        # the Studio points both at its tabs. Alone, a stage is the one tab it always was.
        self.tab_of: Callable[[], str] = lambda: MAIN
        main_recipe = project_file(self.folder, "recipe")
        self.recipe_of: Callable[[], JsonFile] = lambda: main_recipe
        # The game's name as its assets rows say it; the registry points it at the game's label.
        self.label_of: Callable[[], str] = lambda: self.folder.name

    @property
    def _last_run(self) -> dict | None:
        return self._last_runs.get(self.tab_of())

    @_last_run.setter
    def _last_run(self, value: dict | None) -> None:
        self._last_runs[self.tab_of()] = value

    @property
    def recipe_file(self) -> JsonFile:
        return self.recipe_of()

    @property
    def recipe_path(self) -> Path:
        return self.recipe_of().path

    @property
    def recipe(self) -> dict | None:
        """How the project was last rendered (workflow, size, overrides, sources).

        Saved with every render so a later one that starts elsewhere -- "more like
        this" from the gallery -- renders the same way without the Generate stage's
        settings being in hand. None before the first render of a project.
        """
        data = self.recipe_file.read()
        return data if data.get("workflow") else None

    def save_recipe(self, recipe: dict) -> None:
        self.recipe_file.write(recipe)

    @property
    def count(self) -> int:
        with self._lock:
            return len(self.images)

    @property
    def running(self) -> bool:
        return self._rendering.locked()

    def last_sweep(self) -> SweepCell | None:
        """The sweep cell the last run was, so a retry of what failed in it stays in the cell."""
        return (self._last_run or {}).get("sweep")

    @property
    def failed_count(self) -> int:
        """Images of the last run that failed and have not been retried into existence."""
        return len((self._last_run or {}).get("failed", []))

    def snapshot(self) -> list[dict]:
        """The newest renders (``MAX_IMAGES``), oldest first, as a list safe to iterate while a
        render runs. All of them, a page at a time: ``page``."""
        with self._lock:
            return list(self.images)

    def params(self, workflow_path: Path, object_info: dict | None = None) -> list[dict]:
        """The workflow's overridable render fields, for the page to prefill.

        ``object_info`` is ComfyUI's node introspection when a server was
        reachable, so enum fields (sampler, scheduler) carry the install's real
        choices; without it they fall back to free text.
        """
        graph = load_pipeline(workflow_path)
        node_map = mapped(graph, workflow_path.name)
        return list(map(dict, param_fields(graph, node_map, object_info)))

    def more_params(
        self, workflow_path: Path, object_info: dict[str, object] | None = None
    ) -> list[Param]:
        """Every other value of the workflow that can be set: what its author put forward
        first, then the rest node by node. What a render sets itself is left out."""
        graph = load_pipeline(workflow_path)
        return other_params(graph, mapped(graph, workflow_path.name), object_info)

    def sources(self, workflow_path: Path) -> list[dict]:
        """The ``LoadImage`` nodes of a workflow: each wants a source image, but a ``"reference"``
        (``role``) may be left out (:func:`without_unfilled_references`)."""
        return find_source_images(load_pipeline(workflow_path))

    def use_sources(
        self,
        client: ComfyClient,
        workflow_path: Path,
        chosen: Mapping[str, str | Sequence[str]] | None,
        count: int,
        *,
        exact: bool = True,
        max_side: int | None = None,
    ) -> list[dict] | None:
        """Upload the chosen gallery images and say which node each prompt feeds.

        ``chosen`` maps a ``LoadImage`` node id to a held image id (the same image
        for every prompt) or to a list of them (one per prompt). Every such node in
        the workflow needs one, since rendering with the file it was saved with
        would only work by luck, except a ``"reference"``: left without one, the render
        takes it out of the graph (:func:`without_unfilled_references`). A node the
        workflow lacks is refused. A list has
        to cover ``count`` prompts (``exact``) or at least that many (a retry, whose
        prompts are some of the list). Returns one ``{node: {"image": name}}`` per
        prompt, or None when the workflow takes no source image. An image used by
        several prompts is uploaded once. ``max_side`` sends each one longer than that made
        smaller first (an edit's ``max_side``), under a name of its own (``-<side>``), so
        ComfyUI's file of the picture at its own size is never taken for it.
        """
        wanted = self.sources(workflow_path)
        chosen = chosen or {}
        unknown = sorted(set(chosen) - {w["node"] for w in wanted})
        if unknown:
            raise Invalid(
                "generate.unknown_source_node",
                "the workflow has no source image node {nodes}",
                nodes=", ".join(unknown),
            )
        # A reference picture is optional: the render takes its node out instead.
        missing = [
            w["label"] for w in wanted if w["node"] not in chosen and w.get("role") != "reference"
        ]
        if missing:
            raise Invalid(
                "generate.source_missing",
                "choose a source image for {labels}",
                labels=", ".join(missing),
            )
        if not wanted:
            return None
        uploaded: dict[str, str] = {}

        def upload(image_id: str) -> str:
            if image_id not in uploaded:
                file = self.source_file(image_id)
                name = f"asset-workbench-{image_id.replace(':', '-')}"
                shrunk = shrunk_png(file, max_side)
                uploaded[image_id] = (
                    client.upload_image(file.read_bytes(), f"{name}{file.suffix}")
                    if shrunk is None
                    else client.upload_image(shrunk, f"{name}-{max_side}.png")
                )
            return uploaded[image_id]

        per_prompt: list[dict] = [{} for _ in range(count)]
        for node, pick in chosen.items():
            ids = [pick] * count if isinstance(pick, str) else list(pick)
            label = next(w["label"] for w in wanted if w["node"] == node)
            if len(ids) < count or (exact and len(ids) != count):
                raise Invalid(
                    "generate.sources_short",
                    "choose a source image for each prompt of {label} "
                    "({chosen} chosen, {count} prompts)",
                    label=label,
                    chosen=len(ids),
                    count=count,
                )
            for index in range(count):
                per_prompt[index][node] = {"image": upload(ids[index])}
        return per_prompt

    def queue(
        self,
        client,
        *,
        workflow_path: Path,
        prompts: list[str],
        size: tuple[int, int] | None,
        seed: int,
        lyrics: list[str | None] | None = None,
        sent: list[str] | None = None,
        seed_strategy: str,
        seed_scope: str,
        images_per_prompt: int,
        node_map_overrides: dict[str, str] | None,
        overrides: dict | None = None,
        prompt_overrides: list[dict | None] | None = None,
        recipe: dict | None = None,
        source_renders: list[dict[str, str]] | None = None,
        made_with: list[MadeWith] | None = None,
        on_progress=None,
        on_event=None,
        should_stop=None,
        gate=None,
        sweep=None,
    ) -> dict:
        """Render every prompt and hold the images.

        ``source_renders`` is :func:`source_ids` for the sources the run was given: each
        image records the renders its prompt started from (see :meth:`_link`). ``made_with`` is
        what each prompt's images were asked with (``made_with.py``). ``lyrics`` is
        each prompt's words to sing (a music pipeline), and each track keeps the ones it sang.
        ``sent`` is each prompt as ComfyUI is given it, when that says more than the prompt (the
        background asked for); an image keeps the prompt itself.

        Each image is held, and given its id, the moment it is saved -- so the page
        can show it while the rest are still rendering, and a failure part-way
        leaves the finished ones in place. A generation that fails is reported
        under ``failed`` and the rest carry on. ``recipe``, if given, is how this run is
        rendered and is saved as the project's; it is saved here, once the render lock is
        held, so a request refused as busy cannot overwrite the running render's recipe.
        ``gate`` is comfy-batch's: asked per prompt before each image, to pause, hold a
        prompt, skip one or stop.
        """
        if not self._rendering.acquire(blocking=False):
            raise Busy("a render is already running for this project; wait for it or stop it")
        try:
            if recipe is not None:
                self.save_recipe(recipe)
            return self._queue(
                client,
                workflow_path,
                prompts,
                size,
                seed,
                seed_strategy,
                seed_scope,
                images_per_prompt,
                node_map_overrides,
                overrides,
                prompt_overrides,
                source_renders,
                on_progress,
                on_event,
                should_stop,
                gate,
                sweep,
                lyrics,
                made_with,
                sent,
            )
        finally:
            self._rendering.release()

    def _queue(
        self,
        client,
        workflow_path,
        prompts,
        size,
        seed,
        seed_strategy,
        seed_scope,
        images_per_prompt,
        node_map_overrides,
        overrides,
        prompt_overrides,
        source_renders,
        on_progress,
        on_event,
        should_stop,
        gate,
        sweep,
        lyrics=None,
        made_with: list[MadeWith] | None = None,
        sent: list[str] | None = None,
    ) -> dict:
        # Forget the last outcome first: a run that dies before finishing must not
        # leave the page (and retry) showing the previous run's failures.
        self._last_run = None
        graph, batch_params, roles = _render_setup(
            workflow_path, prompt_overrides, node_map_overrides, overrides, size, sweep
        )
        run_ids: list[str] = []

        def hold(event: dict) -> None:
            if event["event"] == "done":
                ids = [
                    self._hold(
                        {**image, "prompt": prompts[image["prompt_index"]]},
                        batch_params,
                        _made_from(source_renders, roles, image.get("prompt_index")),
                        {"made_with": made_with[image["prompt_index"]]} if made_with else None,
                    )
                    for image in event["images"]
                ]
                run_ids.extend(ids)
                event = {**event, "image_ids": ids}
            if on_event is not None:
                on_event(event)

        manifest = run_batch(
            graph=graph,
            prompts=sent or prompts,
            lyrics=lyrics,
            node_map_overrides=node_map_overrides,
            overrides=overrides,
            prompt_overrides=prompt_overrides,
            client=client,
            base_seed=seed,
            seed_strategy=seed_strategy,
            seed_scope=seed_scope,
            images_per_prompt=images_per_prompt,
            size=size,
            output_dir=self._new_run_dir(),
            workflow_name=Path(workflow_path).name,
            on_progress=on_progress,
            on_event=hold,
            continue_on_error=True,
            should_stop=should_stop,
            gate=gate,
        )
        return self._finish_run(manifest, run_ids, prompts, lyrics, sweep)

    def _finish_run(self, manifest: dict, run_ids: list[str], prompts, lyrics, sweep) -> dict:
        """Keep the run's outcome (for the page and a retry) and answer it."""
        self._skipped = manifest["settings"].get("overrides_skipped", [])
        failures = _failures(manifest, prompts, lyrics)
        self._last_run = {
            "image_ids": list(run_ids),
            "failed": failures,
            "stopped": bool(manifest.get("stopped")),
            "unfinished": [],
            **({"sweep": sweep} if sweep else {}),
        }
        return {
            **self.payload(),
            "skipped": self._skipped,
            "failed": failures,
            "stopped": bool(manifest.get("stopped")),
            # Interrupted on purpose, and passed over because their prompt was stopped.
            "aborted": manifest.get("aborted", 0),
            "not_rendered": manifest.get("skipped", 0),
            # Just this run's images, so the activity log can point back at them.
            "run_image_ids": run_ids,
        }

    def retry(
        self,
        client,
        *,
        workflow_path: Path,
        items: list[dict],
        size: tuple[int, int] | None,
        node_map_overrides: dict[str, str] | None,
        overrides: dict | None = None,
        prompt_overrides: list[dict | None] | None = None,
        recipe: dict | None = None,
        source_renders: list[dict[str, str]] | None = None,
        on_progress=None,
        on_event=None,
        should_stop=None,
        gate=None,
        sweep=None,
        merge: bool = True,
    ) -> dict:
        """Render again the images that failed, each with the seed it failed on.

        An item may carry ``from_id``, the render it is more of ("more like this"); it is
        recorded as what the new image was made from, beside its prompt's ``source_renders``.

        ``items`` are ``{"prompt_index", "image_index", "prompt", "seed"}``. Every
        one is its own one-image batch so a failure stays with its tile; the held
        image keeps the prompt index it had in the original run, which is what the
        page groups by. ``recipe`` is merged into the saved one, so a partial render keeps the
        settings it did not touch (images per prompt, which only a full render states); like
        ``queue`` it is saved under the render lock.

        An item may also carry ``slot``, which entry of ``prompt_overrides`` (and of
        ``source_renders``) it takes when it is not its prompt's (an edit, held under no
        prompt), ``sent``, the prompt as ComfyUI is given it, and ``hold``, fields put on the held image. ``merge`` False keeps the
        images out of the last run, for renders that are not a run of the prompts.
        """
        if not self._rendering.acquire(blocking=False):
            raise Busy("a render is already running for this project; wait for it or stop it")
        try:
            if recipe is not None:
                self.save_recipe({**(self.recipe or {}), **recipe})
            return self._retry(
                client,
                workflow_path,
                items,
                size,
                node_map_overrides,
                overrides,
                prompt_overrides,
                source_renders,
                on_progress,
                on_event,
                should_stop,
                gate,
                sweep,
                merge,
            )
        finally:
            self._rendering.release()

    def _retry(
        self,
        client,
        workflow_path,
        items,
        size,
        node_map_overrides,
        overrides,
        prompt_overrides,
        source_renders,
        on_progress,
        on_event,
        should_stop,
        gate,
        sweep,
        merge=True,
    ) -> dict:
        run = _Retry(
            self,
            client,
            workflow_path,
            size,
            node_map_overrides,
            overrides,
            prompt_overrides,
            source_renders,
            on_event,
            should_stop,
            sweep,
        )
        # Each item is its own batch, so the gate is asked here, by the prompt the item belongs
        # to; a held prompt's items wait behind the others' as they do in one batch.
        todo = list(enumerate(items))
        stopped = False
        while todo:
            stop, picked = run.next_item(todo, gate)
            if stop:
                stopped = True
                break
            if picked is None:
                break
            run.render(*picked)
            if on_progress is not None:
                on_progress(len(run.outcomes), len(items))
        # A stop asked for during the last image is still a stop.
        stopped = stopped or (should_stop is not None and should_stop())
        if merge:
            self._merge_retry(run.run_ids, run.outcomes, stopped)
        return {
            **self.payload(),
            "retried": run.outcomes,
            "stopped": stopped,
            "aborted": run.aborted,
            "not_rendered": run.passed_over,
            "run_image_ids": run.run_ids,
        }

    def asked_item(self, prompt_index: int, image_index: int) -> dict[str, str | None] | None:
        """``{prompt, lyrics}`` an image of the last run that failed, or that a stop left unmade,
        was asked with."""
        last = self._last_run or {}
        for row in (*last.get("failed", []), *last.get("unfinished", [])):
            here = row["prompt_index"] == prompt_index and row["image_index"] == image_index
            if here and row.get("prompt"):
                return {"prompt": row["prompt"], "lyrics": row.get("lyrics")}
        return None

    def _merge_retry(
        self, run_ids: list[str], outcomes: list[dict], stopped_now: bool = False
    ) -> None:
        """Fold a retry into the last run: successes join it and leave the failed
        list, a second failure keeps its tile with the newer error."""
        last = self._last_run or {"image_ids": [], "failed": [], "stopped": False}
        failed = []
        for f in last["failed"]:
            hit = next(
                (
                    o
                    for o in outcomes
                    if o["prompt_index"] == f["prompt_index"]
                    and o["image_index"] == f["image_index"]
                ),
                None,
            )
            if hit is None:
                failed.append(f)
            elif not hit["image_id"]:
                failed.append({**f, "error": hit["error"] or f["error"]})
        # An image a stop left unmade is made now, or stays on the list to make.
        made = {(o["prompt_index"], o["image_index"]) for o in outcomes if o["image_id"]}
        unfinished = [
            u
            for u in last.get("unfinished", [])
            if (u["prompt_index"], u["image_index"]) not in made
        ]
        # A stopped run whose unmade images have all been made since is a whole run again.
        stopped = last.get("stopped", False) and (bool(unfinished) or stopped_now)
        self._last_run = {
            **last,
            "image_ids": [*last["image_ids"], *run_ids],
            "failed": failed,
            "unfinished": unfinished,
            "stopped": stopped,
        }

    def carry_on_run(self, image_ids: list[str]) -> None:
        """A run a restart cut off goes on: the images it had made lead the last run again
        (the last run is kept in memory, so the restart forgot them). Left alone when the tab
        has rendered something else since."""
        if self._last_run is not None:
            return
        held = {image["id"] for image in self.snapshot()}
        self._last_run = {
            "image_ids": [image_id for image_id in image_ids if image_id in held],
            "failed": [],
            "stopped": False,
            "unfinished": [],
        }

    def note_job(self, job_id: str) -> dict | None:
        """The render line's job that made the last run, or a part of it (a retry folds in):
        the page reviews the run by its jobs (``job:`` in the assets' search). Answers the last
        run as it is now."""
        if self._last_run is None:
            return None
        jobs = list(self._last_run.get("jobs") or [])
        if job_id not in jobs:
            self._last_run = {**self._last_run, "jobs": [*jobs, job_id]}
        return self._last_run

    def note_unfinished(self, items: list[dict]) -> None:
        """The images the last run was stopped before making (interrupted, or never sent),
        each with its seed and its words, so they can be rendered as they would have been."""
        if self._last_run is None:
            return
        self._last_run = {
            **self._last_run,
            "unfinished": [
                {
                    "prompt_index": i["prompt_index"],
                    "image_index": i["image_index"],
                    "seed": i.get("seed"),
                    "aborted": i.get("status") == "aborted",
                    **{key: i[key] for key in ("prompt", "lyrics") if i.get(key)},
                }
                for i in items
                if i.get("status") in ("queued", "aborted", "skipped") and i.get("seed") is not None
            ],
        }

    def _new_run_dir(self) -> Path:
        """A fresh ``renders/run-<time>/`` folder, since comfy-batch reuses file names
        every run and would overwrite the last run's images."""
        base = self.renders_dir / datetime.now().strftime("run-%Y%m%d-%H%M%S")
        path, n = base, 1
        while path.exists():
            n += 1
            path = base.with_name(f"{base.name}-{n}")
        return path

    def _hold(
        self,
        image: dict,
        batch_params: dict | None = None,
        made_from: list[tuple[str, str]] | None = None,
        extra: dict | None = None,
    ) -> str:
        """Hold one saved image and give it its id.

        ``made_from`` is ``[(render id, role)]``: the held renders this one was made from
        (a start frame, an init image, the render it is more of). They are linked in the
        history, and the entry carries the link as its ``origin``. ``extra`` is put on the
        entry as it is (an edit's ``edit``, its ``label``), but its ``made_with``, which goes in
        the params so a kept copy carries it.
        """
        params = dict(batch_params or {})
        # The requested size is None unless overridden; keep the batch's value then.
        if image.get("width") and image.get("height"):
            params["width"], params["height"] = image["width"], image["height"]
        # What the file is on disk: its size, and a picture's width and height when the
        # workflow's were wired rather than typed in (most are), so the viewer always has one.
        facts = file_facts(image.get("saved_as", ""))
        if facts.get("width") and not (params.get("width") and params.get("height")):
            params["width"], params["height"] = facts["width"], facts["height"]
        params["render_seconds"] = _seconds_between(
            image.get("queued_at"), image.get("completed_at")
        )
        extra = dict(extra or {})
        if made_with := extra.pop("made_with", None):
            params["made_with"] = made_with
        typed = extra.pop("tags", None)
        tags = tag_service.words(typed)
        # An edit's: the picture it was made from (a render, ``ref:<name>``; None for a frame
        # made from no render), whose tags its result carries before the edit's own words.
        edited = "tags_from" in extra
        tags_from = extra.pop("tags_from", None)
        entry = {
            "id": uuid.uuid4().hex[:8],
            "prompt_index": image.get("prompt_index"),
            "prompt": image.get("prompt", ""),
            **({"lyrics": image["lyrics"]} if image.get("lyrics") else {}),
            "seed": image.get("seed"),
            "file": image.get("saved_as", ""),
            **({"file_size": facts["file_size"]} if facts else {}),
            "media": image.get("media") or media_of(image.get("saved_as", "")),
            "params": params,
            "starred": False,
            # The generate tab it was rendered in, for the gallery to tell the tabs apart.
            "tab": self.tab_of(),
            **extra,
        }
        if made_from:
            origin = self._link(entry, made_from)
            if origin is not None:
                entry["origin"] = origin
        with self._lock:
            self.images.append(entry)
            self._index.append({**entry, "file": self._relative(entry["file"])})
            # Older entries drop out of the index; their files and assets rows stay.
            del self._index[:-MAX_IMAGES]
            del self.images[:-MAX_IMAGES]
            self.index_file.write(self._index)
        if edited:
            self._file_edit(entry, [str(t) for t in typed or ()], tags_from)
        else:
            self._file_rows([entry], {entry["id"]: tags} if tags else None)
        return entry["id"]

    def add_picture(self, file: Path, label: str) -> dict:
        """Hold a picture that was not rendered here (a start frame from disk) as an image of
        the gallery. It is copied under ``renders/imported/`` by its name, which for a kept
        reference is its content, so the same picture is held once. It has no seed, prompt or
        run; ``label`` (the file's own name) captions it instead."""
        target = self.renders_dir / "imported" / Path(file).name
        for image in self.snapshot():
            if Path(image["file"]) == target:
                return image
        older = self._filed.at(target)
        if older is not None:
            return older
        write_whole(Path(file), target)
        facts = file_facts(target)
        entry = {
            "id": uuid.uuid4().hex[:8],
            "prompt_index": None,
            "prompt": "",
            "seed": None,
            "file": str(target),
            **({"file_size": facts["file_size"]} if facts else {}),
            "media": "image",
            "params": {k: facts[k] for k in ("width", "height") if k in facts},
            "starred": False,
            "label": label,
            "imported": True,
        }
        with self._lock:
            self.images.append(entry)
            self._index.append({**entry, "file": self._relative(entry["file"])})
            del self._index[:-MAX_IMAGES]
            del self.images[:-MAX_IMAGES]
            self.index_file.write(self._index)
        self._file_rows([entry])
        return entry

    def fill_sizes(self, limit: int, tried: set[str]) -> int:
        """One batch of ``SizeBackfill`` (``services/file_facts.py``): record the file size of up
        to ``limit`` held renders from before it was recorded, and a picture's width and height
        where its params have none. One it cannot measure is added to ``tried``. How many it
        looked at; 0 when none is left."""
        with self._lock:
            todo = [
                (image["id"], image["file"])
                for image in self.images
                if "file_size" not in image and image["id"] not in tried
            ][:limit]
        found = {}
        for image_id, file in todo:
            facts = file_facts(file)
            if facts:
                found[image_id] = facts
            else:
                tried.add(image_id)
        if found:
            with self._lock:
                for entry in [*self.images, *self._index]:
                    facts = found.get(entry.get("id"))
                    if facts is None:
                        continue
                    entry["file_size"] = facts["file_size"]
                    params = entry.get("params")
                    if facts.get("width") and isinstance(params, dict) and not params.get("width"):
                        entry["params"] = {
                            **params,
                            "width": facts["width"],
                            "height": facts["height"],
                        }
                self.index_file.write(self._index)
        return len(todo)

    def history_node(self, image: dict) -> dict:
        """A held render as the history names and shows it (see `lineage.node`)."""
        return lineage.node(
            lineage.ref("render", self.folder, image["id"]),
            file=image.get("file"),
            prompt=image.get("prompt"),
            seed=image.get("seed"),
            workflow=(image.get("params") or {}).get("workflow"),
            media=image.get("media"),
        )

    def _held_node(self, render_id: str) -> dict[str, object] | None:
        try:
            return self.history_node(self.image(render_id))
        except KeyError:
            return None  # deleted since it was chosen; the new render still stands

    def _parent(self, source_id: str) -> dict[str, object] | None:
        """What a source a render was made from is in the history: a held render; for a kept
        copy (``ref:<name>``) of a library picture, the render it was kept from while this
        project holds it, else the library entry. None for a file from disk."""
        if not is_ref(source_id):
            return self._held_node(source_id)
        origin = origin_of(self.folder, ref_name(source_id))
        if origin is None:
            return None
        render_id, project = origin.get("render_id"), origin.get("project_path")
        if render_id and project and Path(project).resolve() == Path(self.folder).resolve():
            held = self._held_node(render_id)
            if held is not None:
                return held
        file: str | Path | None = origin.get("file")
        if not file or not Path(file).is_file():
            try:
                file = self.source_file(source_id)  # the copy: the same picture
            except KeyError:
                file = None
        return lineage.node(
            lineage.ref("library", None, origin["library_id"]),
            file=file,
            label=origin.get("label"),
            prompt=origin.get("prompt"),
            seed=origin.get("seed"),
            workflow=origin.get("workflow"),
            media=origin.get("media"),
        )

    def _link(self, entry: dict, made_from: list[tuple[str, str]]) -> dict | None:
        parents = []
        for source_id, role in made_from:
            parent = self._parent(source_id)
            if parent is not None:
                parents.append({**parent, "role": role})
        if not parents:
            return None
        op = "more" if all(role == "more like" for _, role in made_from) else "render"
        return lineage.link(self.folder, self.history_node(entry), parents, op=op)

    def _relative(self, file: str) -> str:
        """A file path as the index stores it: relative to the project when inside it, else
        absolute with forward slashes (``stored_paths``)."""
        return to_stored(file, self.folder)

    def _restore(self) -> list[dict]:
        """The indexed images whose file is still there, with absolute paths."""
        restored = []
        for entry in self._index:
            # A path kept on another system (``C:/...`` read on Linux) is that path, missing here.
            path = from_stored(entry["file"], self.folder)
            if path.is_file():
                # Entries from before marks existed read as unmarked, and ones from
                # before clips and tracks were collected say what they are by their name.
                restored.append(
                    {
                        **entry,
                        "starred": bool(entry.get("starred", False)),
                        "file": str(path),
                        "media": entry.get("media") or media_of(path.name),
                    }
                )
        return restored[-MAX_IMAGES:]

    def image(self, image_id: str) -> dict:
        """The render ``image_id``, however old; ``render.missing`` for one the game has not."""
        return self._held([image_id])[0]

    def found(self, image_ids: Sequence[str]) -> list[dict[str, object]]:
        """Those of ``image_ids`` the game has, each once, in the order asked."""
        held = {image["id"]: image for image in self.snapshot()}
        held.update(self._filed.get([i for i in dict.fromkeys(image_ids) if i not in held]))
        return [held[i] for i in dict.fromkeys(image_ids) if i in held]

    def held_ids(self) -> set[str]:
        """The id of every render of the game."""
        return {image["id"] for image in self.snapshot()} | self._filed.ids()

    def every(self) -> list[dict[str, object]]:
        """Every render of the game, oldest first."""
        newest = self.snapshot()
        older = self._filed.page({image["id"] for image in newest})
        return [*reversed(older), *newest]

    def page(self, limit: int, offset: int = 0) -> tuple[list[dict[str, object]], int, int | None]:
        """``limit`` renders, skipping the newest ``offset``: ``(the renders, oldest first; how
        many the game has; the next page's offset, None when this is the last)``."""
        newest = self.snapshot()
        end = max(0, len(newest) - offset)
        images: list[dict[str, object]] = newest[max(0, end - limit) : end]
        skip = {image["id"] for image in newest}
        total = len(skip | self._filed.ids())
        room = limit - len(images)
        if room > 0:
            older = self._filed.page(skip, limit=room, offset=max(0, offset - len(newest)))
            images = [*reversed(older), *images]
        after = offset + limit
        return images, total, after if after < total else None

    def is_own_file(self, image: Mapping[str, object]) -> bool:
        """Whether the render's file is its own, not the library's copy of it: any in the index,
        an older one while its row points into ``renders/``."""
        if any(held["id"] == image["id"] for held in self.snapshot()):
            return True
        return Path(str(image["file"])).resolve().is_relative_to(self.renders_dir.resolve())

    def source_file(self, image_id: str) -> Path:
        """The file behind a source id: a held picture, or ``ref:<name>`` for a character's
        reference copied into the project's ``references/`` folder."""
        if is_ref(image_id):
            return resolve_reference(self.folder, ref_name(image_id))
        return Path(self.picture(image_id, "a source image has to be a picture")["file"])

    def picture(self, image_id: str, why: str) -> dict:
        """The held render ``image_id`` when it is a picture; a clip or a track is refused
        with ``why`` (what needed the picture), since it cannot be used as one."""
        image = self.image(image_id)
        media = image.get("media") or media_of(image["file"])
        if media != "image":
            raise Invalid(
                "render.not_a_picture",
                "that render is {media}, not a picture; {why}",
                media=media_kinds.of(media).words,
                why=why,
            )
        return image

    def clip(self, image_id: str, why: str) -> dict:
        """The held render ``image_id`` when it is a video clip; a picture or a track is
        refused with ``why`` (what needed the clip)."""
        image = self.image(image_id)
        media = image.get("media") or media_of(image["file"])
        if media != "video":
            raise Invalid(
                "render.not_a_clip",
                "that render is {media}, not a video clip; {why}",
                media=media_kinds.of(media).words,
                why=why,
            )
        return image

    # ---- marks: the star here, the tags on the render's assets row ---------------------------

    def _catalog(self) -> CatalogDatabase:
        return for_project(self.folder)

    def _held(self, image_ids: list[str]) -> list[dict[str, object]]:
        """The renders ``image_ids``, each once; an unknown one is refused before anything."""
        found = self.found(image_ids)
        have = {image["id"] for image in found}
        missing = [i for i in image_ids if i not in have]
        if missing:
            raise Missing("render.missing", "no render {id} in this project", id=missing[0])
        return found

    def unseeded(self) -> dict[str, list[str]]:
        """``{render id: tags}`` a hold could not write that no row has taken yet."""
        with self._lock:
            return dict(self._unseeded)

    def seeded(self, render_ids: list[str]) -> None:
        """The rows of ``render_ids`` took their old tags: forget them, here and on disk."""
        with self._lock:
            gone = [i for i in render_ids if self._unseeded.pop(i, None) is not None]
            if gone:
                self.index_file.write(self._index)

    def _seed_of(self, images: Sequence[Mapping[str, object]]) -> dict[str, list[str]]:
        """The old tags waiting for ``images``' rows (none for any other render, so a render held
        meanwhile is not counted as seeded)."""
        ids = {str(image["id"]) for image in images}
        return {i: tags for i, tags in self.unseeded().items() if i in ids}

    def _file_rows(
        self, images: list[dict[str, object]], tags: dict[str, list[str]] | None = None
    ) -> None:
        """Give each of ``images`` its assets row now, carrying ``tags`` (``{render id: tags}``:
        an edit's), so its tags have somewhere to live. A catalog that cannot be written to now
        leaves it to the assets' next sync, which then puts ``tags`` on."""
        seed = self._seed_of(images)
        try:
            with self._catalog().writing() as session:
                tag_service.TagService(session).renders(
                    images, folder=self.folder, label=self.label_of(), seed={**seed, **(tags or {})}
                )
        except Exception:  # noqa: BLE001 -- the render is held; the assets' sync files its row
            ids = [image["id"] for image in images]
            _log.warning("the rows of renders %s wait for the next sync", ids, exc_info=True)
            with self._lock:
                self._unseeded.update(tags or {})
            return
        self.seeded(list(seed))

    def _file_edit(self, entry: dict[str, object], words: list[str], made_from: object) -> None:
        """An edit's result given its assets row now, carrying the tags of what it was made from
        (``made_from``) by hand or by a rule, then the edit's ``words`` as the app's
        (``TagService.inherit``): the server decides, so an edit, a variant, a rotation or moves
        never drops the tags of its picture. A catalog that cannot be written to now leaves the
        words to the assets' next sync."""
        render_id = str(entry["id"])
        try:
            with self._catalog().writing() as session:
                tags = tag_service.TagService(session)
                row = tags.renders([entry], folder=self.folder, label=self.label_of())[render_id]
                source = self._tags_source(tags, made_from)
                written = tags.inherit(row, source, words)
        except Exception:  # noqa: BLE001 -- the render is held; the assets' sync files its row
            _log.warning("the row of edit %s waits for the next sync", render_id, exc_info=True)
            with self._lock:
                self._unseeded[render_id] = tag_service.words(words)
            return
        if written.cut:
            _log.info("edit %s carries %s; left off: %s", render_id, written.tags, written.cut)

    def _tags_source(
        self, tags: tag_service.TagService, made_from: object
    ) -> tag_service.Owner | None:
        """Where an edit's picture keeps its tags: a held render's assets row (made now if it
        has none), a library picture's own entry for a kept ``ref:`` copy of one, or None (a file
        from disk, a render gone)."""
        if not isinstance(made_from, str) or not made_from:
            return None
        if is_ref(made_from):
            origin = origin_of(self.folder, ref_name(made_from))
            return None if origin is None else tag_service.Owner("library", origin["library_id"])
        try:
            image = self.image(made_from)
        except Missing:
            return tags.row_of(made_from, self.folder)  # out of the index, its row stays
        return tags.renders([image], folder=self.folder, label=self.label_of())[made_from]

    def retag(
        self,
        image_ids: list[str],
        *,
        tags: list[str] | None = None,
        add: list[str] | None = None,
        remove: list[str] | None = None,
        source: tag_service.Source = "hand",
        strict: bool = True,
    ) -> dict[str, tag_service.TagWrite]:
        """Tag renders on their assets rows (``TagService.tag``): replace their tags, or take some
        off and then put some on. ``strict`` refuses a tag too long, or too many for any of them,
        and nothing changes; otherwise what does not fit is cut and reported. ``{render id:
        what it carries now, what was added and what was cut}``."""
        images = self._held(image_ids)
        seed = self._seed_of(images)
        with self._catalog().writing() as session:
            tags_in = tag_service.TagService(session)
            rows = tags_in.renders(images, folder=self.folder, label=self.label_of(), seed=seed)
            owners = [rows[str(image["id"])] for image in images]
            written = tags_in.tag(
                owners, set=tags, add=add, remove=remove, source=source, strict=strict
            )
        self.seeded(list(seed))
        return {str(image["id"]): written[rows[str(image["id"])]] for image in images}

    def star(self, image_ids: list[str], starred: bool) -> None:
        """Star renders or take their star off, kept in images.json; an older one's on its row."""
        self._held(image_ids)
        wanted = set(image_ids)
        with self._lock:
            older = wanted - {row["id"] for row in self.images}
            for row in [*self.images, *self._index]:
                if row["id"] in wanted:
                    row["starred"] = starred
            if older != wanted:
                self.index_file.write(self._index)
        if older:
            self._filed.star(older, starred)

    def mark(
        self,
        image_ids: list[str],
        *,
        starred: bool | None = None,
        tags: list[str] | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
    ) -> list[dict[str, object]]:
        """Star and tag images as a person does (``marks.apply_marks``'s words): the star in
        images.json, the tags on each render's assets row (``retag``). Every id and tag is
        checked first, so a bad one changes nothing. The renders as ``with_tags`` answers them."""
        self._held(image_ids)
        if tags is not None or add_tags or remove_tags:
            self.retag(image_ids, tags=tags, add=add_tags, remove=remove_tags)
        if starred is not None:
            self.star(image_ids, bool(starred))
        return self.with_tags(self._held(image_ids))

    def tags_of(self, render_ids: list[str]) -> dict[str, list[str]]:
        """``{render id: tags}`` of held renders, read from their rows in one query (a hold's
        tags waiting for their row while it has not taken them)."""
        wanted = set(render_ids)
        found = {i: list(tags) for i, tags in self.unseeded().items() if i in wanted}
        with self._catalog().reading() as session:
            if session is None:
                return found
            carried = tag_service.TagService(session).render_tags(wanted, self.folder)
        return {**found, **carried}

    def with_tags(self, images: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
        """``images`` as the page reads them: each with the tags its row carries."""
        tags = self.tags_of([str(image["id"]) for image in images])
        return [{**image, "tags": tags.get(str(image["id"]), [])} for image in images]

    def delete(
        self, image_ids: list[str], *, keep_files: frozenset[str] = frozenset()
    ) -> list[str]:
        """Drop renders from the index, their rows from the assets (a kept one's stays, marked)
        and their files from disk.

        Every id is checked first, so a bad one deletes nothing. Returns the files
        that could not be deleted: their entries are gone all the same, since a
        file held open elsewhere must not leave a render that cannot be removed.
        ``keep_files`` are resolved paths that stay on disk because something else
        (a library entry saved with no library folder) is that very file; so does the library's
        copy an older render's row points at.
        """
        renders = self._held(image_ids)
        own = [str(image["file"]) for image in renders if self.is_own_file(image)]
        gone = set(image_ids)
        with self._lock:
            self.images = [image for image in self.images if image["id"] not in gone]
            self._index = [row for row in self._index if row["id"] not in gone]
            self.index_file.write(self._index)
        # Gone for good: no longer something a saved prompt made.
        prompt_outputs.forget(self.folder, gone)
        self._forget_rows(gone, own)
        left = []
        for file in own:
            if norm_file(file) in keep_files:
                continue
            try:
                Path(file).unlink(missing_ok=True)
            except OSError:
                left.append(file)
        return left

    def _forget_rows(self, gone: set[str], files: list[str]) -> None:
        """The assets rows of the deleted renders ``gone`` (their own ``files``) go now, or a render whose file could not be
        deleted would still be found by its row. A catalog that cannot be written to leaves them
        to the assets' next sync, which drops the rows of files that are gone."""
        try:
            self._filed.forget(gone, files)
        except Exception:  # noqa: BLE001 -- the renders are deleted; the assets' sync drops the rows
            _log.warning("the rows of deleted renders %s wait for the sync", gone, exc_info=True)

    def payload(self, limit: int = MAX_IMAGES, offset: int = 0) -> RenderPage:
        """A page of the renders (``page``) with their tags, and the last run."""
        found, total, after = self.page(limit, offset)
        images = self.with_tags(found)
        return {
            "count": len(images),
            "total": total,
            "next": after,
            "images": images,
            "last_run": self._last_run,
        }

    def coverage(self, prompts: list[str]) -> dict:
        """Where each prompt stands against the renders held: made, edited since, or never.

        Worked out from what each image says about itself (its prompt index and the
        text it was rendered from), so nothing extra is stored and a prompt that is
        edited, added or moved is noticed the same way. ``prompts`` are the
        non-blank prompts in order, the numbering a render uses.
        """
        by_index: dict[int, list[dict]] = {}
        tab = self.tab_of()
        for image in self.snapshot():
            # Each tab numbers its own prompts; an image from before tabs is the first tab's.
            if image.get("prompt_index") is not None and (image.get("tab") or MAIN) == tab:
                by_index.setdefault(image["prompt_index"], []).append(image)
        texts_made = {image["prompt"] for rows in by_index.values() for image in rows}
        rows = []
        for index, text in enumerate(prompts):
            held = by_index.get(index, [])
            current = [image for image in held if image["prompt"] == text]
            if current:
                state = "current"
            elif held:
                state = "edited"
            else:
                state = "never"
            rows.append(
                {
                    "index": index,
                    "text": text,
                    "state": state,
                    "count": len(current),
                    "earlier": len(held) - len(current),
                    "takes": [image["id"] for image in current[-4:]][::-1],
                    # An edited prompt whose old text now sits at another number was
                    # moved or reordered, which would change the order of a later set.
                    "moved": state != "current" and text in texts_made,
                }
            )
        return {
            "prompts": rows,
            "changed": sum(row["state"] == "edited" for row in rows),
            "never": sum(row["state"] == "never" for row in rows),
            "moved": any(row["moved"] for row in rows),
        }


class _Retry:
    """One retry under way: each item is its own one-image batch, and the job's items are
    numbered across the whole retry (``run_batch`` counts from 0 within its batch)."""

    def __init__(
        self,
        stage,
        client,
        workflow_path,
        size,
        node_map_overrides,
        overrides,
        prompt_overrides,
        source_renders,
        on_event,
        should_stop,
        sweep,
    ):
        self.stage = stage
        self.client = client
        self.workflow_name = Path(workflow_path).name
        self.graph, self.batch_params, self.roles = _render_setup(
            workflow_path, prompt_overrides, node_map_overrides, overrides, size, sweep
        )
        self.size = size
        self.node_map_overrides = node_map_overrides
        self.overrides = overrides
        self.prompt_overrides = prompt_overrides
        self.source_renders = source_renders
        self.on_event = on_event
        self.should_stop = should_stop
        self.run_ids: list[str] = []
        self.outcomes: list[dict] = []
        self.aborted = 0
        self.passed_over = 0

    def made_from(self, item: dict) -> list[tuple[str, str]]:
        """The renders the item was made from, each with the role it played."""
        links = _made_from(self.source_renders, self.roles, item.get("slot", item["prompt_index"]))
        if item.get("from_id"):
            links.append((item["from_id"], "more like"))
        return links

    def emit(self, event: dict, at: int) -> None:
        if self.on_event is not None:
            self.on_event({**event, "index": at})

    def next_item(self, todo: list, gate) -> tuple[bool, tuple[int, dict] | None]:
        """``(stop, (at, item))``: the next item to render, taken off ``todo``. Items whose prompt
        the gate skips are said and passed over; ``(True, None)`` when the run is to stop, and
        ``(False, None)`` when nothing is left."""
        while todo:
            if self.should_stop is not None and self.should_stop():
                return True, None
            if gate is None:
                return False, todo.pop(0)
            pick, verdict = _next_to_run(todo, lambda pair: gate(pair[1]["prompt_index"]))
            if verdict == "stop":
                return True, None
            at, item = todo.pop(pick)
            if verdict != "skip":
                return False, (at, item)
            self.passed_over += 1
            self.emit(
                {
                    "event": "skipped",
                    "seed": item["seed"],
                    "prompt_index": item["prompt_index"],
                    "image_index": item["image_index"],
                },
                at,
            )
        return False, None

    def render(self, at: int, item: dict) -> None:
        """Render one item as its own batch, and keep what it made or why it failed."""
        ids: list[str] = []
        interrupted: list[bool] = []
        error = None
        try:
            self._run_one(item, self._listener(at, item, ids, interrupted))
        except Unreachable:
            # ComfyUI stopped answering: the items after this one would only fail the same way.
            # Not said as failed: the item stays unfinished, with its prompt id, so a resume
            # waits on it again and picks up what ComfyUI made meanwhile.
            raise
        except Exception as exc:  # noqa: BLE001 -- run_batch re-raises a first failure; kept on the item
            failure = comfy_failure(exc)
            error = failure["message"] if failure else str(exc)
            self.emit({"event": "failed", "error": error, "failure": failure}, at)
        self.run_ids.extend(ids)
        self.aborted += len(interrupted)
        self.outcomes.append(
            {
                "prompt_index": item["prompt_index"],
                "image_index": item["image_index"],
                "image_id": ids[0] if ids else None,
                "error": error,
            }
        )

    def _listener(self, at: int, item: dict, ids: list[str], interrupted: list[bool]):
        """What hears the item's batch: its images are held as they come, and every event is
        passed on numbered as the item."""

        def hear(event: dict) -> None:
            if event["event"] == "done":
                made = [
                    self.stage._hold(
                        {**image, "prompt_index": item["prompt_index"], "prompt": item["prompt"]},
                        self.batch_params,
                        self.made_from(item),
                        extra=item.get("hold"),
                    )
                    for image in event["images"]
                ]
                ids.extend(made)
                event = {**event, "image_ids": made}
            elif event["event"] == "aborted":
                interrupted.append(True)
            # The one-prompt batch numbers its prompt 0; the listener wants the item's own.
            self.emit(
                {**event, "prompt_index": item["prompt_index"], "image_index": item["image_index"]},
                at,
            )

        return hear

    def _run_one(self, item: dict, hear) -> None:
        run_batch(
            graph=self.graph,
            # Stands in for the client: everything but its first queue is the client's own.
            client=cast("ComfyClient", _Adopting(self.client, item.get("prompt_id"))),
            prompts=[item.get("sent") or item["prompt"]],
            lyrics=[item["lyrics"]] if item.get("lyrics") is not None else None,
            node_map_overrides=self.node_map_overrides,
            overrides=self.overrides,
            # This prompt's own entry: the item is a one-prompt batch.
            prompt_overrides=(
                [self.prompt_overrides[item.get("slot", item["prompt_index"])]]
                if self.prompt_overrides
                else None
            ),
            base_seed=item["seed"],
            seed_strategy="fixed",
            seed_scope="image",
            images_per_prompt=1,
            size=self.size,
            output_dir=self.stage._new_run_dir(),
            workflow_name=self.workflow_name,
            on_event=hear,
            continue_on_error=True,
            should_stop=self.should_stop,
        )


class _Adopting:
    """A ComfyUI client for one image a restart cut off: its first queue waits on the prompt the
    image was queued as before (``prompt_id``) while ComfyUI still has it -- queued, running, or
    done with what it made -- instead of rendering it a second time. Everything else, and every
    image without one, is the client's own."""

    def __init__(self, client: ComfyClient, prompt_id: str | None) -> None:
        self._client = client
        self._earlier = prompt_id

    def queue(self, graph: dict[str, object]) -> str:
        earlier, self._earlier = self._earlier, None
        has_prompt = getattr(self._client, "has_prompt", None)
        if earlier and has_prompt is not None:
            try:
                if has_prompt(earlier):
                    return earlier
            except Unreachable:
                pass  # the queue below says ComfyUI is not answering
        return self._client.queue(graph)

    def __getattr__(self, name: str) -> object:
        return getattr(self._client, name)


def _render_setup(workflow_path, prompt_overrides, node_map_overrides, overrides, size, sweep):
    """``(graph, batch_params, roles)`` for a render. The batch's settings are worked out up
    front: images are held as each one lands, before the manifest exists."""
    graph = without_unfilled_references(load_pipeline(workflow_path), prompt_overrides)
    batch_params = _batch_params(
        graph, node_map_overrides, overrides, Path(workflow_path).name, size
    )
    if sweep:
        # Which cell of a sweep every image of this render is: the gallery lays them out by it.
        batch_params["sweep"] = sweep
    return graph, batch_params, _source_roles(graph)


def _made_from(source_renders, roles: dict, at: int | None) -> list[tuple[str, str]]:
    """The renders prompt ``at`` started from, each with the role it played."""
    if not source_renders or at is None or not 0 <= at < len(source_renders):
        return []
    return [
        (render_id, roles.get(node, "source image"))
        for node, render_id in source_renders[at].items()
    ]


def _failures(manifest: dict, prompts: list[str], lyrics) -> list[dict]:
    """The run's failures, each with its text: the prompt list can be edited before a retry,
    and the retry must render what actually failed."""
    return [
        {
            **f,
            "prompt": prompts[f["prompt_index"]],
            **(
                {"lyrics": lyrics[f["prompt_index"]]}
                if lyrics and lyrics[f["prompt_index"]] is not None
                else {}
            ),
        }
        for f in manifest.get("failures", [])
    ]
