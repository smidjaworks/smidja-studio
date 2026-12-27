"""A dialog's screenplay: one row of text is one line, and the flow is read from the rows.

The grammar a row is written in (story canvas 2026-10-29, 3E; ``parse`` reads it, ``format_line``
writes it back the one canonical way, so a row round-trips):

- ``Old Tinker (gruff, wants her gone) [door creak]: Keys are for people who pay their way.`` -- a
  character's words. In brackets the expression, and after its first comma the intent, what they
  want from whoever listens (``(, wants her gone)`` has no expression); in square brackets a sound
  cue. All are optional;
- ``♪ tense theme`` / ``▣ mill yard`` / ``🔊 door creak`` -- a state change (music, background, a
  sound), ``music:``, ``background:`` (``bg:``) and ``sound:`` (``sfx:``) say the same;
- ``‣ "I'll clear them." → clear if imps cleared`` -- one option of a choice (``>`` or ``-`` also
  start one); ``→ label`` is where it goes (another dialog's name does too; left out, it falls
  through to the next block) and ``if …`` its condition; a run of options is one choice;
- ``== clear`` -- a label, which starts a block;
- ``→ the water runs if imps cleared`` -- a jump into another dialog, by its name;
- ``ends · gives miller's favour, sluice open`` -- the end, with the flags it gives.

The **flow** (``flow``) is blocks and the edges between them: a block is the rows from a label
(or the start) to the next label; its options and jumps are its edges out, and a block that ends
with none of those falls through to the block after it. Nothing here touches the catalog: who a
speaker is and what a line owes are ``features/catalog/story.py``'s.
"""

from __future__ import annotations

import re
from typing import Any

from sprite_workbench.web.errors import Invalid

from ...catalog.repository.story import (
    MAX_CONDITION,
    MAX_CUE,
    MAX_EXPRESSION,
    MAX_FLAG,
    MAX_FLAGS,
    MAX_INTENT,
    MAX_NAME,
    MAX_WORDS,
    within,
)

# A line of a script as the catalog keeps it: its fields depend on its kind.
Line = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- a row takes anything

GLYPHS = {"music": "♪", "background": "▣", "sound": "🔊"}
STATE_PREFIXES = (
    ("♪", "music"),
    ("music:", "music"),
    ("▣", "background"),
    ("background:", "background"),
    ("bg:", "background"),
    ("🔊", "sound"),
    ("sound:", "sound"),
    ("sfx:", "sound"),
)
_LABEL = re.compile(r"^==\s*(.+)$")
_JUMP = re.compile(r"^(?:→|->)\s*(.+)$")
_CHOICE = re.compile(r"^(?:‣|>|-)\s*(.+)$")
_END = re.compile(r"^ends?\b(.*)$", re.IGNORECASE)
_GIVES = re.compile(r"gives?\s+(.+)$", re.IGNORECASE)
# Who says it up to the colon: one inside its brackets is the direction's own.
_SAY = re.compile(r"^((?:[^:(\[]|\([^)]*\)|\[[^\]]*\])+?)\s*:\s*(.*)$")
_SAY_LOOSE = re.compile(r"^([^:]+?)\s*:\s*(.*)$")
_HEAD = re.compile(r"^(.*?)\s*(?:\(([^)]*)\))?\s*(?:\[([^\]]*)\])?$")
_IF = re.compile(r"^(.*?)\s+if\s+(.+)$", re.IGNORECASE)
_ARROW = re.compile(r"^(.*?)\s*(?:→|->)\s*(.+)$")
_QUOTED = re.compile(r'^["“](.*)["”]$')

EMPTY = {
    "kind": "say",
    "speaker": "",
    "expression": "",
    "intent": "",
    "cue": "",
    "what": "",
    "text": "",
    "target": "",
    "condition": "",
    "gives": [],
}


def _split_if(text: str) -> tuple[str, str]:
    found = _IF.match(text)
    if not found:
        return text.strip(), ""
    return found.group(1).strip(), within(found.group(2).strip(), MAX_CONDITION, "a condition")


def _unquote(text: str) -> str:
    found = _QUOTED.match(text.strip())
    return found.group(1).strip() if found else text.strip()


def parse(raw: str) -> dict:
    """The fields a row of text means (every key of ``EMPTY``), or a refusal:
    ``story.line.empty`` for nothing, ``story.line.unknown`` for a row no rule reads."""
    text = " ".join(str(raw or "").split())
    if not text:
        raise Invalid("story.line.empty", "a line needs some words")
    for reader in (_label, _jump, _choice, _end, _state, _say):
        found = reader(text)
        if found is not None:
            return {**EMPTY, **found}
    raise Invalid(
        "story.line.unknown",
        "a line is Name: words, ♪ ▣ 🔊 a state change, ‣ a choice, == a label, → a jump, or ends",
    )


