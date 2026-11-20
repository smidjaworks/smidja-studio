"""The story's reads and validated writes: acts, quests, steps, who is in a step, relations.

Mixed into ``CatalogRepository`` (it uses the session, ``_get`` and ``_flush`` from there), so the
story is read with the rest of the catalog in one ``load()`` and saved in the same transaction.
Nothing here derives anything: what a step owes, a quest's status and the map's edges are
``features/catalog/story.py``'s, worked out from the plain rows.
"""

from __future__ import annotations

import json

from sqlalchemy import delete
from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Invalid, Missing

from ..db import Area, Character
from ..db.base import now
from ..db.story import (
    LINE_KINDS,
    QUEST_KINDS,
    STAGINGS,
    STATE_WHATS,
    STEP_STATES,
    Act,
    Dialog,
    DialogLine,
    Quest,
    QuestRelation,
    QuestStep,
    QuestStepWho,
)
from .mapper import next_position, row
from .part import RepositoryPart

MAX_FLAG = 60
MAX_FLAGS = 20
MAX_WHO = 12
MAX_GOAL = 2000
MAX_SUMMARY = 4000
MAX_LABEL = 80
MAX_WORDS = 2000
MAX_NAME = 120
MAX_EXPRESSION = 60
MAX_CUE = 120
MAX_CONDITION = 160
MAP_REACH = 100_000


def _text(data: dict, key: str, most: int, what: str) -> str:
    value = str(data.get(key) or "").strip()
    if len(value) > most:
        raise Invalid("story.too_long", "{what} is at most {max} characters", what=what, max=most)
    return value


