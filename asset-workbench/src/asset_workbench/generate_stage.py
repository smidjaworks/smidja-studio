"""The generate stage: render the prompts through ComfyUI.

It drives the ``comfy-batch`` library with whatever client the caller hands
it, rendering into ``<folder>/renders/`` and holding the produced images so
the gallery can show and cull them. Each image gets an id the page addresses.
"""

from __future__ import annotations

import threading
import uuid
from pathlib import Path

from comfy_batch import auto_map, load_workflow, param_fields, run_batch


class Busy(RuntimeError):
    """A render is already running for this project."""


class GenerateStage:
    """One project's rendered images, and where they came from."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.renders_dir = self.folder / "renders"
        self.images: list[dict] = []
        self._skipped: list[str] = []
        self._lock = threading.Lock()  # the render thread appends while requests read
        self._rendering = threading.Lock()  # held for the length of one queue()

    @property
    def count(self) -> int:
        with self._lock:
            return len(self.images)

    @property
    def running(self) -> bool:
        return self._rendering.locked()

    def snapshot(self) -> list[dict]:
        """The images held so far, as a list safe to iterate while a render runs."""
        with self._lock:
            return list(self.images)

    def preview_map(self, workflow_path: Path) -> dict:
        """The node map auto-detected for a workflow, for the page to show."""
        return auto_map(load_workflow(workflow_path)).as_dict()

    def params(self, workflow_path: Path, object_info: dict | None = None) -> list[dict]:
        """The workflow's overridable render fields, for the page to prefill.

        ``object_info`` is ComfyUI's node introspection when a server was
        reachable, so enum fields (sampler, scheduler) carry the install's real
        choices; without it they fall back to free text.
        """
        graph = load_workflow(workflow_path)
        return param_fields(graph, auto_map(graph), object_info)

    def queue(
        self,
        client,
        *,
        workflow_path: Path,
        prompts: list[str],
        size: tuple[int, int] | None,
        seed: int,
        seed_strategy: str,
        seed_scope: str,
        images_per_prompt: int,
        node_map_overrides: dict[str, str] | None,
        overrides: dict | None = None,
        on_progress=None,
        on_event=None,
        should_stop=None,
    ) -> dict:
        """Render every prompt and hold the images.

        Each image is held, and given its id, the moment it is saved -- so the page
        can show it while the rest are still rendering, and a failure part-way
        leaves the finished ones in place. A generation that fails is reported
        under ``failed`` and the rest carry on.
        """
        if not self._rendering.acquire(blocking=False):
            raise Busy("a render is already running for this project; wait for it or stop it")
        try:
            return self._queue(
                client, workflow_path, prompts, size, seed, seed_strategy, seed_scope,
                images_per_prompt, node_map_overrides, overrides, on_progress, on_event,
                should_stop,
            )
        finally:
            self._rendering.release()

    def _queue(
        self, client, workflow_path, prompts, size, seed, seed_strategy, seed_scope,
        images_per_prompt, node_map_overrides, overrides, on_progress, on_event, should_stop,
    ) -> dict:
        graph = load_workflow(workflow_path)
        run_ids: list[str] = []

        def hold(event: dict) -> None:
            if event["event"] == "done":
                ids = [self._hold(image) for image in event["images"]]
                run_ids.extend(ids)
                event = {**event, "image_ids": ids}
            if on_event is not None:
                on_event(event)

        manifest = run_batch(
            graph=graph,
            prompts=prompts,
            node_map_overrides=node_map_overrides,
            overrides=overrides,
            client=client,
            base_seed=seed,
            seed_strategy=seed_strategy,
            seed_scope=seed_scope,
            images_per_prompt=images_per_prompt,
            size=size,
            output_dir=self.renders_dir,
            workflow_name=Path(workflow_path).name,
            on_progress=on_progress,
            on_event=hold,
            continue_on_error=True,
            should_stop=should_stop,
        )
        self._skipped = manifest["settings"].get("overrides_skipped", [])
        return {
            **self.payload(),
            "skipped": self._skipped,
            "failed": manifest.get("failures", []),
            "stopped": bool(manifest.get("stopped")),
            # Just this run's images, so the activity log can point back at them.
            "run_image_ids": run_ids,
        }

    def _hold(self, image: dict) -> str:
        entry = {
            "id": uuid.uuid4().hex[:8],
            "prompt_index": image.get("prompt_index"),
            "prompt": image.get("prompt", ""),
            "seed": image.get("seed"),
            "file": image.get("saved_as", ""),
        }
        with self._lock:
            self.images.append(entry)
        return entry["id"]

    def image(self, image_id: str) -> dict:
        for image in self.snapshot():
            if image["id"] == image_id:
                return image
        raise KeyError(image_id)

    def payload(self) -> dict:
        images = self.snapshot()
        return {"count": len(images), "images": images}