def _label(text: str) -> dict | None:
    if found := _LABEL.match(text):
        return {"kind": "label", "text": within(found.group(1).strip(), MAX_NAME, "a label")}
    return None


def _jump(text: str) -> dict | None:
    if not (found := _JUMP.match(text)):
        return None
    name, condition = _split_if(found.group(1))
    if not name:
        raise Invalid("story.line.unknown", "a jump names the dialog it goes to")
    return {"kind": "jump", "text": within(name, MAX_NAME, "a name"), "condition": condition}


def _choice(text: str) -> dict | None:
    if not (found := _CHOICE.match(text)):
        return None
    rest, condition = _split_if(found.group(1))
    target = ""
    if arrow := _ARROW.match(rest):
        rest, target = arrow.group(1), within(arrow.group(2).strip(), MAX_NAME, "a label")
    words = _unquote(rest)
    if not words:
        raise Invalid("story.line.unknown", "a choice needs the words the player picks")
    return {
        "kind": "choice",
        "text": within(words, MAX_WORDS, "a line"),
        "target": target,
        "condition": condition,
    }


def _end(text: str) -> dict | None:
    if not (found := _END.match(text)):
        return None
    rest = found.group(1).strip(" ·,;")
    gives: list[str] = []
    if rest:
        given = _GIVES.search(rest)
        if not given:
            raise Invalid(
                "story.line.unknown", "after ends comes only what it gives: ends · gives a, b"
            )
        for name in given.group(1).split(","):
            flag = " ".join(name.split())
            if flag and flag not in gives:
                gives.append(within(flag, MAX_FLAG, "a flag"))
    if len(gives) > MAX_FLAGS:
        raise Invalid("story.too_many", "at most {max} {things}", max=MAX_FLAGS, things="flags")
    return {"kind": "end", "gives": gives}


def _state(text: str) -> dict | None:
    lowered = text.lower()
    for prefix, what in STATE_PREFIXES:
        if lowered.startswith(prefix):
            value = text[len(prefix) :].strip()
            if not value:
                raise Invalid("story.line.unknown", "a state change names what it changes to")
            return {"kind": "state", "what": what, "text": within(value, MAX_NAME, "a name")}
    return None


def _say(text: str) -> dict | None:
    if not (found := _SAY.match(text) or _SAY_LOOSE.match(text)):
        return None
    head = _HEAD.match(found.group(1).strip())
    if head is None or not (speaker := head.group(1).strip()):
        raise Invalid("story.line.unknown", "a line starts with who says it: Name: words")
    expression, _, intent = (head.group(2) or "").partition(",")
    return {
        "kind": "say",
        "speaker": within(speaker, MAX_NAME, "a name"),
        "expression": within(expression.strip(), MAX_EXPRESSION, "an expression"),
        "intent": within(intent.strip(), MAX_INTENT, "an intent"),
        "cue": within((head.group(3) or "").strip(), MAX_CUE, "a cue"),
        "text": within(found.group(2).strip(), MAX_WORDS, "a line"),
    }


def format_line(line: Line) -> str:
    """The row's text, the canonical way (what ``parse`` reads back to the same fields)."""
    condition = f" if {line['condition']}" if line.get("condition") else ""
    match line["kind"]:
        case "say":
            return _format_say(line)
        case "state":
            return f"{GLYPHS.get(line['what'], '♪')} {line['text']}"
        case "choice":
            target = f" → {line['target']}" if line.get("target") else ""
            return f"‣ {line['text']}{target}{condition}"
        case "label":
            return f"== {line['text']}"
        case "jump":
            return f"→ {line['text']}{condition}"
        case _:  # the end, and what this does not know
            gives = line.get("gives") or []
            return "ends · gives " + ", ".join(gives) if gives else "ends"


def _format_say(line: Line) -> str:
    head = line["speaker"]
    if line.get("intent"):
        head += f" ({line.get('expression') or ''}, {line['intent']})"
    elif line.get("expression"):
        head += f" ({line['expression']})"
    if line.get("cue"):
        head += f" [{line['cue']}]"
    return f"{head}: {line['text']}".rstrip()


def _block_id(name: str, used: set[str]) -> str:
    out, n = name, 2
    while out in used:
        out = f"{name}#{n}"
        n += 1
    used.add(out)
    return out