def _flags(value, what: str) -> list[str]:
    """Flag names, each a line of words, no repeats, in the order given."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise Invalid("story.flags_not_list", "{what} is a list of flag names", what=what)
    out: list[str] = []
    for raw in value:
        name = " ".join(str(raw or "").split())
        if not name:
            continue
        if len(name) > MAX_FLAG:
            raise Invalid(
                "story.too_long", "{what} is at most {max} characters", what="a flag", max=MAX_FLAG
            )
        if name not in out:
            out.append(name)
    if len(out) > MAX_FLAGS:
        raise Invalid("story.too_many", "at most {max} {things}", max=MAX_FLAGS, things=what)
    return out


def _one_of(value, allowed, what: str):
    if value not in allowed:
        raise Invalid(
            "catalog.not_one_of",
            "{field} must be one of {allowed}",
            field=what,
            allowed=", ".join(allowed),
        )
    return value


def _map_coordinate(value, what: str) -> int | None:
    if value is None:
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise Invalid("catalog.not_whole", "{field} must be a whole number", field=what) from None
    if not -MAP_REACH <= number <= MAP_REACH:
        raise Invalid(
            "catalog.out_of_range",
            "{field} is between {low} and {high}",
            field=what,
            low=-MAP_REACH,
            high=MAP_REACH,
        )
    return number


def _loads(text: str) -> list[str]:
    try:
        loaded = json.loads(text or "[]")
    except ValueError:
        return []
    return [str(x) for x in loaded] if isinstance(loaded, list) else []


class StoryRepository(RepositoryPart):
    """The story's part of the catalog repository (a mixin; see the module)."""

    # ---- reading ---------------------------------------------------------------------

    def _step_row(self, step: QuestStep, who: list[str]) -> dict:
        data = row(step)
        data["needs"] = _loads(data["needs"])
        data["gives"] = _loads(data["gives"])
        data["who"] = who
        return data

    def story_rows(self) -> dict:
        """``acts`` in order, ``quests`` in order with their ``steps`` (each with ``who``, the
        character ids in order), and ``quest_relations``."""
        s = self._s
        who: dict[str, list[str]] = {}
        for link in s.exec(select(QuestStepWho).order_by(col(QuestStepWho.position))).all():
            who.setdefault(link.step_id, []).append(link.character_id)
        steps: dict[str, list[dict]] = {}
        for step in s.exec(
            select(QuestStep).order_by(col(QuestStep.position), col(QuestStep.created))
        ).all():
            steps.setdefault(step.quest_id, []).append(self._step_row(step, who.get(step.id, [])))
        return {
            "acts": [
                row(a)
                for a in s.exec(select(Act).order_by(col(Act.position), col(Act.created))).all()
            ],
            "quests": [
                row(q, steps=steps.get(q.id, []))
                for q in s.exec(
                    select(Quest).order_by(col(Quest.position), col(Quest.created))
                ).all()
            ],
            "quest_relations": [row(r) for r in s.exec(select(QuestRelation)).all()],
            "dialogs": self.dialog_rows(),
        }

    # ---- acts ------------------------------------------------------------------------

    def save_act(self, data: dict) -> dict:
        if data.get("id"):
            item = self._get(Act, data["id"], "act")
            if "name" in data:
                item.name = self._act_name(data)
        else:
            given_name = self._act_name(data)
            item = Act(name=given_name, position=next_position(self._s.exec(select(Act)).all()))
        if "notes" in data:
            item.notes = _text(data, "notes", MAX_SUMMARY, "the notes")
        item.updated = now()
        self._s.add(item)
        self._flush("act", item.name)
        return row(item)

    def _act_name(self, data: dict) -> str:
        name = " ".join(str(data.get("name") or "").split())
        if not name:
            raise Invalid("catalog.no_name", "a {what} needs a name", what="act")
        if len(name) > 120:
            raise Invalid(
                "story.too_long", "{what} is at most {max} characters", what="a name", max=120
            )
        return name

    def remove_act(self, act_id: str) -> None:
        self._s.delete(self._get(Act, act_id, "act"))
        self._flush("act")

    def reorder_acts(self, ids: list[str]) -> None:
        known = {a.id: a for a in self._s.exec(select(Act)).all()}
        if set(ids) != set(known) or len(ids) != len(known):
            raise Invalid("catalog.order_incomplete", "the order must name every act once")
        for position, act_id in enumerate(ids):
            known[act_id].position = position

    # ---- quests ----------------------------------------------------------------------

    def _default_act(self) -> Act:
        """The first act, made as "act 1" when the story has none yet."""
        found = self._s.exec(select(Act).order_by(col(Act.position), col(Act.created))).first()
        if found is None:
            found = Act(name="act 1", position=0)
            self._s.add(found)
            self._flush("act", found.name)
        return found

    def save_quest(self, data: dict) -> dict:
        if data.get("id"):
            item = self._get(Quest, data["id"], "quest")
            if "name" in data:
                item.name = self._quest_name(data)
            if data.get("act_id") and data["act_id"] != item.act_id:
                self._get(Act, data["act_id"], "act")
                item.act_id = data["act_id"]
                item.position = next_position(self._quests_of(item.act_id))
        else:
            act_id = data.get("act_id") or self._default_act().id
            self._get(Act, act_id, "act")
            item = Quest(
                act_id=act_id,
                name=self._quest_name(data),
                position=next_position(self._quests_of(act_id)),
            )
        if "kind" in data:
            item.kind = _one_of(data["kind"], QUEST_KINDS, "kind")
        if "summary" in data:
            item.summary = _text(data, "summary", MAX_SUMMARY, "the summary")
        if "map_x" in data:
            item.map_x = _map_coordinate(data["map_x"], "map_x")
        if "map_y" in data:
            item.map_y = _map_coordinate(data["map_y"], "map_y")
        item.updated = now()
        self._s.add(item)
        self._flush("quest", item.name)
        return row(item)

    def _quest_name(self, data: dict) -> str:
        name = " ".join(str(data.get("name") or "").split())
        if not name:
            raise Invalid("catalog.no_name", "a {what} needs a name", what="quest")
        if len(name) > 120:
            raise Invalid(
                "story.too_long", "{what} is at most {max} characters", what="a name", max=120
            )
        return name

    def _quests_of(self, act_id: str) -> list[Quest]:
        return list(self._s.exec(select(Quest).where(Quest.act_id == act_id)).all())

    def remove_quest(self, quest_id: str) -> None:
        self._s.delete(self._get(Quest, quest_id, "quest"))
        self._flush("quest")

    def reorder_quests(self, act_id: str, ids: list[str]) -> None:
        self._get(Act, act_id, "act")
        known = {q.id: q for q in self._quests_of(act_id)}
        if set(ids) != set(known) or len(ids) != len(known):
            raise Invalid("catalog.order_incomplete", "the order must name every quest once")
        for position, quest_id in enumerate(ids):
            known[quest_id].position = position

    # ---- steps -----------------------------------------------------------------------

    def save_step(self, data: dict) -> dict:
        if data.get("id"):
            item = self._get(QuestStep, data["id"], "step")
        else:
            quest_id = str(data.get("quest_id") or "")
            self._get(Quest, quest_id, "quest")
            item = QuestStep(quest_id=quest_id, position=next_position(self._steps_of(quest_id)))
        self._set_step_fields(item, data)
        item.updated = now()
        self._s.add(item)
        self._flush("step")
        who = None
        if data.get("who") is not None:
            who = self._set_who(item.id, data["who"])
        if who is None:
            who = self._who_of(item.id)
        return self._step_row(item, who)

    def _set_step_fields(self, item: QuestStep, data: dict[str, object]) -> None:
        if "goal" in data:
            item.goal = _text(data, "goal", MAX_GOAL, "the goal")
        if "area_id" in data:
            area_id = str(data["area_id"] or "").strip() or None
            if area_id:
                self._get(Area, area_id, "area")
            item.area_id = area_id
        if "staging" in data:
            item.staging = _one_of(data["staging"], STAGINGS, "staging")
        if "state" in data:
            item.state = _one_of(data["state"], STEP_STATES, "state")
        if "needs" in data:
            item.needs = json.dumps(_flags(data["needs"], "flags needed"))
        if "gives" in data:
            item.gives = json.dumps(_flags(data["gives"], "flags given"))

    def _who_of(self, step_id: str) -> list[str]:
        return [
            link.character_id
            for link in self._s.exec(
                select(QuestStepWho)
                .where(QuestStepWho.step_id == step_id)
                .order_by(col(QuestStepWho.position))
            ).all()
        ]

    def _set_who(self, step_id: str, ids) -> list[str]:
        if not isinstance(ids, list):
            raise Invalid("story.flags_not_list", "{what} is a list of flag names", what="who")
        clean: list[str] = []
        for raw in ids:
            character_id = str(raw or "").strip()
            if character_id and character_id not in clean:
                clean.append(character_id)
        if len(clean) > MAX_WHO:
            raise Invalid(
                "story.too_many", "at most {max} {things}", max=MAX_WHO, things="characters"
            )
        for character_id in clean:
            if self._s.get(Character, character_id) is None:
                raise Missing("catalog.missing", "no such {what}", what="character")
        self._s.exec(delete(QuestStepWho).where(col(QuestStepWho.step_id) == step_id))
        for position, character_id in enumerate(clean):
            self._s.add(QuestStepWho(step_id=step_id, character_id=character_id, position=position))
        self._flush("step")
        return clean

    def _steps_of(self, quest_id: str) -> list[QuestStep]:
        return list(self._s.exec(select(QuestStep).where(QuestStep.quest_id == quest_id)).all())

    def remove_step(self, step_id: str) -> None:
        self._s.delete(self._get(QuestStep, step_id, "step"))
        self._flush("step")

    def reorder_steps(self, quest_id: str, ids: list[str]) -> None:
        self._get(Quest, quest_id, "quest")
        known = {st.id: st for st in self._steps_of(quest_id)}
        if set(ids) != set(known) or len(ids) != len(known):
            raise Invalid("catalog.order_incomplete", "the order must name every step once")
        for position, step_id in enumerate(ids):
            known[step_id].position = position

    # ---- relations -------------------------------------------------------------------

    def save_relation(self, data: dict) -> dict:
        from_id, to_id = str(data.get("from_id") or ""), str(data.get("to_id") or "")
        if from_id == to_id:
            raise Invalid("story.relation_to_itself", "a quest cannot relate to itself")
        self._get(Quest, from_id, "quest")
        self._get(Quest, to_id, "quest")
        item = self._s.exec(
            select(QuestRelation).where(
                QuestRelation.from_id == from_id, QuestRelation.to_id == to_id
            )
        ).first() or QuestRelation(from_id=from_id, to_id=to_id)
        if "label" in data:
            item.label = _text(data, "label", MAX_LABEL, "the label")
        self._s.add(item)
        self._flush("relation")
        return row(item)

    def remove_relation(self, relation_id: str) -> None:
        self._s.delete(self._get(QuestRelation, relation_id, "relation"))
        self._flush("relation")

    # ---- dialogs ---------------------------------------------------------------------

    def _line_row(self, line: DialogLine) -> dict:
        data = row(line)
        data["gives"] = _loads(data["gives"])
        return data

    def _lines_of(self, dialog_id: str) -> list[DialogLine]:
        return list(
            self._s.exec(
                select(DialogLine)
                .where(DialogLine.dialog_id == dialog_id)
                .order_by(col(DialogLine.position), col(DialogLine.created))
            ).all()
        )

    def dialog_rows(self) -> list[dict]:
        """Every dialog with its ``lines`` in order, oldest dialog first."""
        lines: dict[str, list[dict]] = {}
        for line in self._s.exec(
            select(DialogLine).order_by(col(DialogLine.position), col(DialogLine.created))
        ).all():
            lines.setdefault(line.dialog_id, []).append(self._line_row(line))
        return [
            row(d, lines=lines.get(d.id, []))
            for d in self._s.exec(select(Dialog).order_by(col(Dialog.created))).all()
        ]

    def save_dialog(self, data: dict) -> dict:
        """Make a step's dialog (named after its goal unless a name is given), or rename one."""
        if data.get("id"):
            item = self._get(Dialog, data["id"], "dialog")
            if "name" in data:
                item.name = self._dialog_name(data)
                self._rename_jumps(item.id, item.name)
        else:
            step = self._get(QuestStep, str(data.get("step_id") or ""), "step")
            if self._s.exec(select(Dialog).where(Dialog.step_id == step.id)).first():
                raise Invalid("story.dialog.exists", "this step already has a dialog")
            name = " ".join(str(data.get("name") or "").split()) or step.goal[:MAX_NAME].strip()
            item = Dialog(step_id=step.id, name=name or "dialog")
            if len(item.name) > MAX_NAME:
                raise Invalid(
                    "story.too_long",
                    "{what} is at most {max} characters",
                    what="a name",
                    max=MAX_NAME,
                )
        item.updated = now()
        self._s.add(item)
        self._flush("dialog", item.name)
        return row(item)

    def _dialog_name(self, data: dict) -> str:
        name = " ".join(str(data.get("name") or "").split())
        if not name:
            raise Invalid("catalog.no_name", "a {what} needs a name", what="dialog")
        if len(name) > MAX_NAME:
            raise Invalid(
                "story.too_long", "{what} is at most {max} characters", what="a name", max=MAX_NAME
            )
        return name

    def remove_dialog(self, dialog_id: str) -> None:
        self._s.delete(self._get(Dialog, dialog_id, "dialog"))
        self._flush("dialog")

    def _character_named(self, name: str) -> str | None:
        wanted = " ".join(name.split()).casefold()
        for who in self._s.exec(select(Character)).all():
            if " ".join(who.name.split()).casefold() == wanted:
                return who.id
        return None

    def _session(self) -> Session:
        """The repository's session, typed: this mixin does not declare what it is mixed into."""
        session: Session = getattr(self, "_s")  # noqa: B009 -- the attribute is CatalogRepository's
        return session

    def _speaker_of(self, line: DialogLine) -> str | None:
        """The character a line's speaker is: the one it is linked to while the name written is
        still that character's (two characters may share a name), else whoever is named so."""
        session = self._session()
        wanted = " ".join(line.speaker.split()).casefold()
        linked = session.get(Character, line.speaker_id) if line.speaker_id else None
        if linked is not None and " ".join(linked.name.split()).casefold() == wanted:
            return linked.id
        return self._character_named(line.speaker)

    # ---- a rename carried into the lines ---------------------------------------------

    def rename_speaker(self, character_id: str, name: str) -> None:
        """A character was renamed: every line it speaks is written with the new name, so the
        line reads right and its next edit still matches the character."""
        session = self._session()
        for line in session.exec(
            select(DialogLine).where(DialogLine.speaker_id == character_id)
        ).all():
            line.speaker = name[:MAX_NAME]
            session.add(line)

    def rename_background(self, old: str, name: str) -> None:
        """An area was renamed: every background line that named it names it still. A line knows
        its area by name (area names are unique), so the name is what is carried."""
        session = self._session()
        wanted = " ".join(old.split()).casefold()
        for line in session.exec(
            select(DialogLine).where(DialogLine.kind == "state", DialogLine.what == "background")
        ).all():
            if " ".join(line.text.split()).casefold() == wanted:
                line.text = name
                session.add(line)

    def _rename_jumps(self, dialog_id: str, name: str) -> None:
        """A dialog was renamed: every jump that goes to it is written with the new name."""
        session = self._session()
        for line in session.exec(
            select(DialogLine).where(DialogLine.kind == "jump", DialogLine.target == dialog_id)
        ).all():
            line.text = name
            session.add(line)

    def _dialog_named(self, name: str, not_this: str) -> str | None:
        wanted = " ".join(name.split()).casefold()
        for dialog in self._s.exec(select(Dialog).order_by(col(Dialog.created))).all():
            if dialog.id != not_this and " ".join(dialog.name.split()).casefold() == wanted:
                return dialog.id
        return None

    def save_line(self, data: dict) -> dict:
        """Make a line of ``dialog_id`` (at the end, or right after the line ``after``), or change
        one. The fields come parsed (``services/dialog_script.parse``): a ``kind`` sent brings
        every field of the row with it; ``map_x``/``map_y`` place the block the row starts."""
        if data.get("id"):
            item = self._get(DialogLine, data["id"], "line")
        else:
            dialog = self._get(Dialog, str(data.get("dialog_id") or ""), "dialog")
            item = DialogLine(
                dialog_id=dialog.id, position=next_position(self._lines_of(dialog.id))
            )
        if "kind" in data:
            self._set_line_kind(item, data)
        if "map_x" in data:
            item.map_x = _map_coordinate(data["map_x"], "map_x")
        if "map_y" in data:
            item.map_y = _map_coordinate(data["map_y"], "map_y")
        item.updated = now()
        self._s.add(item)
        self._flush("line")
        after = str(data.get("after") or "")
        if after and not data.get("id"):
            self._place_after(item, after)
        return self._line_row(item)

    def _place_after(self, item: DialogLine, after: str) -> None:
        ordered = [ln for ln in self._lines_of(item.dialog_id) if ln.id != item.id]
        at = next((i for i, ln in enumerate(ordered) if ln.id == after), None)
        if at is None:
            raise Missing("catalog.missing", "no such {what}", what="line")
        ordered.insert(at + 1, item)
        for position, line in enumerate(ordered):
            line.position = position
        self._flush("line")

    def _set_line_kind(self, item: DialogLine, data: dict[str, object]) -> None:
        """A ``kind`` sent brings every field of the row with it."""
        kind = _one_of(data["kind"], LINE_KINDS, "kind")
        said = kind == "say"
        item.kind = kind
        item.speaker = _text(data, "speaker", MAX_NAME, "a name") if said else ""
        item.expression = _text(data, "expression", MAX_EXPRESSION, "an expression") if said else ""
        item.cue = _text(data, "cue", MAX_CUE, "a cue") if said else ""
        item.what = _one_of(data.get("what"), STATE_WHATS, "what") if kind == "state" else ""
        item.text = _text(data, "text", MAX_WORDS, "a line") if kind != "end" else ""
        item.condition = (
            _text(data, "condition", MAX_CONDITION, "a condition")
            if kind in ("choice", "jump")
            else ""
        )
        item.gives = json.dumps(_flags(data.get("gives"), "flags given")) if kind == "end" else "[]"
        if said and not item.speaker:
            raise Invalid("catalog.no_name", "a {what} needs a name", what="speaker")
        item.speaker_id = self._speaker_of(item) if said else None
        if kind == "choice":
            item.target = _text(data, "target", MAX_NAME, "a label")
        elif kind == "jump":
            item.target = self._dialog_named(item.text, item.dialog_id) or ""
        else:
            item.target = ""

    def remove_line(self, line_id: str) -> None:
        self._s.delete(self._get(DialogLine, line_id, "line"))
        self._flush("line")

    def reorder_lines(self, dialog_id: str, ids: list[str]) -> None:
        self._get(Dialog, dialog_id, "dialog")
        known = {ln.id: ln for ln in self._lines_of(dialog_id)}
        if set(ids) != set(known) or len(ids) != len(known):
            raise Invalid("catalog.order_incomplete", "the order must name every line once")
        for position, line_id in enumerate(ids):
            known[line_id].position = position
