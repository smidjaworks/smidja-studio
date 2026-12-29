"""The story place: acts, quests and their steps, what each still needs from the catalog, and the
map of how the quests hang together (story canvas 2026-10-29: 1D outline + card, 1E map, 2D the
row unfolds, 2B steps from free writing), and a step's dialog: its lines as a screenplay, the
flow read from them (3E).

Reads answer for the whole catalog; no project needs to be open. Writes are a ``save`` and a
``remove`` per kind, and a ``reorder`` where the order is the person's. The screen, the export
and the languages are later steps of the same canvas.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from sprite_workbench.web.errors import Missing

from .... import model_prompts
from ....catalog.models import (
    ActBody,
    ActOrderBody,
    DialogBody,
    DialogLineBody,
    LineOrderBody,
    QuestBody,
    QuestOrderBody,
    QuestRelationBody,
    QuestStepBody,
    StepOrderBody,
    StorySentenceBody,
)
from ....services.gallery_service import GalleryService
from ....services.llm_service import LlmService
from ....services.registry import Registry
from ....web.deps import get_catalog, get_catalog_writer, get_gallery, get_llm, get_registry
from ....web.leaving import Leaving, working_until_left
from ....web.wire import IdBody
from .. import story
from ..catalog_links import link_check
from ..catalog_service import CatalogService
from ..dialog_script import format_line, parse
from ..story_character import CharacterStory, character_view
from ..story_writer import resolved, steps_from_sentence

router = APIRouter(prefix="/story")


def _snapshot(service: CatalogService, registry: Registry, gallery: GalleryService) -> dict:
    """The catalog with its links checked, so a portrait or a background counts only when its
    picture is there."""
    return service.snapshot(link_check(registry, gallery))


@router.get("/overview.json")
def overview(
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """The outline: acts in order with their quests (status, steps, what is owed), the counts, and
    the areas, characters and flags the pickers offer."""
    return story.overview(_snapshot(service, registry, gallery))


@router.get("/quest.json")
def quest(
    quest: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """One quest as its card reads it: steps with where and who resolved and what each owes, the
    flags it needs and gives and from or to whom, its neighbours in the outline."""
    return story.quest_view(_snapshot(service, registry, gallery), quest)


@router.get("/map.json")
def map_view(
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """The map: a lane per act, a node per quest, the edges the flags make, the hand relations,
    and the flags nobody gives."""
    return story.map_view(_snapshot(service, registry, gallery))


@router.get("/character.json", response_model=None)
def character(
    character: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> CharacterStory:
    """Where one character is in the story: the quests with a step that names it (every step,
    the ones it is in marked), the dialogs it speaks in with its own lines and what each owes,
    and the counts."""
    return character_view(_snapshot(service, registry, gallery), character)


# ---- acts ------------------------------------------------------------------------------------


@router.post("/acts/save")
def save_act(body: ActBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Make an act, or change one (an ``id``), keeping every field the body leaves out."""
    return service.save_act(body.model_dump(exclude_unset=True))


