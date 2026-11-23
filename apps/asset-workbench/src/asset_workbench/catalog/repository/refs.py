"""A character's gallery, row by row: the link a picture is, what it is (its role) and its
caption; and the checks a role and a caption pass before they are kept."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Invalid

from ..db import CharacterRef
from ..vocab import CAPTION_MAX, DRAWN_FROM, REF_ROLES
from .mapper import link_of

if TYPE_CHECKING:
    from .framesets import SetLinks


class RefRow(TypedDict):
    id: str
    kind: str
    ref: str
    project: str | None
    set_id: NotRequired[str | None]
    version: NotRequired[int | None]
    removed: NotRequired[bool]
    role: str
    caption: str


def ref_row(ref: CharacterRef, sets: SetLinks | None = None) -> RefRow:
    """A picture of the gallery as the catalog answers it: a link with its id, role and caption
    (a frame set kept by id answered as it is now, through ``sets``)."""
    link = link_of(ref.kind, ref.ref, ref.project, ref.set_id, ref.version)
    held = sets.fill(link) if link is not None and sets is not None else link
    return cast(RefRow, {"id": ref.id, **(held or {}), "role": ref.role, "caption": ref.caption})


def ref_key(
    kind: str | None, ref: str | None, project: str | None, set_id: str | None = None
) -> tuple[str, str, str | None]:
    """What makes two pictures of a gallery the same one: a library entry has no project, a
    frame set kept by id is its id."""
    if kind == "frameset" and set_id:
        return (kind, set_id, None)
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
