"""Every feature the workbench can turn on and off, listed once (settings › features).

A feature is one thing the page shows: each place of the rail (``lib/nav.json``), one
``Feature`` each, with the same id and label (``tests/ui/test_nav.py`` holds them together), and a
part of a place (kind ``part``, under its place): the board's chat, its web search, Comfy
Cloud as generate's ComfyUI, and the sound place's effects. The sound place is the feature
``voices``, the name it came in under, so what was turned on stays on. The guide
is a place too (the docs beside the app), at the rail's foot below the game. Only the
recipes, the catalog, the levels, the story, the board's chat, its web search, Comfy Cloud, the
voices and the sound effects can be turned off; every other place is locked on, since the flow
runs through it. The levels and the story stand on the catalog (a level is one of its areas, a step is where its characters are), as the
voices do, so each requires it: with the catalog off they are not enabled, whatever their own
switch. The sound effects require the voices too: the voice server they are made by is set up there.
The recipes, the levels, the story, the board's chat, its web search, Comfy Cloud, the voices and
the sound effects are experimental; the recipes, web search, Comfy Cloud, the voices and the sound
effects are off until they are turned on. A switch is kept in
``settings.json`` under ``features`` only while it differs from the default
(``services/feature_service.py``).

These are *feature flags*, the page's "features"; the ``features/<area>/`` folders beside this
module are where an area's backend code lives, which is something else. The flags library is
``workbench_flags``. The page and the server read a list the same way: an entry tagged
``feature: "<id>"`` is left out while that feature is not enabled (``FeatureState.filter``,
``lib/flags.ts``). The server's routes do not check flags, but for what a model may reach: a
board chat line with the web is refused while ``WEB_SEARCH`` is off, and the recipe tools are
offered (to the chat and to agents) only while ``RECIPES`` is on (docs/spec/agent-tools.md); and
ComfyUI is sent no key, nor said to have refused one, while ``COMFY_CLOUD`` is off
(``services/comfy_service.py``).
"""

from __future__ import annotations

from workbench_flags import Feature, Registry

# What every place came in: the version the flags came in with, when each was already there.
FIRST = "1.0.0"
# The features the server itself checks: for what a model may reach, and what ComfyUI is sent.
RECIPES = "recipes"
WEB_SEARCH = "web-search"
COMFY_CLOUD = "comfy-cloud"
VOICES = "voices"
SOUND_EFFECTS = "sound-effects"


def _place(id: str, hint: str, *, label: str | None = None, **rules) -> Feature:
    """A place of the rail, named as nav.json names it (its id, unless told)."""
    return Feature(id, "place", label or id, FIRST, hint=hint, **rules)


FEATURES = Registry(
    [
        _place("board", "the game's ideas: pictures, notes and colours", locked=True),
        _place(
            RECIPES,
            "named plans of steps run on the server, from a board to what you keep",
            experimental=True,
            default=False,
        ),
        _place("generate", "the open game's prompts, renders and assets", locked=True),
        _place(
            "edit",
            "a frame set's frames by hand: cut out, paint, resize; every save a version",
            locked=True,
        ),
        _place("sheet", "a sprite sheet of frame sets, and the animations it carries", locked=True),
        _place("layers", "frame sets laid over each other, made into a new set", locked=True),
        _place("assets", "what the game made and keeps", locked=True),
        _place("prompts", "the open game's saved prompts and styles", locked=True),
        _place("catalog", "what the game needs and which of it exists"),
        _place(
            "levels",
            "each area of the catalog as a level",
            requires=("catalog",),
            experimental=True,
        ),
        _place("story", "acts, quests and their steps", requires=("catalog",), experimental=True),
        _place(
            VOICES,
            "who speaks in the game and every line they say, in voices made on this computer; the "
            "voice server is set up in settings › voice server",
            label="sound",
            requires=("catalog",),
            experimental=True,
            default=False,
        ),
        _place("game", "the open game: its disk, pipelines and footage", locked=True),
        _place("guide", "the docs and the guide's runs, beside the app", locked=True),
        Feature(
            "board-chat",
            "part",
            "the board's chat",
            FIRST,
            hint="its model adds, relates and groups things on the board with you",
            parent="board",
            experimental=True,
        ),
        Feature(
            WEB_SEARCH,
            "part",
            "web search in the board's chat",
            FIRST,
            hint=(
                "the chat's model may search the web and read what it finds, when you ask a "
                "line to; pick its provider in settings › web search"
            ),
            parent="board",
            requires=("board-chat",),
            experimental=True,
            default=False,
        ),
        Feature(
            COMFY_CLOUD,
            "part",
            "Comfy Cloud",
            FIRST,
            hint=(
                "renders on Comfy Cloud with a key of yours, as the ComfyUI host; its key goes in "
                "settings › ComfyUI"
            ),
            parent="generate",
            experimental=True,
            default=False,
        ),
        Feature(
            SOUND_EFFECTS,
            "part",
            "sound effects",
            FIRST,
            hint=(
                "the sounds nobody says, a step or a door, made on this computer from what you "
                "describe; smidja-voice downloads their model apart"
            ),
            parent=VOICES,
            requires=("catalog", "voices"),
            experimental=True,
            default=False,
        ),
    ]
)
