"""Auto-tag rules: a tag put on a render when it is kept to the library, by what it says or is.

A rule is ``field op value -> tag``. The words fields (prompt, label, project) ask whether the
text contains the value, kind asks whether it is that kind, and size asks whether the longer side
of the picture is over a number of pixels. The same rules run again over what is already in the
library when the person asks.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ..marks import MAX_TAGS, clean_tags

TEXT_FIELDS = ("prompt", "label", "project")
KINDS = ("still", "clip", "track", "sheet", "animation")
# The operator each field takes: there is one, so the page does not offer a choice.
OPS = {
    "prompt": "contains",
    "label": "contains",
    "project": "contains",
    "kind": "is",
    "size": "over",
}
MAX_VALUE = 120


def checked(data: dict) -> dict:
    """A rule as it is stored, or ``ValueError`` saying what is wrong with it."""
    field = str(data.get("field") or "")
    if field not in OPS:
        raise Invalid(
            "tag_rule.field_unknown",
            "a rule's field must be one of {allowed}",
            allowed=", ".join(OPS),
        )
    value = " ".join(str(data.get("value") if data.get("value") is not None else "").split())
    if not value:
        raise Invalid("tag_rule.no_value", "a rule needs a value to look for")
    if len(value) > MAX_VALUE:
        raise Invalid(
            "tag_rule.value_too_long",
            "a rule's value can be at most {max} characters",
            max=MAX_VALUE,
        )
    if field in TEXT_FIELDS:
        value = value.lower()
    elif field == "kind":
        value = value.lower()
        if value not in KINDS:
            raise Invalid(
                "tag_rule.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(KINDS)
            )
    else:
        try:
            value = str(int(value))
        except ValueError:
            raise Invalid(
                "tag_rule.size_not_whole", "size must be a whole number of pixels"
            ) from None
        if int(value) < 1:
            raise Invalid("tag_rule.size_too_small", "size must be at least 1 pixel")
    tags = clean_tags([data.get("tag")])
    if not tags:
        raise Invalid("tag_rule.no_tag", "a rule needs a tag to put")
    return {"field": field, "op": OPS[field], "value": value, "tag": tags[0]}


def _holds(entry: dict, rule: dict) -> bool:
    field, value = rule["field"], rule["value"]
    if field in TEXT_FIELDS:
        return value in str(entry.get(field) or "").lower()
    if field == "kind":
        return (entry.get("kind") or "still") == value
    params = entry.get("params") or {}
    sides = [n for n in (params.get("width"), params.get("height")) if isinstance(n, (int, float))]
    return bool(sides) and max(sides) > int(value)


def tags_for(entry: dict, rules: list[dict]) -> list[str]:
    """The tags the rules put on ``entry`` that it does not carry yet, in rule order."""
    have = set(entry.get("tags") or [])
    added: list[str] = []
    for rule in rules:
        if rule["tag"] not in have and rule["tag"] not in added and _holds(entry, rule):
            added.append(rule["tag"])
    return added


def apply_to(entry: dict, rules: list[dict]) -> list[str]:
    """Put the rules' tags on ``entry`` (as many as fit); the tags that were added."""
    added = tags_for(entry, rules)
    room = max(0, MAX_TAGS - len(entry.get("tags") or []))
    added = added[:room]
    if added:
        entry["tags"] = [*(entry.get("tags") or []), *added]
    return added
