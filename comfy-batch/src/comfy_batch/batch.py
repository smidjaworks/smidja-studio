"""Run a whole batch: patch the graph per prompt, queue it, collect the images.

``dry_run`` plans everything -- the auto-map, the per-prompt seeds, the sizes --
and returns the manifest of what *would* be queued, without touching ComfyUI or
writing a file. A real run writes each image as it arrives and the manifest at the
end, and returns the same shape.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from .client import ComfyClient, collect_outputs
from .images import output_name, save_image
from .seeds import seed_sequence
from .workflow import NodeMap, auto_map, inject, resolve_overrides

# (completed_generations, total_generations) over the whole batch.
ProgressFn = Callable[[int, int], None]


def run_batch(
    *,
    graph: dict,
    prompts: list[str],
    node_map: NodeMap | None = None,
    node_map_overrides: dict[str, str] | None = None,
    overrides: dict | None = None,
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
) -> dict:
    """Queue every prompt through ComfyUI and return the manifest.

    ``overrides`` is an optional ``{node_id: {widget: value}}`` map of render
    knobs (steps, cfg, a negative prompt, ...) to patch over the workflow's saved
    values for this whole batch. Any widget that isn't a literal on its node is
    reported under ``settings.overrides_skipped`` rather than applied.
    """
    if not prompts:
        raise ValueError("no prompts to run")
    node_map = node_map or auto_map(graph, node_map_overrides)
    extra, overrides_skipped = resolve_overrides(graph, overrides or {})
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
    done = 0

    for p_index, prompt in enumerate(prompts):
        # Counts every saved image for this prompt, across its queues, so names
        # stay unique when images-per-prompt is more than one.
        prompt_image_index = 0
        for i in range(images_per_prompt):
            seed = seeds[p_index][i]
            patched = inject(
                graph, node_map, prompt=prompt, seed=seed,
                width=width, height=height, extra=extra,
            )

            if dry_run:
                images.append(
                    {
                        "index": len(images),
                        "prompt_index": p_index,
                        "prompt": prompt,
                        "seed": seed,
                        "width": width,
                        "height": height,
                        "would_queue": True,
                    }
                )
                continue

            queued_at = _now()
            prompt_id = client.queue(patched)
            entry = client.await_prompt(prompt_id)
            completed_at = _now()
            outputs = collect_outputs(entry)
            for out in outputs:
                data = client.fetch_image(out["filename"], out["subfolder"], out["type"])
                name = output_name(p_index, prompt_image_index, out["filename"])
                prompt_image_index += 1
                saved = save_image(data, output_dir, name)
                images.append(
                    {
                        "index": len(images),
                        "prompt_index": p_index,
                        "prompt": prompt,
                        "seed": seed,
                        "width": width,
                        "height": height,
                        "prompt_id": prompt_id,
                        "node_id": out["node_id"],
                        "filename": out["filename"],
                        "subfolder": out["subfolder"],
                        "type": out["type"],
                        "saved_as": str(saved),
                        "queued_at": queued_at,
                        "completed_at": completed_at,
                    }
                )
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

    if not dry_run:
        write_manifest(manifest, output_dir)
    return manifest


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
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
