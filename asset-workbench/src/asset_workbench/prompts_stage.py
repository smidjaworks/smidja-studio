"""The prompts stage: turn an anchor into a batch of variation prompts.

It drives the ``prompt-forge`` library through whatever completer the caller
hands it (a real one built from settings, or a fake in tests), holds the batch
so the page can edit and cull it, and writes ``prompts.json`` on save.
"""

from __future__ import annotations

import json
from pathlib import Path

from prompt_forge import generate_variations

from workbench_core.jsonstore import write_atomic


class PromptsStage:
    """One project's prompts: generated, edited, saved."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.prompts: list[dict] = []
        self.request: dict = {}
        self._load_existing()

    def _load_existing(self) -> None:
        # A prompts.json left by an earlier session (or by forge-prompts) opens
        # straight into the stage, so a project resumes where it left off.
        existing = self.folder / "prompts.json"
        try:
            data = json.loads(existing.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(data, dict) and isinstance(data.get("prompts"), list):
            self.prompts = [self._clean(index, p) for index, p in enumerate(data["prompts"])]
            # The anchor lives under ``source`` in the file; the page wants it
            # beside the settings it was generated with.
            source = data.get("source") if isinstance(data.get("source"), dict) else {}
            self.request = {
                **data.get("settings", {}),
                "anchor": source.get("anchor"),
                "idea": source.get("idea"),
            }

    @staticmethod
    def _clean(index: int, item: dict) -> dict:
        return {
            "index": index,
            "label": str(item.get("label", f"Variation {index + 1}")),
            "prompt": str(item.get("prompt", "")),
            "axes": list(item.get("axes", [])),
        }

    @property
    def count(self) -> int:
        return len(self.prompts)

    def generate(
        self,
        completer,
        *,
        anchor: str | None,
        idea: str | None,
        count: int,
        target_model: str,
        axes: list[str],
        rules: str | None = None,
        model: str,
        base_url: str,
        temperature: float,
        on_partial=None,
        on_phase=None,
        should_stop=None,
    ) -> dict:
        """Ask the model for a batch and hold it.

        The callbacks pass straight to prompt-forge. A run that was stopped or cut
        off keeps the prompts that arrived and says so under ``incomplete``.
        """
        manifest = generate_variations(
            anchor=anchor,
            idea=idea,
            count=count,
            target_model=target_model,
            axes=tuple(axes),
            rules=rules,
            model=model,
            base_url=base_url,
            temperature=temperature,
            client=completer,
            on_partial=on_partial,
            on_phase=on_phase,
            should_stop=should_stop,
        )
        self.prompts = [self._clean(i, p) for i, p in enumerate(manifest["prompts"])]
        self.request = {**manifest["settings"], "anchor": anchor, "idea": idea}
        if manifest.get("incomplete"):
            return {**self.payload(), "incomplete": manifest["incomplete"]}
        return self.payload()

    def set_prompts(self, prompts: list[dict]) -> dict:
        """Replace the batch with an edited, culled list from the page."""
        self.prompts = [self._clean(i, p) for i, p in enumerate(prompts)]
        return self.payload()

    def payload(self) -> dict:
        return {"count": self.count, "request": self.request, "prompts": self.prompts}

    def save(self) -> Path:
        """Write the batch as a prompts.json into the project folder."""
        if not self.prompts:
            raise ValueError("there are no prompts to save")
        manifest = {
            "source": {
                "anchor": self.request.get("anchor"),
                "idea": self.request.get("idea"),
            },
            "settings": {k: v for k, v in self.request.items() if k not in ("anchor", "idea")},
            "count": self.count,
            "prompts": self.prompts,
        }
        output = self.folder / "prompts.json"
        write_atomic(output, json.dumps(manifest, indent=2))
        return output
