"""Run a whole batch: patch the graph per prompt, queue it, collect what it made.

``dry_run`` plans everything -- the auto-map, the per-prompt seeds, the sizes --
and returns the manifest of what *would* be queued, without touching ComfyUI or
writing a file. A real run writes each file as it arrives -- an image, a video clip
or an audio track, each entry saying which under ``media`` -- and the manifest at the
end, and returns the same shape. The manifest keeps the key ``images`` for all of them.
"""

from __future__ import annotations

import json
import os
import random
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from .client import ComfyClient, ComfyError, Interrupted, Unreachable, collect_outputs
from .images import output_name, save_image
from .seeds import seed_sequence
from .workflow import NodeMap, auto_map, inject, resolve_overrides

_HOLD_POLL_S = 0.2

# (completed_generations, total_generations) over the whole batch.
ProgressFn = Callable[[int, int], None]
# One thing that happened to one generation: {"event": "queued" | "submitted" | "node" |
# "step" | "reach" | "done" | "failed" | "aborted" | "skipped", "index", "prompt_index",
# "image_index", ...}. ``index`` counts generations across the whole batch,
# ``image_index`` within its prompt.
EventFn = Callable[[dict], None]
# Asked with a prompt's index: "go" | "hold" | "skip" | "stop".
GateFn = Callable[[int], str]


def run_batch(
    *,
    graph: dict,
    prompts: list[str],
    lyrics: list[str | None] | None = None,
    node_map: NodeMap | None = None,
    node_map_overrides: dict[str, str] | None = None,
    overrides: dict | None = None,
    prompt_overrides: list[dict | None] | None = None,
    client: ComfyClient | None = None,
    base_seed: int = 0,
    seed_strategy: str = "increment",
    seed_scope: str = "image",
    images_per_prompt: int = 1,
    size: tuple[int, int] | None = None,
    output_dir: str | Path = "renders",
    workflow_name: str = "workflow.json",
    prompts_file: str | None = None,
    dry_run: bool = False,
    on_progress: ProgressFn | None = None,
    on_event: EventFn | None = None,
    continue_on_error: bool = False,
    should_stop: Callable[[], bool] | None = None,
    gate: GateFn | None = None,
) -> dict:
    """Queue every prompt through ComfyUI and return the manifest.

    ``lyrics`` is the words to sing for each prompt (or ``None`` for a prompt without),
    for a workflow whose prompt node takes them (a music model's); each entry that
    carries lyrics records them too.

    ``overrides`` is an optional ``{node_id: {widget: value}}`` map of render
    knobs (steps, cfg, a negative prompt, ...) to patch over the workflow's saved
    values for this whole batch. Any widget that isn't a literal on its node is
    reported under ``settings.overrides_skipped`` rather than applied.

    ``prompt_overrides`` is the same map per prompt (one entry, or ``None``, for
    each prompt): it is patched over ``overrides`` for that prompt's images only,
    which is how each prompt gets a source image of its own.

    ``on_event`` hears each generation queue, start a node, advance a step, finish
    (with the files it saved) or fail. With ``continue_on_error`` a generation that
    fails is recorded under ``failures`` and the batch carries on, rather than
    losing every image after it -- except that a failure before anything has
    succeeded is re-raised, since that is nearly always the setup (ComfyUI down, a
    workflow it rejects) and would only repeat. ``should_stop`` is asked before
    each generation; a True ends the batch early with ``stopped`` set.

    ``gate`` is asked with a prompt's index before each of its generations and answers
    ``"go"``, ``"hold"`` (leave this prompt for later; the others carry on, and the batch
    waits if only held ones remain), ``"skip"`` (drop this generation, reported as
    ``skipped``) or ``"stop"`` (end the batch, as ``should_stop`` does). A generation that
    ComfyUI was told to interrupt is reported as ``aborted`` rather than as a failure.

    ``size`` on a workflow with no size to set is reported under
    ``settings.overrides_skipped`` as ``size``, and the entries' ``width`` and ``height``
    stay ``None``: they never say a size the file may not have.

    A ``KeyboardInterrupt`` while a generation runs interrupts it in ComfyUI, writes the
    manifest of what was saved (``stopped`` set) and is raised again.
    """
    emit = on_event or (lambda event: None)
    sung_lines = _sung_lines(prompts, lyrics)
    node_map = node_map or auto_map(graph, node_map_overrides)
    extra, overrides_skipped = resolve_overrides(graph, overrides or {})
    per_prompt = _per_prompt_patches(graph, prompts, prompt_overrides, extra, overrides_skipped)
    sized = size if node_map.latent else None
    if size and not sized:
        overrides_skipped.append("size")
    seeds = seed_sequence(
        base=base_seed,
        strategy=seed_strategy,
        scope=seed_scope,
        prompt_count=len(prompts),
        images_per_prompt=images_per_prompt,
        rng=random.Random(base_seed),
    )
    output_dir = Path(output_dir)
    run = _Run(
        graph=graph,
        prompts=prompts,
        sung_lines=sung_lines,
        node_map=node_map,
        per_prompt=per_prompt,
        seeds=seeds,
        size=sized or (None, None),
        images_per_prompt=images_per_prompt,
        output_dir=output_dir,
        client=client,
        emit=emit,
        listening=on_event is not None,
        continue_on_error=continue_on_error,
        should_stop=should_stop,
    )
    # The generations still to make, in order. A held prompt's stay behind the others, so the
    # run moves on without it and comes back when it is released.
    todo = [(p, i) for p in range(len(prompts)) for i in range(images_per_prompt)]
    total = len(prompts) * images_per_prompt
    done = 0
    while todo:
        job = run.take(todo, None if dry_run else gate)
        if job is None:
            break
        if dry_run:
            run.plan(job)
            continue
        if not run.generate(job):
            break
        done += 1
        if on_progress is not None:
            on_progress(done, total)

    manifest = _manifest(
        graph_map=node_map,
        images=run.images,
        settings={
            "host": None if client is None else client.host,
            "seed_strategy": seed_strategy,
            "seed_scope": seed_scope,
            "base_seed": base_seed,
            "images_per_prompt": images_per_prompt,
            "size": list(size) if size else None,
            "node_map_overrides": node_map_overrides or {},
            "overrides": extra,
            "overrides_skipped": overrides_skipped,
        },
        source={
            "workflow": workflow_name,
            "prompts_file": _seen_from(Path(prompts_file), Path(output_dir))
            if prompts_file
            else None,
            "prompt_count": len(prompts),
        },
    )
    run.annotate(manifest)
    if run.crash is not None:
        run.keep_crashed(manifest)
        raise run.crash
    if not dry_run:
        write_manifest(manifest, output_dir)
    return manifest


