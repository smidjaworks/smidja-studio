"""The generate place's tabs: several run setups of one project, side by side.

A tab is one way of rendering: its pipeline, its own prompts and the recipe its last render
used (canvas 2026-10-24, A + D). It has a name of its own (``tab <id>`` until renamed), so two
tabs on one pipeline are two setups, not one pipeline twice. The first tab, ``1``, is the project as it always was: its
files are the ones at the top of ``.asset-workbench/`` (``prompts.json``, ``pipeline.json``,
``recipe.json``), so a project from before tabs opens on it unchanged. Every other tab keeps
the same three files under ``.asset-workbench/tabs/<id>/``. ``tabs.json`` lists them, which
is open and which were closed (a closed tab keeps its files, so it can come back).

One tab is *active*: the page shows it, and the routes act on it, as only one project is
active on the server. A render waits in the project's one line long after the page moved
on, so it carries the tab it was asked in, and the line runs it inside :meth:`using`, which
makes that tab the current one on the worker's thread alone.
"""

from __future__ import annotations

import re
import shutil
import threading
from contextlib import contextmanager
from pathlib import Path

from sprite_workbench.web.errors import Invalid, Missing
from workbench_core.jsonstore import JsonFile

from ... import clock
from ...projectdir import project_file, state_dir
from .prompts_stage import PromptsStage

MAIN = "1"
MAX_OPEN = 12
MAX_CLOSED = 8
NAME_MAX = 40
# The page keeps a tab's knobs under `generate.t<id>.<name>`; the first tab's are `generate.<name>`.
PREF = re.compile(r"^generate\.(t\d+\.)?(.+)$")
COPIED = ("prompts.json", "pipeline.json", "recipe.json")


def default_name(tab_id: str) -> str:
    return f"tab {tab_id}"


def _name(row: dict) -> str:
    """A row's name; a tab from before names (or one never renamed) is ``tab <id>``."""
    return row.get("name") or default_name(row["id"])


def pref_prefix(tab_id: str) -> str:
    return "generate." if tab_id == MAIN else f"generate.t{tab_id}."


class Tab:
    """One tab's files and its prompts."""

    def __init__(self, folder: Path, tab_id: str) -> None:
        self.id = tab_id
        self.dir = state_dir(folder) if tab_id == MAIN else state_dir(folder) / "tabs" / tab_id
        self.prompts = PromptsStage(
            folder,
            project_file(folder, "prompts")
            if tab_id == MAIN
            else JsonFile(self.dir / "prompts.json"),
        )
        self.recipe_file = (
            project_file(folder, "recipe") if tab_id == MAIN else JsonFile(self.dir / "recipe.json")
        )
        self._pipeline = (
            project_file(folder, "pipeline")
            if tab_id == MAIN
            else JsonFile(self.dir / "pipeline.json")
        )

    @property
    def pipeline(self) -> str | None:
        value = self._pipeline.read().get("pipeline")
        return value if isinstance(value, str) else None

    @pipeline.setter
    def pipeline(self, ref: str | None) -> None:
        self._pipeline.write({"pipeline": ref})

    def summary(self) -> dict:
        return {"id": self.id, "pipeline": self.pipeline, "prompts": self.prompts.count}


def _clean(data: dict) -> dict:
    def rows(value) -> list[dict]:
        kept, seen = [], set()
        for row in value if isinstance(value, list) else []:
            if (
                isinstance(row, dict)
                and isinstance(row.get("id"), str)
                and row["id"].isdigit()
                and row["id"] not in seen
            ):
                seen.add(row["id"])
                kept.append({k: row[k] for k in ("id", "closed_at") if isinstance(row.get(k), str)})
                name = row.get("name")
                if isinstance(name, str) and name.strip():
                    kept[-1]["name"] = name.strip()[:NAME_MAX]
        return kept

    tabs = rows(data.get("tabs")) or [{"id": MAIN}]
    closed = [row for row in rows(data.get("closed")) if row["id"] not in {t["id"] for t in tabs}]
    active = (
        data.get("active") if any(t["id"] == data.get("active") for t in tabs) else tabs[0]["id"]
    )
    return {"active": active, "tabs": tabs, "closed": closed}


