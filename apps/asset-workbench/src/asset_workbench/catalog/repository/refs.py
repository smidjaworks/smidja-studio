"""A character's gallery, row by row: the link a picture is, what it is (its role) and its
caption; and the checks a role and a caption pass before they are kept."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TypedDict

from sprite_workbench.web.errors import Invalid

from ..db import CharacterRef
from ..vocab import CAPTION_MAX, DRAWN_FROM, REF_ROLES


class RefRow(TypedDict):
    id: str
    kind: str
    ref: str
    project: str | None
    role: str
    caption: str


def ref_row(ref: CharacterRef) -> RefRow:
    """A picture of the gallery as the catalog answers it: a link with its id, role and caption."""
    return {
        "id": ref.id,
        "kind": ref.kind,
        "ref": ref.ref,
        "project": ref.project,
        "role": ref.role,
        "caption": ref.caption,
    }


def ref_key(kind: str | None, ref: str | None, project: str | None) -> tuple[str, str, str | None]:
    """What makes two pictures of a gallery the same one: a library entry has no project."""
    return (kind or "", ref or "", None if kind == "library" else (project or None))


def checked_role(role: str) -> str:
    if role not in REF_ROLES:
        raise Invalid(
            "catalog.reference_role",
            "a picture is {roles}, not {role}",
            roles=", ".join(REF_ROLES),
            role=role,
        )
    return role


def checked_caption(caption: str) -> str:
    said = " ".join(caption.split())
    if len(said) > CAPTION_MAX:
        raise Invalid(
            "catalog.reference_caption", "a caption is at most {max} characters", max=CAPTION_MAX
        )
    return said


def is_drawn_from(link: Mapping[str, object]) -> bool:
    """Whether a picture of the gallery is one a render may start from: a reference (a link that
    says no role is one)."""
    return link.get("role", DRAWN_FROM) == DRAWN_FROM