def _sung_lines(prompts: list[str], lyrics: list[str | None] | None) -> list[str | None]:
    """The words to sing for each prompt, ``None`` where there are none."""
    if not prompts:
        raise ValueError("no prompts to run")
    if lyrics is not None and len(lyrics) != len(prompts):
        raise ValueError(f"lyrics has {len(lyrics)} entries for {len(prompts)} prompts")
    return list(lyrics) if lyrics else [None] * len(prompts)


def _per_prompt_patches(
    graph: dict,
    prompts: list[str],
    prompt_overrides: list[dict | None] | None,
    extra: dict,
    overrides_skipped: list[str],
) -> list[dict]:
    """Each prompt's overrides: the batch's ``extra`` with its own patched over it.

    What has nowhere to go is added to ``overrides_skipped`` in place.
    """
    if prompt_overrides is not None and len(prompt_overrides) != len(prompts):
        raise ValueError(
            f"prompt_overrides has {len(prompt_overrides)} entries for {len(prompts)} prompts"
        )
    per_prompt = []
    for own in prompt_overrides or [None] * len(prompts):
        patch, skipped = resolve_overrides(graph, own or {})
        overrides_skipped += [s for s in skipped if s not in overrides_skipped]
        merged = {node: dict(widgets) for node, widgets in extra.items()}
        for node, widgets in patch.items():
            merged.setdefault(node, {}).update(widgets)
        per_prompt.append(merged)
    return per_prompt


@dataclass
class _Job:
    """One generation: which prompt, which image of it, and the graph patched for it."""

    p_index: int
    i: int
    seed: int
    words: dict
    where: dict
    patched: dict