def flow(lines: list[dict], dialogs: dict[str, str]) -> dict:
    """The blocks (``nodes``) and ``edges`` of a dialog's lines (each already with ``owed``, a
    list). ``dialogs`` maps the ids of every dialog to its name, for the jumps. A node is
    ``{id, kind: block | jump | missing, label, start, line_id, map_x, map_y, lines, first, last,
    states, choices, owed, foot}``; an edge ``{from, to, kind: choice | next | jump, text,
    condition}`` (``to`` is a stub's id when the target is not there)."""
    blocks = _blocks(lines)
    by_label: dict[str, str] = {}
    for block in blocks:
        if block["label"] and block["label"] not in by_label:
            by_label[block["label"]] = block["id"]
    stubs = _Stubs(dialogs)
    nodes: list[dict] = []
    edges: list[dict] = []
    for i, block in enumerate(blocks):
        following = blocks[i + 1]["id"] if i + 1 < len(blocks) else None
        nodes.append(_node(block, start=i == 0))
        edges.extend(_edges(block, following, by_label, stubs))
    nodes.extend(stubs.found.values())
    return {"nodes": nodes, "edges": [e for e in edges if e["to"] is not None]}


def _blocks(lines: list[dict]) -> list[dict]:
    """The lines cut at each label: ``{id, label, rows, anchor}``, the first block unlabelled."""
    blocks: list[dict] = []
    used: set[str] = set()
    current: dict | None = None
    for line in lines:
        if line["kind"] == "label" or current is None:
            if current is not None and current["rows"]:
                blocks.append(current)
            label = line["text"] if line["kind"] == "label" else ""
            current = {
                "id": _block_id(label or "start", used),
                "label": label,
                "rows": [],
                "anchor": line,
            }
        current["rows"].append(line)
    if current is not None and current["rows"]:
        blocks.append(current)
    return blocks


class _Stubs:
    """The stubs a flow's choices and jumps lead to outside it, in the order first named."""

    def __init__(self, dialogs: dict[str, str]):
        self.dialogs = dialogs
        self.by_name = {" ".join(name.split()).casefold(): did for did, name in dialogs.items()}
        self.found: dict[str, dict] = {}

    def dialog(self, did: str) -> str:
        to = f"dialog:{did}"
        self.found.setdefault(
            to, {"id": to, "kind": "jump", "label": self.dialogs[did], "dialog_id": did}
        )
        return to

    def named(self, name: str) -> str:
        """Where a choice or jump that names no label goes: a stub for the dialog of that name,
        or a red one for a name that is nothing."""
        did = self.by_name.get(" ".join(name.split()).casefold())
        if did is not None:
            return self.dialog(did)
        to = f"missing:{name}"
        self.found.setdefault(to, {"id": to, "kind": "missing", "label": name})
        return to


def _node(block: dict, *, start: bool) -> dict:
    """A block as the map draws it: its first and last words, its states, choices and owed."""
    rows = block["rows"]
    says = [r for r in rows if r["kind"] == "say"]
    ends = [r for r in rows if r["kind"] == "end"]
    anchor = block["anchor"]
    return {
        "id": block["id"],
        "kind": "block",
        "label": block["label"],
        "start": start,
        "line_id": anchor["id"],
        "map_x": anchor.get("map_x"),
        "map_y": anchor.get("map_y"),
        "lines": len(says),
        "first": {"speaker": says[0]["speaker"], "text": says[0]["text"]} if says else None,
        "last": {"speaker": says[-1]["speaker"], "text": says[-1]["text"]}
        if len(says) > 1
        else None,
        "states": [{"what": r["what"], "text": r["text"]} for r in rows if r["kind"] == "state"],
        "choices": sum(1 for r in rows if r["kind"] == "choice"),
        "owed": sum(len(r.get("owed") or []) for r in rows),
        "foot": {"end": bool(ends), "gives": [g for r in ends for g in r["gives"]]},
    }


def _edges(block: dict, following: str | None, by_label: dict[str, str], stubs: _Stubs):
    """A block's edges: each choice, then each jump, then on to the next block when it has
    neither and does not end."""
    rows = block["rows"]
    choices = [r for r in rows if r["kind"] == "choice"]
    jumps = [r for r in rows if r["kind"] == "jump"]
    for row in choices:
        if row["target"]:
            to = by_label.get(row["target"]) or stubs.named(row["target"])
        else:
            to = following
        yield _edge(block, to, "choice", row)
    for row in jumps:
        if row["target"] and row["target"] in stubs.dialogs:
            to = stubs.dialog(row["target"])
        else:
            to = stubs.named(row["text"])
        yield _edge(block, to, "jump", row)
    ends = any(r["kind"] == "end" for r in rows)
    if not (choices or jumps or ends) and following:
        yield {"from": block["id"], "to": following, "kind": "next", "text": "", "condition": ""}


def _edge(block: dict, to: str | None, kind: str, row: dict) -> dict:
    return {
        "from": block["id"],
        "to": to,
        "kind": kind,
        "text": row["text"],
        "condition": row["condition"],
    }
