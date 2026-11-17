"""A catalog character put to work in a render: its description in front of every prompt, and its
references as the source pictures of a pipeline that starts from one.

The page names a character and which of its references to use; this reads the catalog, copies the
chosen pictures into the project (``references/``, by content, as a described picture is) and hands
the render plain values it can keep: the words to put first and ``ref:<file>`` source ids. A render
interrupted by a restart resumes from those, whatever happens to the catalog meanwhile.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from sprite_workbench.web.errors import Invalid, Missing

from ...catalog.repository.refs import is_drawn_from
from ...model_prompts import Render
from ...services.references import library_origin, remember_origin, store_reference
from .palette_use import SLOT, resolved_palette

REF_PREFIX = "ref:"


class CharacterUse(BaseModel):
    id: str
    # Ids of the character's library references to start from; none leaves the pictures out.
    references: list[str] = Field(default_factory=list, max_length=16)
    # Put the character's description in front of every prompt.
    describe: bool = False


def _usable(link: Mapping[str, object], chosen: list[str]) -> bool:
    """Whether a picture of the character's gallery may start this render: a library reference
    the page chose. Promotional and concept art is never sent, even when named."""
    return link["kind"] == "library" and link["ref"] in chosen and is_drawn_from(link)


def apply_character(
    use: CharacterUse,
    *,
    project: Path,
    wanted: list[dict],
    chosen: dict | None,
    snapshot: dict,
    library_entry,
) -> dict:
    """What ``use`` changes in a queue body: ``prompt_prefix``, ``sources`` and ``character``.

    ``wanted`` is the pipeline's source-image nodes (``{node, label}``), ``chosen`` the sources the
    page already picked (they win), ``library_entry`` finds a library entry by id.
    """
    character = next((c for c in snapshot["characters"] if c["id"] == use.id), None)
    if character is None:
        raise Missing("character.missing", "no character {id}", id=use.id)
    prefix = None
    if use.describe:
        prefix = " ".join(character.get("description", "").split())
        if not prefix:
            raise Invalid(
                "character.no_description",
                "{name} has no description to put in front of the prompts",
                name=character["name"],
            )
    sources = {
        node: pick for node, pick in (chosen or {}).items() if pick
    }  # a node left empty is the references'
    if use.references:
        files: list[str] = []
        for link in character.get("references", []):
            if not _usable(link, use.references):
                continue
            entry = library_entry(link["ref"])
            if entry is None or not Path(entry["file"]).is_file():
                raise Invalid(
                    "character.reference_gone",
                    "a reference of {name} is no longer on disk",
                    name=character["name"],
                )
            file = Path(entry["file"])
            stored = store_reference(project, file.read_bytes(), file.suffix)
            remember_origin(project, stored, library_origin(entry))
            files.append(REF_PREFIX + stored.split("/", 1)[1])
        if not files:
            raise Invalid(
                "character.references_not_theirs",
                "none of the chosen references belong to {name}",
                name=character["name"],
            )
        if not wanted:
            raise Invalid(
                "character.references_unused",
                "this pipeline starts from no picture, so the references cannot be used; "
                "use the description instead",
            )
        for position, source in enumerate(wanted):
            sources.setdefault(source["node"], files[position % len(files)])
    return {
        "prompt_prefix": prefix,
        "sources": sources or None,
        "character": {"id": character["id"], "name": character["name"]},
    }


def resolved_body(body: dict, *, studio, comfy, catalog, gallery, prompts: Render) -> dict:
    """A queue body with its ``use_character`` and ``use_palette`` (if any) turned into the plain values
    the render keeps: ``prompt_prefix``, ``prompt_suffix``, the ``sources``, ``character`` and ``snap``.
    Any other body is returned as it came."""
    use = body.get("use_character")
    plain = {k: v for k, v in body.items() if k != "use_character"}
    if use:
        try:
            use = CharacterUse.model_validate(use)
        except ValidationError as e:
            raise Invalid(
                "character.use_invalid", "use_character: {reason}", reason=e.errors()[0].get("msg")
            ) from None
        # The pipeline's "palette" picture is the palette's, never a character reference's; and a
        # reference slot beside the picture to edit is left to the person, so only the picture
        # to edit is filled.
        wanted = [
            w
            for w in studio.generate.sources(
                comfy.resolve_workflow(plain["workflow"], studio.folder)
            )
            if not SLOT.search(w.get("label") or "") and w.get("role") != "reference"
        ]
        plain = {
            **plain,
            **apply_character(
                use,
                project=studio.folder,
                wanted=wanted,
                chosen=plain.get("sources"),
                snapshot=catalog.snapshot(),
                library_entry=gallery.entry,
            ),
        }
    return resolved_palette(plain, studio=studio, comfy=comfy, prompts=prompts)