@dataclass
class _Run:
    """What a batch carries from one generation to the next, and what it has made so far."""

    graph: dict
    prompts: list[str]
    sung_lines: list[str | None]
    node_map: NodeMap
    per_prompt: list[dict]
    seeds: list[list[int]]
    size: tuple[int | None, int | None]
    images_per_prompt: int
    output_dir: Path
    client: ComfyClient | None
    emit: EventFn
    listening: bool
    continue_on_error: bool
    should_stop: Callable[[], bool] | None
    images: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    stopped: bool = False
    crash: BaseException | None = None  # what ended the run early; raised once its manifest is kept
    aborted: int = 0
    skipped: int = 0
    # Counts every saved image per prompt, across its queues, so names stay unique when
    # images-per-prompt is more than one.
    saved_count: list[int] = field(init=False)

    def __post_init__(self) -> None:
        self.saved_count = [0] * len(self.prompts)

    def take(self, todo: list[tuple[int, int]], gate: GateFn | None) -> _Job | None:
        """Pop the next generation to make, or ``None`` when the gate stops the run."""
        while todo:
            if gate is None:
                p_index, i = todo.pop(0)
            else:
                pick, verdict = _next_to_run(todo, gate)
                if verdict == "stop":
                    self.stopped = True
                    return None
                p_index, i = todo.pop(pick)
                if verdict == "skip":
                    self._skip(p_index, i)
                    continue
            return self._job(p_index, i)
        return None

    def _where(self, p_index: int, i: int) -> dict:
        """Which generation an event is about: across the batch, its prompt, within its prompt."""
        return {
            "index": p_index * self.images_per_prompt + i,
            "prompt_index": p_index,
            "image_index": i,
        }

    def _skip(self, p_index: int, i: int) -> None:
        self.skipped += 1
        self.emit({"event": "skipped", "seed": self.seeds[p_index][i], **self._where(p_index, i)})

    def _job(self, p_index: int, i: int) -> _Job:
        # Recorded only where they were sung: a workflow without a lyrics widget ignores them.
        sung = self.sung_lines[p_index] is not None and self.node_map.lyrics_widget is not None
        seed = self.seeds[p_index][i]
        patched = inject(
            self.graph,
            self.node_map,
            prompt=self.prompts[p_index],
            seed=seed,
            lyrics=self.sung_lines[p_index],
            width=self.size[0],
            height=self.size[1],
            extra=self.per_prompt[p_index],
        )
        return _Job(
            p_index=p_index,
            i=i,
            seed=seed,
            words={"lyrics": self.sung_lines[p_index]} if sung else {},
            where=self._where(p_index, i),
            patched=patched,
        )

    def _entry(self, job: _Job, index: int) -> dict:
        """The manifest's image entry as far as every image goes: what it was made from."""
        return {
            "index": index,
            "prompt_index": job.p_index,
            "prompt": self.prompts[job.p_index],
            **job.words,
            "seed": job.seed,
            "width": self.size[0],
            "height": self.size[1],
        }

    def plan(self, job: _Job) -> None:
        """Record what a dry run would queue."""
        self.images.append({**self._entry(job, len(self.images)), "would_queue": True})

    def generate(self, job: _Job) -> bool:
        """Queue one generation and collect it; ``False`` when the run ends here."""
        if self.client is None:
            raise ValueError("a run that queues needs a client; only a dry run goes without")
        if self.should_stop is not None and self.should_stop():
            self.stopped = True
            return False
        queued_at = _now()
        self.emit({"event": "queued", "seed": job.seed, **job.where})
        prompt_id: str | None = None
        try:
            prompt_id = self.client.queue(job.patched)
            # Lets a caller that wants to abort this generation know which one it is.
            self.emit({"event": "submitted", "prompt_id": prompt_id, "seed": job.seed, **job.where})
            entry = self.client.await_prompt(prompt_id, **self._waiting(job))
            made = self._save_outputs(entry, job, prompt_id, queued_at, _now())
        except Interrupted:
            # Stopped on purpose, so neither a failure nor worth re-raising. The gate says
            # whether the whole run or only this prompt goes on.
            self.aborted += 1
            self.emit({"event": "aborted", "seed": job.seed, **job.where})
        except KeyboardInterrupt as exc:
            self.crash = exc
            self.stopped = True
            if prompt_id is not None:
                # Best effort: a ComfyUI that is gone has nothing left to stop.
                with suppress(ComfyError, OSError):
                    self.client.interrupt(prompt_id)
            return False
        except Exception as exc:  # noqa: BLE001 -- recorded, or raised once the manifest is kept
            return self._failed(exc, job, prompt_id)
        else:
            self.images.extend(made)
            self.emit({"event": "done", "seed": job.seed, "images": made, **job.where})
        return True

    def keep_crashed(self, manifest: dict) -> None:
        """Write the manifest of the images saved before the run ended early, so the next run
        into this folder is refused without --force instead of writing over them unseen."""
        if not isinstance(self.crash, KeyboardInterrupt):
            manifest["failed"] = str(self.crash)
        if self.images:
            write_manifest(manifest, self.output_dir)

    def _waiting(self, job: _Job) -> dict:
        """The callbacks to hand ``await_prompt``; none unless someone is listening."""
        if not self.listening:
            # A client that predates the callbacks keeps working.
            return {}
        emit, where, patched = self.emit, job.where, job.patched
        return {
            "on_progress": lambda value, total: emit(
                {"event": "step", "step": value, "steps": total, **where}
            ),
            "on_node": lambda node: emit(
                {
                    "event": "node",
                    "node": node,
                    "class_type": patched.get(node, {}).get("class_type", ""),
                    **where,
                }
            ),
            # ComfyUI stopped answering (False) while this generation waited, or
            # answered again (True): the wait rides it out and finds the prompt by its id.
            "on_reach": lambda reachable: emit({"event": "reach", "reachable": reachable, **where}),
        }

    def _save_outputs(
        self, entry: dict, job: _Job, prompt_id: str, queued_at: str, completed_at: str
    ) -> list[dict]:
        client = self.client
        assert client is not None
        p_index = job.p_index
        made: list[dict] = []
        for out in collect_outputs(entry):
            data = client.fetch_image(out["filename"], out["subfolder"], out["type"])
            name = output_name(p_index, self.saved_count[p_index], out["filename"])
            self.saved_count[p_index] += 1
            saved = save_image(data, self.output_dir, name)
            made.append(
                {
                    **self._entry(job, len(self.images) + len(made)),
                    "prompt_id": prompt_id,
                    "node_id": out["node_id"],
                    "filename": out["filename"],
                    "subfolder": out["subfolder"],
                    "type": out["type"],
                    "media": out["media"],
                    "saved_as": saved.as_posix(),
                    "queued_at": queued_at,
                    "completed_at": completed_at,
                }
            )
        return made

    def _failed(self, exc: Exception, job: _Job, prompt_id: str | None) -> bool:
        """Record a failed generation; ``False`` when it ends the run instead."""
        # A ComfyUI that stopped answering fails every prompt after this one too.
        if not self.continue_on_error or not self.images or isinstance(exc, Unreachable):
            self.crash = exc
            return False
        # Its prompt id, when ComfyUI took it: a retry can pick up what it made after all
        # (a download that failed) instead of rendering it a second time.
        queued_as = {"prompt_id": prompt_id} if prompt_id else {}
        self.failures.append({**job.where, "seed": job.seed, "error": str(exc), **queued_as})
        self.emit({"event": "failed", "error": str(exc), **job.where})
        return True

    def annotate(self, manifest: dict) -> None:
        """Say in the manifest how the run went, when it did not go plainly."""
        if self.failures:
            manifest["failures"] = self.failures
        if self.aborted:
            manifest["aborted"] = self.aborted
        if self.skipped:
            manifest["skipped"] = self.skipped
        if self.stopped:
            manifest["stopped"] = True


