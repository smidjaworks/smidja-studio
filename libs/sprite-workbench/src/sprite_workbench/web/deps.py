"""What the stage routes are given: the open workbench and the save flow.

Both are read off ``app.state`` -- what `create_app` puts there. A host that
mounts the routers in an app of its own points these at its own answers
through ``app.dependency_overrides``.
"""

from __future__ import annotations

from fastapi import Request

from ..chain import Workbench
from ..compose import Layers, NoLayers
from ..refusals import Conflict
from ..services.saves import SaveFlow


def get_layers(request: Request) -> Layers:
    """The frame sets a layer may be attached from; none unless the host says (see compose)."""
    return getattr(request.app.state, "layers", None) or NoLayers()


def get_save_flow(request: Request) -> SaveFlow:
    return request.app.state.save_flow


def get_workbench(request: Request) -> Workbench:
    workbench = getattr(request.app.state, "workbench", None)
    if workbench is None:
        raise Conflict("stage.no_folder", "no folder open")
    return workbench