@router.post("/acts/remove")
def remove_act(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Remove an act and its quests."""
    service.remove_act(body.id)
    return {"removed": body.id}


@router.post("/acts/reorder")
def reorder_acts(body: ActOrderBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Set the acts' order; the list must name every act once."""
    service.reorder_acts(body.ids)
    return {"ids": body.ids}


# ---- quests ----------------------------------------------------------------------------------


@router.post("/quests/save")
def save_quest(body: QuestBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Make a quest (in ``act_id``, or the first act, made as *act 1* when there is none), or
    change one: its name, kind, summary, act, or where it sits on the map."""
    return service.save_quest(body.model_dump(exclude_unset=True))


@router.post("/quests/remove")
def remove_quest(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Remove a quest, its steps and its relations."""
    service.remove_quest(body.id)
    return {"removed": body.id}


@router.post("/quests/reorder")
def reorder_quests(
    body: QuestOrderBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    """Set the order of an act's quests; the list must name every quest of the act once."""
    service.reorder_quests(body.act_id, body.ids)
    return {"act_id": body.act_id, "ids": body.ids}


# ---- steps -----------------------------------------------------------------------------------


@router.post("/steps/save")
def save_step(body: QuestStepBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Make a step of ``quest_id``, or change one: goal, where, who, staging, state, needs, gives.
    A list sent replaces the step's; one left out is kept."""
    return service.save_step(body.model_dump(exclude_unset=True))


@router.post("/steps/remove")
def remove_step(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Remove a step."""
    service.remove_step(body.id)
    return {"removed": body.id}


@router.post("/steps/reorder")
def reorder_steps(
    body: StepOrderBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    """Set the order of a quest's steps; the list must name every step of the quest once."""
    service.reorder_steps(body.quest_id, body.ids)
    return {"quest_id": body.quest_id, "ids": body.ids}


@router.post("/steps/from-sentence")
async def steps_from_writing(
    body: StorySentenceBody,
    request: Request,
    service: CatalogService = Depends(get_catalog),
    llm: LlmService = Depends(get_llm),
) -> dict:
    """Steps written by the writer's model from a few sentences about the quest, with the places
    and characters it named turned into the catalog's ids where they match. Saves nothing: the
    page saves the steps that are ticked. A page that leaves is not waited for: what the model
    then answers is dropped."""

    def write(_leaving: Leaving) -> dict:
        return _steps_from_writing(body, service, llm)

    return await working_until_left(request, write)


def _steps_from_writing(body: StorySentenceBody, service: CatalogService, llm: LlmService) -> dict:
    snapshot = service.snapshot()
    quest = next((q for q in snapshot["quests"] if q["id"] == body.quest_id), None)
    if quest is None:
        raise Missing("catalog.missing", "no such {what}", what="quest")
    context = {
        "quest": quest["name"],
        "steps": [st["goal"] for st in quest.get("steps", []) if st["goal"]],
        "characters": [c["name"] for c in snapshot["characters"]],
        "areas": [a["name"] for a in snapshot["areas"]],
        "flags": story.flags(snapshot),
    }
    completer = llm.completer(use="story.steps")
    with llm.explaining():
        written = steps_from_sentence(
            completer, body.sentence, context, prompts=model_prompts.render
        )
    return {"steps": resolved(written["steps"], snapshot["areas"], snapshot["characters"])}


# ---- relations -------------------------------------------------------------------------------


@router.post("/relations/save")
def save_relation(
    body: QuestRelationBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    """Relate two quests by hand (one relation per pair, in that direction), with a word on it."""
    return service.save_relation(body.model_dump(exclude_unset=True))


@router.post("/relations/remove")
def remove_relation(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Remove a relation."""
    service.remove_relation(body.id)
    return {"removed": body.id}


# ---- dialogs -----------------------------------------------------------------------------------


@router.get("/dialog.json")
def dialog(
    dialog: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """One dialog as its page reads it: its step, quest and act; its lines in order, each with its
    text, its speaker resolved and what it owes; the flow read from the lines; what the dialog
    owes; the characters and the other dialogs."""
    return story.dialog_view(_snapshot(service, registry, gallery), dialog)


@router.post("/dialogs/save")
def save_dialog(body: DialogBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Make the dialog of ``step_id`` (one per step; named after the step's goal unless ``name`` is
    given), or rename one (an ``id``)."""
    return service.save_dialog(body.model_dump(exclude_unset=True))


@router.post("/dialogs/remove")
def remove_dialog(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Remove a dialog and its lines."""
    service.remove_dialog(body.id)
    return {"removed": body.id}


@router.post("/lines/save")
def save_line(body: DialogLineBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Make a line of ``dialog_id`` from its ``text`` (at the end, or right ``after`` a line), or
    change one (an ``id``): its ``text`` read again, or where its block sits on the flow. The text
    is one row of the screenplay: ``Name (expression) [cue]: words``, ``♪`` ``▣`` ``🔊`` a state
    change, ``‣`` a choice, ``==`` a label, ``→`` a jump, ``ends``."""
    data = body.model_dump(exclude_unset=True)
    if "text" in data:
        data.update(parse(data.pop("text")))
    made = service.save_line(data)
    return {**made, "text_line": format_line(made)}


@router.post("/lines/remove")
def remove_line(body: IdBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """Remove a line."""
    service.remove_line(body.id)
    return {"removed": body.id}


@router.post("/lines/reorder")
def reorder_lines(
    body: LineOrderBody, service: CatalogService = Depends(get_catalog_writer)
) -> dict:
    """Set the order of a dialog's lines; the list must name every line of the dialog once."""
    service.reorder_lines(body.dialog_id, body.ids)
    return {"dialog_id": body.dialog_id, "ids": body.ids}
