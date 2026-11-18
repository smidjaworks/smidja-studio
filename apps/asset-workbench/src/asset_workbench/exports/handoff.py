"""The hand-off for an artist: the catalog's work items as Markdown or CSV."""

from __future__ import annotations

import csv
import io

from ..catalog.coverage import Listing, WorkItem
from ..catalog.vocab import STATUSES

_STATUS_WORDS = {s: s.replace("_", " ") for s in STATUSES}
_KIND_TITLES = {
    "slot": "Characters",
    "background": "Backgrounds",
    "asset": "Assets",
    "asset_animation": "Assets",
}


def _direction(value: str) -> str:
    return value.replace("_", " ") if value else "-"


class Folded(WorkItem):
    """A work item standing for every direction of it that shares its status and priority."""

    directions: list[str]


def _fold(items: list[WorkItem]) -> list[Folded]:
    """Slots of one owner and animation that share a status and priority become one line ("left, right")."""
    folded: dict[tuple[str, ...], Folded] = {}
    for item in items:
        key = (
            item["kind"],
            item["owner_id"],
            item["what"],
            item["status"],
            item["priority"],
            item["notes"],
        )
        if key in folded:
            if item["direction"]:
                folded[key]["directions"].append(item["direction"])
        else:
            folded[key] = {**item, "directions": [item["direction"]] if item["direction"] else []}
    return list(folded.values())


def _cell(text: str) -> str:
    return str(text).replace("|", r"\|").replace("\n", " ")


def _directions_text(item: Folded, every: int | None) -> str:
    chosen = item["directions"]
    if not chosen:
        return "-"
    if every is not None and len(chosen) == every and every > 1:
        return f"all {every}"
    return ", ".join(_direction(d) for d in chosen)


def to_markdown(
    title: str, listing: Listing, directions_of: dict[str, int], group: str = "character"
) -> str:
    """``directions_of`` maps an owner id to its direction count, so a full set reads "all 8"."""
    lines = [f"# Hand-off: {title}" if title else "# Hand-off", ""]
    items = _fold(listing["items"])
    if not items:
        return "\n".join([*lines, "Nothing is missing.", ""])
    header = "| Asset | Direction | Status | Priority | Notes |"
    rule = "|-------|-----------|--------|----------|-------|"
    if group == "none":
        lines += ["| Owner | " + header[2:], "|-------" + rule, *[]]
        for item in items:
            lines.append(
                f"| {_cell(item['owner'])} | {_cell(item['what'])} | {_directions_text(item, directions_of.get(item['owner_id']))} "
                f"| {_STATUS_WORDS[item['status']]} | {item['priority']} | {_cell(item['notes'])} |"
            )
        return "\n".join([*lines, ""])
    # Grouped: a section per character, area or asset type; the order follows `group`.
    sections: dict[tuple[str, str], list[Folded]] = {}
    for item in items:
        sections.setdefault(
            (item["kind"] if item["kind"] != "asset_animation" else "asset", item["owner_id"]), []
        ).append(item)
    first = "background" if group == "area" else "slot"
    order = sorted(
        sections,
        key=lambda key: (key[0] != first, key[0] != "background" and key[0] != "slot", key[0]),
    )
    for kind, owner_id in order:
        group_items = sections[(kind, owner_id)]
        head = group_items[0]
        detail = (
            f" ({head['detail']}"
            + (
                f", {directions_of[owner_id]} directions"
                if kind == "slot" and directions_of.get(owner_id, 1) > 1
                else ""
            )
            + ")"
            if head["detail"] or kind == "slot"
            else ""
        )
        title = head["owner"] + (detail if head["detail"] else "")
        lines += [f"## {_cell(title)}", "", header, rule]
        for item in group_items:
            what = item["what"] if item["kind"] != "asset" else "sprite"
            lines.append(
                f"| {_cell(what)} | {_directions_text(item, directions_of.get(owner_id))} | {_STATUS_WORDS[item['status']]} "
                f"| {item['priority']} | {_cell(item['notes'])} |"
            )
        lines.append("")
    return "\n".join(lines)


def to_csv(listing: Listing) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(
        ["kind", "owner", "detail", "asset", "direction", "status", "priority", "notes"]
    )
    for item in listing["items"]:
        writer.writerow(
            [
                _KIND_TITLES[item["kind"]].lower(),
                item["owner"],
                item["detail"],
                item["what"],
                item["direction"],
                item["status"],
                item["priority"],
                item["notes"],
            ]
        )
    return out.getvalue()
