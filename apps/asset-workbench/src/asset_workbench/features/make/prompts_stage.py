"""The prompts stage: turn an anchor into a batch of variation prompts.

It drives the ``prompt-forge`` library through whatever completer the caller
hands it (a real one built from settings, or a fake in tests), holds the batch
so the page can edit and cull it, and writes ``prompts.json`` (in ``.asset-workbench/``) on save.
"""

from __future__ import annotations

import json
from pathlib import Path

from prompt_forge import ForgeError, generate_variations
from sprite_workbench.refusals import invalid_from
from sprite_workbench.web.errors import Invalid, error_body
from workbench_core.jsonstore import write_atomic

from ...forges import loaded as loaded_forges
from ...model_prompts import Render, forge_parts
from ...projectdir import state_file
from ...services.comfy_service import SEED_LIMIT

# "No image was sent", as opposed to None, which clears it.
KEEP = object()

# What is kept of the picture a batch was made from, and the type each field must have.
_IMAGE_FIELDS = {
    "file": str,
    "name": str,
    "origin": str,
    "question": str,
    "shape": str,
    "detail": str,
    "temperature": (int, float),
    "workflow": str,
}


def clean_image(value) -> dict | None:
    """The picture a batch was made from, as the page sends it, or None if it is not usable.

    Only the known fields survive, and ``file`` must point into the project's
    ``references/`` folder, so a hand-edited or hostile value cannot name another file.
    """
    if not isinstance(value, dict):
        return None
    file = value.get("file")
    if not isinstance(file, str) or not file.startswith("references/") or ".." in file:
        return None
    return {
        key: value[key]
        for key, kind in _IMAGE_FIELDS.items()
        if isinstance(value.get(key), kind) and not isinstance(value.get(key), bool)
    }


# Caps on what a prompt's refine history may hold, so a hand-edited file cannot bloat the project.
MAX_ROUNDS = 30
MAX_KEEP = 20
MAX_LINES = 20
MAX_IDS = 16
MAX_TEXT = 4000
MAX_ID = 80
# A five-minute song's lyrics with room to spare.
MAX_LYRICS = 8000


def _text(value) -> str | None:
    return value[:MAX_TEXT] if isinstance(value, str) else None


def _items(value) -> list[dict]:
    """``[{label, text}]``, the lines a vision model saw; anything else in the list is dropped."""
    if not isinstance(value, list):
        return []
    found = [
        {"label": _text(i["label"]), "text": _text(i["text"])}
        for i in value
        if isinstance(i, dict)
        and isinstance(i.get("label"), str)
        and isinstance(i.get("text"), str)
    ]
    return found[:MAX_LINES]


def _round(value) -> dict | None:
    if (
        not isinstance(value, dict)
        or _text(value.get("prompt")) is None
        or _text(value.get("proposal")) is None
    ):
        return None
    seen = value.get("seen") if isinstance(value.get("seen"), list) else []
    lines = value.get("lines") if isinstance(value.get("lines"), list) else []
    return {
        "prompt": _text(value["prompt"]),
        "proposal": _text(value["proposal"]),
        "reason": _text(value.get("reason")) or "",
        "note": _text(value.get("note")) or "",
        "unchanged": value.get("unchanged") is True,
        # The describe pipeline that saw this round's renders.
        "workflow": _text(value.get("workflow")) or None,
        "ids": [i for i in value.get("ids", []) if isinstance(i, str)][:MAX_IDS]
        if isinstance(value.get("ids"), list)
        else [],
        "seen": [_items(group) for group in seen[:MAX_IDS]],
        "lines": [
            {
                "label": _text(x["label"]),
                "verdict": "differs" if x.get("verdict") == "differs" else "matches",
            }
            for x in lines[:MAX_LINES]
            if isinstance(x, dict) and isinstance(x.get("label"), str)
        ],
    }


