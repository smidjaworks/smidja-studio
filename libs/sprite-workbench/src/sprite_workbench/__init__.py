"""The build stages a browser host runs: pick, edit, pack, animate and compose.

Each stage wraps one of the chain's tools for a page, the workbench holds
them in a chain over one folder of frames, the save flow is everything after
a save, and `web` has their routes and `ui/static` their pages, for a host
app to mount.
"""

from .animate import AnimateStage, SheetStage
from .chain import NoSheet, Workbench
from .compose import ComposeStage, Layers
from .edit import EditStage
from .pack import PackStage
from .pick import PickStage
from .resize import ResizeSettings, resize_set, resize_settings
from .services.extraction import VIDEO_SUFFIXES, extract_frames
from .services.saves import EventSink, SaveFlow
from .web.app import STAGE_ROUTERS, create_app

__all__ = [
    "AnimateStage",
    "ComposeStage",
    "EditStage",
    "EventSink",
    "Layers",
    "NoSheet",
    "PackStage",
    "PickStage",
    "ResizeSettings",
    "STAGE_ROUTERS",
    "SaveFlow",
    "SheetStage",
    "VIDEO_SUFFIXES",
    "Workbench",
    "create_app",
    "extract_frames",
    "resize_set",
    "resize_settings",
]
