"""The board tools: what a model may do on the open game's boards (docs/spec/agent-tools.md).

Each tool's arguments and answer are described in workbench-api (``schema/agent-tools/``); here
is what each does. :data:`TOOLS` is the registry the routes (``/agent/tools``) and the board's
chat call: every described tool has its handler here, or the server does not start.

A tool acts on the caller's boards (``workbench.py``, its part ``board``): the live ones, whose
changes go out as one batch per call (one undo on the page), or a scratch copy a chat turn
proposes to. A caller with no boards is not offered these. ``web_search`` and ``web_read``
(``web.py``) need the part ``web`` instead, which only a chat's turn the person asked to search
is given (``add_web_picture`` needs both), and the recipe tools the part ``recipes`` too, given while the recipes feature is on.
``queue_render`` needs the part ``renders`` too: what puts a render on the line, the make area's,
which the routes hand in (``renders.py``). The sprite tools need the part ``sprites``: what makes
a sprite of a frame set, the frames area's, which the routes hand in too (``sprites.py``). The
tools of ``outside.py`` need the part ``agent``, which only an agent's call over ``/agent/tools``
carries, so the board's chat is never offered them; the command-line tools of ``commands.py`` need
it alone, since they act on files and no game. The voice tools (``voices.py``) need the part
``voices``, given while that feature is on, and the sound effects' (``sounds.py``) ``sounds``.
"""

from __future__ import annotations

from ....agent_tools import Tools
from . import (
    catalog_writes,
    characters,
    commands,
    items,
    media,
    outside,
    recipes,
    renders,
    routed,
    runs,
    sounds,
    sprites,
    tools,
    voices,
    web,
)
from .outside import Keeper
from .renders import RenderAsker
from .sprites import SpriteMaker
from .web import WEB, Searcher, addresses_in
from .workbench import (
    AGENT,
    KEEPS,
    LEAVING,
    PART,
    RECIPES,
    RENDERS,
    ROUTES,
    SOUNDS,
    SPRITES,
    VOICES,
    Kept,
    Live,
    Proposed,
    Scratch,
    boards_of,
    caller_on,
    game_of,
)

__all__ = [
    "AGENT",
    "KEEPS",
    "LEAVING",
    "PART",
    "RECIPES",
    "RENDERS",
    "ROUTES",
    "SOUNDS",
    "SPRITES",
    "TOOLS",
    "VOICES",
    "WEB",
    "Keeper",
    "Kept",
    "Live",
    "Proposed",
    "RenderAsker",
    "Scratch",
    "Searcher",
    "SpriteMaker",
    "addresses_in",
    "boards_of",
    "caller_on",
    "game_of",
]

TOOLS = Tools()
for _handler in (
    tools.list_boards,
    tools.read_board,
    tools.new_board,
    tools.add_note,
    tools.add_swatch,
    media.list_pictures,
    characters.list_characters,
    media.add_picture,
    media.add_sound,
    characters.add_character,
    characters.relate_characters,
    media.add_drawing,
    tools.add_group,
    tools.edit_note,
    tools.relate,
    tools.move_into_group,
    tools.remove,
    media.view_picture,
    media.read_palette,
):
    TOOLS.register(_handler.__name__, _handler, needs=(PART,))
for _handler in (recipes.list_recipes, recipes.run_recipe, runs.list_runs):
    TOOLS.register(_handler.__name__, _handler, needs=(PART, RECIPES))
TOOLS.register(renders.list_renders.__name__, renders.list_renders, needs=(PART,))
TOOLS.register(renders.queue_render.__name__, renders.queue_render, needs=(PART, RENDERS))
TOOLS.register(items.give_item.__name__, items.give_item, needs=(PART,))
for _handler in (
    catalog_writes.create_character,
    catalog_writes.add_variation,
    catalog_writes.list_tags,
    catalog_writes.find_tagged,
    catalog_writes.tag,
    catalog_writes.tidy_tags,
):
    TOOLS.register(_handler.__name__, _handler, needs=(PART,))
for _handler in (
    sprites.make_frame_set,
    sprites.list_frame_sets,
    sprites.pick_frames,
    sprites.sequence_frames,
    sprites.remove_background,
    sprites.clean_frames,
    sprites.place_frames,
    sprites.size_frames,
    sprites.warp_frames,
    sprites.make_sheet,
):
    TOOLS.register(_handler.__name__, _handler, needs=(PART, SPRITES))
for _handler in (sprites.assign_animation, sprites.unassign_animation):
    TOOLS.register(_handler.__name__, _handler, needs=(PART,))
for _handler in (outside.list_pipelines, outside.generate):
    TOOLS.register(_handler.__name__, _handler, needs=(AGENT, PART, RENDERS))
TOOLS.register(outside.stop_render.__name__, outside.stop_render, needs=(AGENT, PART))
TOOLS.register(outside.keep_pictures.__name__, outside.keep_pictures, needs=(AGENT, PART, KEEPS))
TOOLS.register(outside.retry_render.__name__, outside.retry_render, needs=(AGENT, PART, RENDERS))
TOOLS.register(
    routed.read_colour_groups.__name__,
    routed.read_colour_groups,
    needs=(AGENT, PART, SPRITES, ROUTES),
)
for _handler in (
    routed.read_catalog,
    routed.edit_character,
    routed.save_catalog_entry,
    routed.take_back,
    routed.export_game,
    routed.list_saved,
    routed.save_prompt,
    routed.save_palette,
    routed.rename_board,
    routed.edit_picture,
    routed.import_files,
):
    TOOLS.register(_handler.__name__, _handler, needs=(AGENT, PART, KEEPS, ROUTES))
for _handler in (outside.view_frames, outside.set_frame_version, outside.change_frame_set):
    TOOLS.register(_handler.__name__, _handler, needs=(AGENT, PART, SPRITES))
for _handler in (
    voices.design_voice,
    voices.list_lines,
    voices.write_lines,
    voices.record_lines,
    voices.pick_takes,
):
    TOOLS.register(_handler.__name__, _handler, needs=(AGENT, PART, ROUTES, VOICES))
for _handler in (sounds.list_sounds, sounds.write_sounds, sounds.make_sounds):
    TOOLS.register(_handler.__name__, _handler, needs=(AGENT, PART, ROUTES, SOUNDS))
for _name, _run in commands.HANDLERS.items():
    TOOLS.register(_name, _run, needs=(AGENT,))
TOOLS.register(web.web_search.__name__, web.web_search, needs=(WEB,))
TOOLS.register(web.web_read.__name__, web.web_read, needs=(WEB,))
TOOLS.register(web.add_web_picture.__name__, web.add_web_picture, needs=(WEB, PART))
TOOLS.check()