class GenerateTabs:
    """A project's tabs, kept in ``tabs.json``."""

    def __init__(self, folder: Path, preferences=None) -> None:
        self.folder = Path(folder)
        self.file = project_file(self.folder, "tabs")
        self.preferences = preferences
        self._lock = threading.RLock()
        self._local = threading.local()
        self._tabs: dict[str, Tab] = {}
        self._state = _clean(self.file.read())

    # ---- which tab -----------------------------------------------------------

    @property
    def active_id(self) -> str:
        return self._state["active"]

    def current_id(self) -> str:
        """The tab a render or a refine loop runs for on this thread, else the active one."""
        return getattr(self._local, "tab", None) or self.active_id

    def current(self) -> Tab:
        return self.tab(self.current_id())

    @contextmanager
    def using(self, tab_id: str | None):
        """Make ``tab_id`` the current tab on this thread for a while (None changes nothing)."""
        before = getattr(self._local, "tab", None)
        self._local.tab = tab_id if tab_id else before
        try:
            yield
        finally:
            self._local.tab = before

    def tab(self, tab_id: str) -> Tab:
        """A tab, open or closed; KeyError for one the project never had."""
        with self._lock:
            if tab_id not in self._tab_ids(closed=True):
                raise Missing("tab.missing", "no tab {id}", id=tab_id)
            if tab_id not in self._tabs:
                self._tabs[tab_id] = Tab(self.folder, tab_id)
            return self._tabs[tab_id]

    # ---- reading -------------------------------------------------------------

    def payload(self) -> dict:
        with self._lock:
            return {
                "active": self.active_id,
                "tabs": [
                    {**self.tab(t["id"]).summary(), "name": _name(t)} for t in self._state["tabs"]
                ],
                "closed": [
                    {
                        **self.tab(t["id"]).summary(),
                        "name": _name(t),
                        "closed_at": t.get("closed_at"),
                    }
                    for t in self._state["closed"]
                ],
            }

    def _row(self, tab_id: str) -> dict:
        for row in [*self._state["tabs"], *self._state["closed"]]:
            if row["id"] == tab_id:
                return row
        raise Missing("tab.missing", "no tab {id}", id=tab_id)

    def _tab_ids(self, *, closed: bool = False) -> list[str]:
        ids = [t["id"] for t in self._state["tabs"]]
        return ids + [t["id"] for t in self._state["closed"]] if closed else ids

    # ---- changing ------------------------------------------------------------

    def activate(self, tab_id: str) -> dict:
        with self._lock:
            if tab_id not in self._tab_ids():
                raise Missing("tab.missing", "no tab {id}", id=tab_id)
            self._state["active"] = tab_id
            self._save()
            return self.payload()

    def create(
        self,
        *,
        copy_of: str | None = None,
        pipeline: str | None = None,
        prompts: list[dict[str, object]] | None = None,
        name: str | None = None,
    ) -> dict:
        """Open a new tab (:meth:`add`) and make it the active one."""
        with self._lock:
            self._state["active"] = self.add(
                copy_of=copy_of, pipeline=pipeline, prompts=prompts, name=name
            )
            self._save()
            return self.payload()

    def add(
        self,
        *,
        copy_of: str | None = None,
        pipeline: str | None = None,
        prompts: list[dict[str, object]] | None = None,
        name: str | None = None,
    ) -> str:
        """Open a new tab beside the active one, which stays active; the new tab's id.

        ``copy_of`` duplicates that tab: its pipeline, prompts, last recipe and remembered knobs,
        named ``<its name> copy``. Otherwise the tab starts blank, on ``pipeline`` and ``prompts``
        when given, named ``tab <id>``. ``name`` names it instead.
        """
        with self._lock:
            if len(self._state["tabs"]) >= MAX_OPEN:
                raise Invalid(
                    "tab.limit_reached",
                    "at most {max} tabs can be open; close one first",
                    max=MAX_OPEN,
                )
            if copy_of is not None and copy_of not in self._tab_ids(closed=True):
                raise Missing("tab.missing", "no tab {id}", id=copy_of)
            new_id = self._next_id()
            target = state_dir(self.folder) / "tabs" / new_id
            target.mkdir(parents=True, exist_ok=True)
            if copy_of is not None:
                self._copy_files(copy_of, new_id, target)
            row = {"id": new_id}
            if name and name.strip():
                row["name"] = name.strip()[:NAME_MAX]
            elif copy_of is not None:
                row["name"] = f"{_name(self._row(copy_of))} copy"[:NAME_MAX]
            self._state["tabs"].append(row)
            self._save()
            tab = self.tab(new_id)
            if copy_of is None:
                if pipeline:
                    tab.pipeline = pipeline
                if prompts:
                    tab.prompts.set_prompts(prompts)
                    tab.prompts.save()
            return new_id

    def _next_id(self) -> str:
        """The id of the next tab; ids are never handed out twice, so a closed tab's folder is
        never reused by another."""
        ids = [int(i) for i in self._tab_ids(closed=True)]
        used = [
            int(p.name) for p in (state_dir(self.folder) / "tabs").glob("*") if p.name.isdigit()
        ]
        return str(max([*ids, *used, 1]) + 1)

    def _copy_files(self, copy_of: str, new_id: str, target: Path) -> None:
        """What a copied tab takes along: its files into ``target`` and its remembered knobs."""
        source = self.tab(copy_of).dir
        for file in COPIED:
            if (source / file).is_file():
                shutil.copyfile(source / file, target / file)
        self._copy_prefs(copy_of, new_id)

    def close(self, tab_id: str, busy: bool = False) -> dict:
        """Close a tab; its files stay, so it can be reopened. The last one stays open."""
        with self._lock:
            if tab_id not in self._tab_ids():
                raise Missing("tab.missing", "no tab {id}", id=tab_id)
            if len(self._state["tabs"]) == 1:
                raise Invalid("tab.last", "the last tab cannot be closed")
            if busy:
                raise Invalid(
                    "tab.rendering", "this tab's renders are still in the line; stop them first"
                )
            at = self._tab_ids().index(tab_id)
            row = self._row(tab_id)
            self._state["tabs"] = [t for t in self._state["tabs"] if t["id"] != tab_id]
            self._state["closed"].insert(0, {**row, "closed_at": clock.now()})
            # The main tab is never dropped: its files are the game's own and it must reopen.
            kept = [t for t in self._state["closed"] if t["id"] == MAIN]
            others = [t for t in self._state["closed"] if t["id"] != MAIN]
            room = MAX_CLOSED - len(kept)
            for gone in others[room:]:
                shutil.rmtree(state_dir(self.folder) / "tabs" / gone["id"], ignore_errors=True)
                self._tabs.pop(gone["id"], None)
            self._state["closed"] = [
                t for t in self._state["closed"] if t["id"] == MAIN or t in others[:room]
            ]
            if self._state["active"] == tab_id:
                self._state["active"] = self._state["tabs"][min(at, len(self._state["tabs"]) - 1)][
                    "id"
                ]
            self._save()
            return self.payload()

    def reopen(self, tab_id: str) -> dict:
        with self._lock:
            if tab_id not in [t["id"] for t in self._state["closed"]]:
                raise Missing("tab.missing", "no tab {id}", id=tab_id)
            if len(self._state["tabs"]) >= MAX_OPEN:
                raise Invalid(
                    "tab.limit_reached",
                    "at most {max} tabs can be open; close one first",
                    max=MAX_OPEN,
                )
            row = {k: v for k, v in self._row(tab_id).items() if k != "closed_at"}
            self._state["closed"] = [t for t in self._state["closed"] if t["id"] != tab_id]
            self._state["tabs"].append(row)
            self._state["active"] = tab_id
            self._save()
            return self.payload()

    def rename(self, tab_id: str, name: str) -> dict:
        """Name a tab, open or closed; an empty name is refused."""
        with self._lock:
            row = self._row(tab_id)
            name = name.strip()
            if not name:
                raise Invalid("tab.name_empty", "a tab needs a name")
            row["name"] = name[:NAME_MAX]
            self._save()
            return self.payload()

    def add_prompts(self, tab_id: str, prompts: list[dict]) -> dict:
        """Put copies of ``prompts`` after another tab's own and save them there."""
        with self._lock:
            if tab_id not in self._tab_ids():
                raise Missing("tab.missing", "no tab {id}", id=tab_id)
            stage = self.tab(tab_id).prompts
            stage.set_prompts([*stage.prompts, *prompts])
            stage.save()
            return self.payload()

    def _copy_prefs(self, source: str, target: str) -> None:
        """The knobs remembered for ``source`` become ``target``'s too."""
        if self.preferences is None:
            return
        held = self.preferences.get()
        prefix = pref_prefix(source)
        copied = {}
        for key, value in held.items():
            match = PREF.match(key)
            if not match or not key.startswith(prefix) or (source == MAIN and match.group(1)):
                continue
            copied[pref_prefix(target) + match.group(2)] = value
        if copied:
            self.preferences.update(copied)

    def _save(self) -> None:
        self.file.write(self._state)