def _next_to_run(
    todo: list[tuple[int, int]], gate: GateFn
) -> tuple[int, Literal["go", "skip", "stop"]]:
    """Where in ``todo`` to go on, and with what verdict ("go", "skip" or "stop"; anything
    else the gate says but "hold" is "go").

    A prompt the gate holds is passed over for the next one. When every prompt left is held
    this waits and asks again, so a resume (or a stop) is noticed within a fraction of a second.
    """
    while True:
        for position, (p_index, _) in enumerate(todo):
            verdict = gate(p_index)
            if verdict != "hold":
                return position, verdict if verdict in ("skip", "stop") else "go"
        time.sleep(_HOLD_POLL_S)


def write_manifest(manifest: dict, output_dir: str | Path) -> Path:
    """Write ``manifest.json`` into ``output_dir`` and return its path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    return path


def _manifest(*, graph_map: NodeMap, images: list[dict], settings: dict, source: dict) -> dict:
    return {
        "source": source,
        "settings": settings,
        "auto_map": graph_map.as_dict(),
        "generated_at": _now(),
        "count": len(images),
        "images": images,
    }


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _seen_from(path: Path, here: Path) -> str:
    """``path`` as a ``/``-separated path from ``here`` (the manifest's folder): relative, or
    absolute when no relative path reaches it (another drive). The same as sprite-packer's
    ``paths.folder_seen_from``, kept here since tools stand alone."""
    try:
        return Path(os.path.relpath(path.resolve(), here.resolve())).as_posix()
    except ValueError:
        return path.resolve().as_posix()
