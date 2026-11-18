"""Run a whole batch: patch the graph per prompt, queue it, collect what it made.

``dry_run`` plans everything -- the auto-map, the per-prompt seeds, the sizes --
and returns the manifest of what *would* be queued, without touching ComfyUI or
writing a file. A real run writes each file as it arrives -- an image, a video clip
or an audio track, each entry saying which under ``media`` -- and the manifest at the
end, and returns the same shape. The manifest keeps the key ``images`` for all of them.
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from .client import ComfyClient, Interrupted, Unreachable, collect_outputs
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
    """
    emit = on_event or (lambda event: None)
    if not prompts:
        raise ValueError("no prompts to run")
    if lyrics is not None and len(lyrics) != len(prompts):
        raise ValueError(f"lyrics has {len(lyrics)} entries for {len(prompts)} prompts")
    sung_lines: list[str | None] = list(lyrics) if lyrics else [None] * len(prompts)
    node_map = node_map or auto_map(graph, node_map_overrides)
    extra, overrides_skipped = resolve_overrides(graph, overrides or {})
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
    width, height = size or (None, None)
    rng = random.Random(base_seed)
    seeds = seed_sequence(
        base=base_seed,
        strategy=seed_strategy,
        scope=seed_scope,
        prompt_count=len(prompts),
        images_per_prompt=images_per_prompt,
        rng=rng,
    )

    output_dir = Path(output_dir)
    total = len(prompts) * images_per_prompt
    images: list[dict] = []
    failures: list[dict] = []
    stopped = False
    crash: Exception | None = None  # what ended the run early; raised once its manifest is kept
    done = 0

    # Counts every saved image per prompt, across its queues, so names stay unique when
    # images-per-prompt is more than one.
    saved_count = [0] * len(prompts)
    # The generations still to make, in order. A held prompt's stay behind the others, so the
    # run moves on without it and comes back when it is released.
    todo = [(p, i) for p in range(len(prompts)) for i in range(images_per_prompt)]
    aborted = 0
    skipped = 0

    while todo:
        if not dry_run and gate is not None:
            pick, verdict = _next_to_run(todo, gate)
            if verdict == "stop":
                stopped = True
                break
            p_index, i = todo.pop(pick)
            if verdict == "skip":
                skipped += 1
                emit(
                    {
                        "event": "skipped",
                        "seed": seeds[p_index][i],
                        "index": p_index * images_per_prompt + i,
                        "prompt_index": p_index,
                        "image_index": i,
                    }
                )
                continue
        else:
            p_index, i = todo.pop(0)
        prompt = prompts[p_index]
        # Recorded only where they were sung: a workflow without a lyrics widget ignores them.
        sung = sung_lines[p_index] is not None and node_map.lyrics_widget is not None
        words = {"lyrics": sung_lines[p_index]} if sung else {}
        seed = seeds[p_index][i]
        patched = inject(
            graph,
            node_map,
            prompt=prompt,
            seed=seed,
            lyrics=sung_lines[p_index],
            width=width,
            height=height,
            extra=per_prompt[p_index],
        )

        if dry_run:
            images.append(
                {
                    "index": len(images),
                    "prompt_index": p_index,
                    "prompt": prompt,
                    **words,
                    "seed": seed,
                    "width": width,
                    "height": height,
                    "would_queue": True,
                }
            )
            continue
        if client is None:
            raise ValueError("a run that queues needs a client; only a dry run goes without")

        index = p_index * images_per_prompt + i
        if should_stop is not None and should_stop():
            stopped = True
            break
        where = {"index": index, "prompt_index": p_index, "image_index": i}
        queued_at = _now()
        emit({"event": "queued", "seed": seed, **where})
        prompt_id: str | None = None
        try:
            prompt_id = client.queue(patched)
            # Lets a caller that wants to abort this generation know which one it is.
            emit({"event": "submitted", "prompt_id": prompt_id, "seed": seed, **where})
            waiting: dict = {}
            if on_event is not None:
                # Only handed over when someone is listening, so a client that
                # predates the callbacks keeps working.
                waiting = {
                    "on_progress": lambda value, total, w=where: emit(
                        {"event": "step", "step": value, "steps": total, **w}
                    ),
                    "on_node": lambda node, g=patched, w=where: emit(
                        {
                            "event": "node",
                            "node": node,
                            "class_type": g.get(node, {}).get("class_type", ""),
                            **w,
                        }
                    ),
                    # ComfyUI stopped answering (False) while this generation waited, or
                    # answered again (True): the wait rides it out and finds the prompt by its id.
                    "on_reach": lambda reachable, w=where: emit(
                        {"event": "reach", "reachable": reachable, **w}
                    ),
                }
            entry = client.await_prompt(prompt_id, **waiting)
            completed_at = _now()
            made: list[dict] = []
            for out in collect_outputs(entry):
                data = client.fetch_image(out["filename"], out["subfolder"], out["type"])
                name = output_name(p_index, saved_count[p_index], out["filename"])
                saved_count[p_index] += 1
                saved = save_image(data, output_dir, name)
                made.append(
                    {
                        "index": len(images) + len(made),
                        "prompt_index": p_index,
                        "prompt": prompt,
                        **words,
                        "seed": seed,
                        "width": width,
                        "height": height,
                        "prompt_id": prompt_id,
                        "node_id": out["node_id"],
                        "filename": out["filename"],
                        "subfolder": out["subfolder"],
                        "type": out["type"],
                        "media": out["media"],
                        "saved_as": str(saved),
                        "queued_at": queued_at,
                        "completed_at": completed_at,
                    }
                )
        except Interrupted:
            # Stopped on purpose, so neither a failure nor worth re-raising. The gate says
            # whether the whole run or only this prompt goes on.
            aborted += 1
            emit({"event": "aborted", "seed": seed, **where})
        except Exception as exc:  # noqa: BLE001 -- recorded, or raised once the manifest is kept
            # A ComfyUI that stopped answering fails every prompt after this one too.
            if not continue_on_error or not images or isinstance(exc, Unreachable):
                crash = exc
                break
            # Its prompt id, when ComfyUI took it: a retry can pick up what it made after all
            # (a download that failed) instead of rendering it a second time.
            queued_as = {"prompt_id": prompt_id} if prompt_id else {}
            failures.append({**where, "seed": seed, "error": str(exc), **queued_as})
            emit({"event": "failed", "error": str(exc), **where})
        else:
            images.extend(made)
            emit({"event": "done", "seed": seed, "images": made, **where})
        done += 1
        if on_progress is not None:
            on_progress(done, total)

    manifest = _manifest(
        graph_map=node_map,
        images=images,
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
            "prompts_file": prompts_file,
            "prompt_count": len(prompts),
        },
    )

    if failures:
        manifest["failures"] = failures
    if aborted:
        manifest["aborted"] = aborted
    if skipped:
        manifest["skipped"] = skipped
    if stopped:
        manifest["stopped"] = True
    if crash is not None:
        # The images saved before it are kept with a manifest, so the next run into this
        # folder is refused without --force instead of writing over them unseen.
        manifest["failed"] = str(crash)
        if images:
            write_manifest(manifest, output_dir)
        raise crash
    if not dry_run:
        write_manifest(manifest, output_dir)
    return manifest


def _next_to_run(todo: list[tuple[int, int]], gate: GateFn) -> tuple[int, str]:
    """Where in ``todo`` to go on, and with what verdict ("go", "skip" or "stop").

    A prompt the gate holds is passed over for the next one. When every prompt left is held
    this waits and asks again, so a resume (or a stop) is noticed within a fraction of a second.
    """
    while True:
        for position, (p_index, _) in enumerate(todo):
            verdict = gate(p_index)
            if verdict == "stop":
                return position, "stop"
            if verdict != "hold":
                return position, verdict
        time.sleep(_HOLD_POLL_S)


def write_manifest(manifest: dict, output_dir: str | Path) -> Path:
    """Write ``manifest.json`` into ``output_dir`` and return its path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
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
