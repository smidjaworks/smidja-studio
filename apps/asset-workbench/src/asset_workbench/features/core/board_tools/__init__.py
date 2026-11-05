"""The board tools: what a model may do on the open game's boards (docs/spec/agent-tools.md).

Each tool's arguments and answer are described in workbench-api (``schema/agent-tools/``); here
is what each does. :data:`TOOLS` is the registry the routes (``/agent/tools``) and the board's
chat call: every described tool has its handler here, or the server does not start.

A tool acts on a ``caller.target`` (``workbench.py``): the live boards, whose changes go out as one
batch per call (one undo on the page), or a scratch copy a chat turn proposes to.
"""

from __future__ import annotations

from ....agent_tools import ToolRegistry
from . import media, tools
from .workbench import Kept, Live, Proposed, Scratch

__all__ = ["TOOLS", "Kept", "Live", "Proposed", "Scratch"]

TOOLS = ToolRegistry()
for _handler in (
    tools.list_boards,
    tools.read_board,
    tools.new_board,
    tools.add_note,
    tools.add_swatch,
    media.add_picture,
    media.add_drawing,
    tools.add_group,
    tools.edit_note,
    tools.relate,
    tools.move_into_group,
    tools.remove,
    media.view_picture,
):
    TOOLS.register(_handler.__name__, _handler)
TOOLS.check()
