"""The stage routers in an app of their own, errors shaped.

A host mounts the same routers in its own app (``STAGE_ROUTERS``, under
whatever prefix it likes) and overrides the two dependencies in ``deps``;
this is that, with nothing else around it, for the tests and anything that
wants just the stages.
"""

from __future__ import annotations

from fastapi import FastAPI

from ..chain import Workbench
from ..compose import Layers
from ..services.saves import SaveFlow
from . import errors
from .routes import animate, compose, edit, pack, pick, versions

STAGE_ROUTERS = (
    pick.router,
    edit.router,
    pack.router,
    animate.router,
    compose.router,
    versions.router,
)


def create_app(
    workbench: Workbench | None, save_flow: SaveFlow | None = None, layers: Layers | None = None
) -> FastAPI:
    app = FastAPI(title="sprite-workbench", redirect_slashes=False)
    app.state.workbench = workbench
    app.state.save_flow = save_flow or SaveFlow()
    app.state.layers = layers
    for router in STAGE_ROUTERS:
        app.include_router(router)
    errors.install_handlers(app)
    return app
