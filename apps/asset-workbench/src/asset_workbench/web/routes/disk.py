"""The disk place: what every project takes on disk, and pruning what can be made again.

Sizes come from ``services/set_admin``; what is prunable comes from the rules in
``services/prune``, so a new rule shows up here without a change. Like the frame sets place it
answers for any project the workbench knows, open or not.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from workbench_events import Pruned

from ...events import EventLog
from ...services import prune, set_admin
from ...services.catalog_links import known_project, sets_of, used_by
from ...services.catalog_service import CatalogService
from ...services.registry import Registry
from ..deps import get_catalog, get_registry
from .framesets import project_root, remove_in

router = APIRouter(prefix="/disk")


def _target(registry: Registry, snapshot: dict, p: dict) -> prune.Target:
    studio = registry.studio_at(p["path"])
    sets = sets_of(p)
    return prune.Target(
        folder=Path(p["path"]),
        output_root=project_root(p),
        sets=sets,
        used={
            s["name"]: used_by(snapshot, p["path"], s["name"])
            for s in sets
            if not s.get("external")
        },
        active=studio.active_set if studio is not None else None,
    )


def _shown(registry: Registry, project: str | None) -> list[dict]:
    return [known_project(registry, project)] if project else registry.known()


@router.get("/overview.json")
def overview(
    project: str | None = None,
    registry: Registry = Depends(get_registry),
    catalog: CatalogService = Depends(get_catalog),
) -> dict:
    """Each known project's sets with their bytes by kind and what a prune could free, and the
    project's own total (its sets and the caches the stages keep for it). ``project`` (a folder)
    narrows it to one project."""
    snapshot = catalog.snapshot()
    out = []
    for p in _shown(registry, project):
        target = _target(registry, snapshot, p)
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
    return {"id": r.id, "label": r.label, "hint": r.hint, "risk": r.risk, "default": r.default}


@router.get("/prune-plan")
def prune_plan(
    project: str | None = None,
    registry: Registry = Depends(get_registry),
    catalog: CatalogService = Depends(get_catalog),
) -> dict:
    """What each rule would delete, across the projects asked for: one row per rule with its
    items. Only rules that found something are listed."""
    snapshot = catalog.snapshot()
    items: dict[str, list[dict]] = defaultdict(list)
    for p in _shown(registry, project):
        for rule_id, found in prune.scan(_target(registry, snapshot, p)).items():
            items[rule_id] += [
                {
                    "project": p["path"],
                    "project_label": p["label"],
                    "key": c.key,
                    "set": c.set,
                    "bytes": c.bytes,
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
            if items[r.id]
        ]
    }


class PruneItem(BaseModel):
    project: str
    rule: str
    key: str


class PruneBody(BaseModel):
    items: list[PruneItem]


@router.post("/prune")
def prune_items(
    body: PruneBody,
    registry: Registry = Depends(get_registry),
    catalog: CatalogService = Depends(get_catalog),
) -> dict:
    """Delete what the plan listed, by project, rule and key. Nothing is taken from the request
    but those three: a key the rule does not find any more is left alone."""
    snapshot = catalog.snapshot()
    by_project: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for item in body.items:
        by_project[item.project][item.rule].append(item.key)
    gone: list[dict] = []
    for path, rules in by_project.items():
        p = known_project(registry, path)
        target = _target(registry, snapshot, p)
        done: list[dict] = []
        for rule_id, keys in rules.items():
            done += prune.prune(
                target, rule_id, keys, lambda name, p=p: remove_in(registry, p, name)
            )
        if not done:
            continue
        studio = registry.studio_at(p["path"])
        if studio is not None:
            for name in {d["set"] for d in done if d["set"]}:
                studio.forget_stages(name)
        per_rule: dict[str, int] = defaultdict(int)
        for d in done:
            per_rule[d["rule"]] += d["bytes"]
        event = Pruned(freed=sum(per_rule.values()), rules=dict(per_rule))
        (studio.events if studio is not None else EventLog(Path(p["path"]))).record(event)
        gone += [{**d, "project": p["path"]} for d in done]
    return {"freed": sum(d["bytes"] for d in gone), "pruned": gone}