def clean_refine(value) -> dict | None:
    """What a prompt's refine panel keeps (see ``state/refine.js``), or None if it is not usable.

    Known fields only and the right types, like ``clean_image``; the picture to match
    must be a copy in the project's ``references/`` folder, so a hand-edited value
    cannot name another file.
    """
    if not isinstance(value, dict):
        return None
    picture = value.get("picture")
    if (
        isinstance(picture, dict)
        and isinstance(picture.get("file"), str)
        and picture["file"].startswith("references/")
        and ".." not in picture["file"]
    ):
        picture = {"file": picture["file"], "name": _text(picture.get("name")) or picture["file"]}
    else:
        picture = None
    per, seed = value.get("per"), value.get("seed")
    rounds = [r for r in (_round(x) for x in (value.get("rounds") or [])[:MAX_ROUNDS]) if r]
    return {
        "target": _text(value.get("target")) or "",
        "keep": [k[:MAX_TEXT] for k in value.get("keep", []) if isinstance(k, str)][:MAX_KEEP]
        if isinstance(value.get("keep"), list)
        else [],
        "per": per if isinstance(per, int) and not isinstance(per, bool) and 1 <= per <= 4 else 2,
        "same_seed": value.get("same_seed") is not False,
        "seed": seed
        if isinstance(seed, int) and not isinstance(seed, bool) and 0 <= seed < SEED_LIMIT
        else None,
        "picture": picture,
        "picture_items": _items(value.get("picture_items")),
        # The describe pipeline chosen in the panel, as a preset ref; None means the default one.
        "workflow": _text(value.get("workflow")) or None,
        "rounds": rounds,
    }


def clean_source(value) -> dict | None:
    """The render a clip prompt was written from (``render_id``, and the picture's own prompt),
    or None if it is not usable. Only the id is trusted to find the picture; the prompt is kept
    so the row can say what the picture was even after the render is discarded. A picture kept
    in the project (``ref:<name>``, from disk or the library) also keeps its ``label``, the name
    it is shown by."""
    if not isinstance(value, dict) or not isinstance(value.get("render_id"), str):
        return None
    render_id = value["render_id"][:MAX_ID]
    if not render_id:
        return None
    cleaned = {"render_id": render_id, "prompt": _text(value.get("prompt")) or ""}
    label = _text(value.get("label"))
    if label:
        cleaned["label"] = label[:MAX_ID]
    return cleaned


