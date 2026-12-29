"""The disk place: what every project takes on disk, and pruning what can be made again.

Sizes come from ``services/set_admin``; what is prunable comes from the rules in
``services/prune``, so a new rule shows up here without a change. Like the frame sets place it
answers for any project the workbench knows, open or not.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from workbench_events import Pruned

from ....events import EventLog
from ....services import set_admin
from ....services.registry import KnownFolder, Registry
from ....services.version_holds import holds as held_versions
from ....web.deps import get_registry
from ...catalog.catalog_links import known_project, project_sets_of, set_users, with_ids
from ...catalog.voice_files import unnamed_effects, unnamed_recordings
from .. import prune

router = APIRouter(prefix="/disk")

Users = Callable[[KnownFolder, str], list[str]]


def _target(
    registry: Registry, users: Users, p: KnownFolder, knobs: dict[str, int] | None = None
) -> prune.Target:
    """What the rules look at in one project. What links to its sets is read from the catalog of
    each game reading it, never the open game's alone, so a set a game uses is never offered.
    What holds a set's versions (a sheet, a link, the library) is read from its game's."""
    studio = registry.studio_at(p["path"])
    sets = project_sets_of(p)
    ids = {str(s["name"]): str(s["id"]) for s in with_ids(p, sets) if s.get("id")}
    root = set_admin.project_root(p)
    game = Path(p.get("game") or p["path"])
    return prune.Target(
        folder=Path(p["path"]),
        output_root=root,
        sets=sets,
        used={s["name"]: users(p, s["name"]) for s in sets if not s.get("external")},
        active=studio.active_set if studio is not None else None,
        ids=ids,
        knobs=dict(knobs or {}),
        holds=lambda name: held_versions(game, root, name, ids.get(name)),
        # A game's own, never those of footage it reads.
        recordings=lambda: unnamed_recordings(game) if game == Path(p["path"]) else [],
        effects=lambda: unnamed_effects(game) if game == Path(p["path"]) else [],
    )


def _knobs(values: dict[str, str]) -> dict[str, int]:
    """The rules' knobs as sent (a query's values, by the knob's id); one that is no whole
    number is left at its default."""
    ids = {r.knob.id for r in prune.RULES if r.knob is not None}
    return {k: int(v) for k, v in values.items() if k in ids and v.lstrip("-").isdigit()}


def _shown(registry: Registry, project: str | None) -> list[KnownFolder]:
    return [known_project(registry, project)] if project else registry.known()


@router.get("/overview.json")
def overview(
    project: str | None = None,
    registry: Registry = Depends(get_registry),
) -> dict:
    """Each known project's sets with their bytes by kind and what a prune could free, and the
    project's own total (its sets and the caches the stages keep for it). ``project`` (a folder)
    narrows it to one project."""
    users = set_users(registry)
    out = []
    for p in _shown(registry, project):
        target = _target(registry, users, p)
        prunable = prune.prunable_by_set(target)
        sets = []
        for held in target.sets:
            if held.get("external"):
                sets.append(
                    {
                        "name": held["name"],
                        "count": held["count"],
                        "external": True,
                        "kinds": None,
                        "bytes": None,
                        "prunable": [],
                    }
                )
                continue
            kinds = set_admin.breakdown(target.folder, target.output_root, held["name"])
            sets.append(
                {
                    "name": held["name"],
                    "count": held["count"],
                    "from": held.get("from"),
                    "external": False,
                    "kinds": kinds,
                    "bytes": set_admin.disk_bytes(target.folder, target.output_root, held["name"]),
                    "prunable": prunable.get(held["name"], []),
                }
            )
        # Caches the stages keep are not a set's own bytes, so they are counted as the project's.
        loose = sum(c.bytes for r in prune.RULES for c in r.scan(target) if c.set is None)
        out.append(
            {
                "id": p["id"],
                "label": p["label"],
                "path": p["path"],
                "sets": sets,
                "other": loose,
                "bytes": sum(s["bytes"] or 0 for s in sets) + loose,
            }
        )
    return {"projects": out, "rules": [_rule(r) for r in prune.RULES]}


def _rule(r: prune.Rule) -> dict:
    knob = r.knob
    return {
        "id": r.id,
        "label": r.label,
        "hint": r.hint,
        "risk": r.risk,
        "default": r.default,
        "knob": None
        if knob is None
        else {"id": knob.id, "default": knob.default, "low": knob.low, "high": knob.high},
    }


@router.get("/prune-plan")
def prune_plan(
    request: Request,
    project: str | None = None,
    keep: int | None = None,
    registry: Registry = Depends(get_registry),
) -> dict:
    """What each rule would delete, across the projects asked for: one row per rule with its
    items. Only rules that found something are listed, and the ones with a knob (so it can be
    set back). A rule's knob is sent by its id (``?keep=2``, the versions rule's, named here
    so the schema's parameter is one the route reads; any other knob by its id too)."""
    users = set_users(registry)
    knobs = _knobs(dict(request.query_params))
    if keep is not None:
        knobs["keep"] = keep
    items: dict[str, list[dict]] = defaultdict(list)
    for p in _shown(registry, project):
        for rule_id, found in prune.scan(_target(registry, users, p, knobs)).items():
            items[rule_id] += [
                {
                    "project": p["path"],
                    "project_label": p["label"],
                    "key": c.key,
                    "set": c.set,
                    "bytes": c.bytes,
                    "parts": list(c.parts),
                    "of": c.of,
                }
                for c in found
            ]
    return {
        "rules": [
            {
                **_rule(r),
                "count": len(items[r.id]),
                "bytes": sum(i["bytes"] for i in items[r.id]),
                "items": items[r.id],
            }
            for r in prune.RULES
            if items[r.id] or r.knob is not None
        ]
    }


class PruneItem(BaseModel):
    project: str
    rule: str
    key: str


class PruneBody(BaseModel):
    items: list[PruneItem]
    # The rules' knobs as the plan was asked with, by the knob's id: the same items are found.
    knobs: dict[str, int] = Field(default_factory=dict)


@router.post("/prune")
def prune_items(
    body: PruneBody,
    registry: Registry = Depends(get_registry),
) -> dict:
    """Delete what the plan listed, by project, rule and key. Nothing is taken from the request
    but those three: a key the rule does not find any more is left alone. A project or a rule
    there is not is refused before anything is deleted."""
    users = set_users(registry)
    by_project: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for item in body.items:
        by_project[item.project][item.rule].append(item.key)
    for item in body.items:
        prune.rule_named(item.rule)
    chosen = [(known_project(registry, path), rules) for path, rules in by_project.items()]
    gone: list[dict] = []
    for p, rules in chosen:
        target = _target(registry, users, p, body.knobs)
        done: list[dict] = []
        for rule_id, keys in rules.items():
            done += prune.prune(
                target, rule_id, keys, lambda name, p=p: set_admin.remove_in(registry, p, name)
            )
        if not done:
            continue
        studio = registry.studio_at(p["path"])
        if studio is not None:
            for name in {d["set"] for d in done if d["set"]}:
                studio.forget_bench(name)
        per_rule: dict[str, int] = defaultdict(int)
        for d in done:
            per_rule[d["rule"]] += d["bytes"]
        event = Pruned(freed=sum(per_rule.values()), rules=dict(per_rule))
        (studio.events if studio is not None else EventLog(Path(p["path"]))).record(event)
        gone += [{**d, "project": p["path"]} for d in done]
    return {"freed": sum(d["bytes"] for d in gone), "pruned": gone}
