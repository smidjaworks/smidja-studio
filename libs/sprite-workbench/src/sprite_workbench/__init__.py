"""The build stages a browser host runs: pick, edit, pack, animate and compose.

Each stage wraps one of the chain's tools for a page, the workbench holds
them in a chain over one folder of frames, the save flow is everything after
a save, and `web` has their routes and `ui/static` their pages, for a host
app to mount.
"""

from .animate import AnimateStage
from .chain import NoSheet, Workbench
from .resize import resize_set, resize_settings
from .services.extraction import VIDEO_SUFFIXES, extract_frames
from .services.saves import SaveFlow, packed_here
from .web.app import STAGE_ROUTERS, create_app

__all__ = [
    "STAGE_ROUTERS",
    "VIDEO_SUFFIXES",
    "AnimateStage",
    "NoSheet",
    "SaveFlow",
    "Workbench",
    "create_app",
    "extract_frames",
    "packed_here",
    "resize_set",
    "resize_settings",
]