class PromptsStage:
    """One project's prompts: generated, edited, saved."""

    def __init__(self, folder: Path, file: Path | None = None) -> None:
        self.folder = Path(folder)
        # Where the batch is kept: the project's prompts.json, or a generate tab's own (tabs.py).
        self.file = Path(file) if file else state_file(self.folder, "prompts.json")
        self.prompts: list[dict] = []
        self.request: dict = {}
        self._load_existing()

    def _load_existing(self) -> None:
        # A prompts.json left by an earlier session opens
        # straight into the stage, so a project resumes where it left off.
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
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
                "image": clean_image(source.get("image")),
            }

    @staticmethod
    def _clean(index: int, item: dict) -> dict:
        cleaned = {
            "index": index,
            "label": str(item.get("label", f"Variation {index + 1}")),
            "prompt": str(item.get("prompt", "")),
            "axes": list(item.get("axes", [])),
        }
        # A song's words (a music pipeline sings them); only written when the prompt has some.
        lyrics = item.get("lyrics")
        if isinstance(lyrics, str) and lyrics.strip():
            cleaned["lyrics"] = lyrics[:MAX_LYRICS]
        # Only written when set, so a batch the writer made reads exactly as before.
        if item.get("yours") is True:
            cleaned["yours"] = True
        # The saved prompt in the library this one was inserted from or written as a variation of.
        library_id = item.get("from_library")
        if isinstance(library_id, str) and 0 < len(library_id) <= 8:
            cleaned["from_library"] = library_id
        source = clean_source(item.get("source"))
        if source:
            cleaned["source"] = source
        refine = clean_refine(item.get("refine"))
        if refine and (refine["rounds"] or refine["target"] or refine["picture"]):
            cleaned["refine"] = refine
        return cleaned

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
        existing: list[dict] | None = None,
        nudge: str | None = None,
        parent: str | None = None,
        song: str | None = None,
        model: str,
        base_url: str,
        temperature: float,
        prompts: Render,
        on_partial=None,
        on_phase=None,
        should_stop=None,
    ) -> dict:
        """Ask the model for a batch and hold it.

        ``prompts`` renders the model prompts: the ``forge.*`` pieces of prompt-forge's system
        prompt, and ``song.rules`` (a variant per song mode).

        The callbacks pass straight to prompt-forge. A run that was stopped or cut
        off keeps the prompts that arrived and says so under ``incomplete``.

        With ``existing`` (the prompts to keep, as the page holds them) the batch
        becomes those followed by the new ones, and the writer is told not to repeat
        them; without it the batch is replaced. ``nudge`` is a one-off instruction
        for this call, such as what to change in a prompt being rewritten. It is
        not remembered as one of the batch's rules. ``parent`` is the library prompt the
        anchor came from: every prompt written now is marked as a variation of it
        (``from_library``), so saving them to the library files them under it. ``song`` is
        the music writer's mode (an idea needs no word), kept with the batch's settings.
        """
        kept = None if existing is None else [self._clean(i, p) for i, p in enumerate(existing)]
        song_rules = prompts("song.rules", song or None)
        asked = (
            "\n".join(part for part in (rules, song_rules, (nudge or "").strip()) if part) or None
        )
        # The target is a built-in forge or one imported (forges.py); an imported one has no
        # model prompt, so its own contract is its words.
        try:
            manifest = generate_variations(
                anchor=anchor,
                idea=idea,
                count=count,
                target_model=target_model,
                axes=tuple(axes),
                rules=asked,
                existing=tuple(p["prompt"] for p in kept or ()),
                model=model,
                base_url=base_url,
                temperature=temperature,
                client=completer,
                on_partial=on_partial,
                on_phase=on_phase,
                should_stop=should_stop,
                parts=forge_parts(prompts),
                forges=loaded_forges(),
            )
        except ForgeError as error:
            raise invalid_from(error) from None
        written = (
            [{**p, "from_library": parent} for p in manifest["prompts"]]
            if parent
            else manifest["prompts"]
        )
        self.prompts = [self._clean(i, p) for i, p in enumerate([*(kept or []), *written])]
        # The rules stay the batch's own; a nudge was for this call only.
        self.request = {
            **manifest["settings"],
            "rules": (rules or "").strip() or None,
            **({"song": song} if song else {}),
            "anchor": anchor,
            "idea": idea,
            # A new batch is still made from the picture its anchor came from.
            "image": self.request.get("image"),
        }
        result = {**self.payload(), "added": len(written)}
        if manifest.get("incomplete"):
            # prompt-forge says why in words; the answer's error is the one Error shape.
            incomplete = dict(manifest["incomplete"])
            if isinstance(incomplete.get("error"), str):
                incomplete["error"] = error_body("write.failed", incomplete["error"])
            result["incomplete"] = incomplete
        return result

    def add_written(self, written: list[dict], existing: list[dict] | None) -> dict:
        """Put prompts written elsewhere (clip prompts from pictures) after ``existing``.

        ``existing`` is the batch as the page holds it, as for :meth:`generate`; None
        replaces the batch. The anchor and the settings stay as they were.
        """
        kept = [] if existing is None else list(existing)
        self.prompts = [self._clean(i, p) for i, p in enumerate([*kept, *written])]
        return {**self.payload(), "added": len(written)}

    def set_prompts(self, prompts: list[dict], image=KEEP) -> dict:
        """Replace the batch with an edited, culled list from the page.

        ``image`` changes the picture the batch was made from; left out, it stays.
        """
        self.prompts = [self._clean(i, p) for i, p in enumerate(prompts)]
        if image is not KEEP:
            self.request = {**self.request, "image": clean_image(image)}
        return self.payload()

    def payload(self) -> dict:
        return {"count": self.count, "request": self.request, "prompts": self.prompts}

    def manifest(self) -> dict:
        """The batch as prompts.json holds it: what save writes and export hands over."""
        if not self.prompts:
            raise Invalid("prompts.nothing_to_save", "there are no prompts to save")
        return self._as_file()

    def _as_file(self) -> dict:
        return {
            "source": {
                "anchor": self.request.get("anchor"),
                "idea": self.request.get("idea"),
                **({"image": self.request["image"]} if self.request.get("image") else {}),
            },
            "settings": {
                k: v for k, v in self.request.items() if k not in ("anchor", "idea", "image")
            },
            "count": self.count,
            "prompts": self.prompts,
        }

    def save(self) -> Path:
        """Write the batch as prompts.json into the project's .asset-workbench folder."""
        manifest = self.manifest()
        output = self.file
        write_atomic(output, json.dumps(manifest, indent=2))
        return output

    def keep(self) -> None:
        """Write the batch as it is now, an empty one too: the page saves as it is edited
        (prompts canvas 2026-10-31), so what was typed survives a restart. No activity is
        recorded; that is ``save``'s."""
        write_atomic(self.file, json.dumps(self._as_file(), indent=2))
