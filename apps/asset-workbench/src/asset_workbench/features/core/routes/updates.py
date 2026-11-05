"""Updates: which version this is, whether a newer one is out, and installing it (settings › updates).

``GET /updates`` answers at once with what is known and asks the release feed first when the check
setting says it is time; ``POST /updates/check`` asks now. Installing downloads the setup
(``/updates/download``, then the page polls ``GET /updates`` for its progress) and
``/updates/install`` starts it and stops this server.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from ....services import updates as updates_service
from ....services.updates import Updates

router = APIRouter()


class SkipBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: str


def _updates(request: Request) -> Updates:
    return request.app.state.updates


@router.get("/updates")
def status(request: Request, auto: bool = False) -> dict:
    found = _updates(request)
    return found.check() if auto else found.status()


@router.post("/updates/check")
def check(request: Request) -> dict:
    return _updates(request).check(force=True)


@router.post("/updates/skip")
def skip(body: SkipBody, request: Request) -> dict:
    return _updates(request).skip(body.version)


@router.post("/updates/unskip")
def unskip(request: Request) -> dict:
    return _updates(request).unskip()


@router.post("/updates/seen-updated")
def seen_updated(request: Request) -> dict:
    """The "updated to …" note was read; it is not shown again."""
    return _updates(request).forget_updated()


@router.post("/updates/download")
def download(request: Request) -> dict:
    return _updates(request).download()


@router.post("/updates/cancel")
def cancel(request: Request) -> dict:
    return _updates(request).cancel()


@router.post("/updates/install")
def install(request: Request) -> dict:
    """Name the downloaded setup for the launcher and stop serving; the launcher starts the setup,
    and the setup starts the app again."""
    setup = _updates(request).install(request.app.state.registry.busy())
    updates_service.stop_server(request.app)
    return {"ok": True, "setup": setup.name}
