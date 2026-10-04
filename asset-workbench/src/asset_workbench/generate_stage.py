"""The generate stage: render the prompts through ComfyUI.

It drives the ``comfy-batch`` library with whatever client the caller hands
it, rendering into ``<folder>/renders/`` and holding the produced images so
the gallery can show and cull them. Each image gets an id the page addresses.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from comfy_batch import auto_map, load_workflow, param_fields, run_batch


class GenerateStage:
    """One project's rendered images, and where they came from."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.renders_dir = self.folder / "renders"
        self.images: list[dict] = []
        self._skipped: list[str] = []

    @property
    def count(self) -> int:
        return len(self.images)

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
    ) -> dict:
        """Render every prompt and hold the images."""
        graph = load_workflow(workflow_path)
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
        )
        self._skipped = manifest["settings"].get("overrides_skipped", [])
        for image in manifest["images"]:
            self.images.append(
                {
                    "id": uuid.uuid4().hex[:8],
                    "prompt_index": image.get("prompt_index"),
                    "prompt": image.get("prompt", ""),
                    "seed": image.get("seed"),
                    "file": image.get("saved_as", ""),
                }
            )
        return {**self.payload(), "skipped": self._skipped}

    def image(self, image_id: str) -> dict:
        for image in self.images:
            if image["id"] == image_id:
                return image
        raise KeyError(image_id)

    def payload(self) -> dict:
        return {"count": self.count, "images": self.images}
