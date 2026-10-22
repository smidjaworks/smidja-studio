"""Reading and writing the activity log: each project's events and the days they fell on.

Same contract as the other repositories: one class over one ``Session``, and the caller
owns the transaction. Rows go in and come out as workbench-events stores them (plain
dicts); upgrading an old row is ``parse``'s job, not this one's.
"""

from __future__ import annotations

import json

from sqlalchemy import func
from sqlmodel import Session, col, select

from ..db import ActivityCount, ActivityEvent


class ActivityRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, project: str, row: dict, *, counted: bool = True) -> None:
        self.add_all(project, [row], counted=counted)

    def add_all(self, project: str, rows: list, *, counted: bool = True) -> int:
        """Append ``rows`` (oldest first) to the project's log; how many went in."""
        added = 0
        for row in rows:
            if not isinstance(row, dict):
                continue  # what parse cannot read as an event, the old file kept; this does not
            version = row.get("v", 1)
            self.session.add(ActivityEvent(
                project=project, at=str(row.get("at", "")), kind=str(row.get("kind", "")),
                v=version if isinstance(version, int) else 1, data=json.dumps(row), counted=counted,
            ))
            added += 1
        return added

    def recent(self, project: str, limit: int) -> list[dict]:
        """The project's latest rows, newest first."""
        rows = self.session.exec(
            select(ActivityEvent.data).where(ActivityEvent.project == project)
            .order_by(col(ActivityEvent.id).desc()).limit(limit)
        ).all()
        return [json.loads(data) for data in rows]

    def counted_since(self, projects: list[str], at: str) -> list[tuple[str, str, str]]:
        """``(project, at, kind)`` of each counted event from ``at`` (a UTC stamp) on."""
        if not projects:
            return []
        return list(self.session.exec(
            select(ActivityEvent.project, ActivityEvent.at, ActivityEvent.kind)
            .where(col(ActivityEvent.project).in_(projects), ActivityEvent.counted, ActivityEvent.at >= at)
        ).all())

    def counts_since(self, projects: list[str], day: str) -> list[tuple[str, str, str, int]]:
        """``(day, project, kind, n)`` of the counts brought in, from ``day`` on."""
        if not projects:
            return []
        return list(self.session.exec(
            select(ActivityCount.day, ActivityCount.project, ActivityCount.kind, ActivityCount.n)
            .where(col(ActivityCount.project).in_(projects), ActivityCount.day >= day)
        ).all())

    def add_counts(self, days: dict) -> int:
        """Bring in activity-days.json's ``{day: {project: {kind: n}}}``, adding to what is there."""
        added = 0
        for day, by_project in days.items():
            if not isinstance(by_project, dict):
                continue
            for project, kinds in by_project.items():
                if not isinstance(kinds, dict):
                    continue
                for kind, n in kinds.items():
                    if not isinstance(n, int) or n <= 0:
                        continue
                    row = self.session.get(ActivityCount, (str(day), str(project), str(kind)))
                    if row is None:
                        self.session.add(ActivityCount(day=str(day), project=str(project), kind=str(kind), n=n))
                    else:
                        row.n += n
                    added += 1
        return added

    def count(self, project: str | None = None) -> int:
        query = select(func.count()).select_from(ActivityEvent)
        if project is not None:
            query = query.where(ActivityEvent.project == project)
        return self.session.exec(query).one()
