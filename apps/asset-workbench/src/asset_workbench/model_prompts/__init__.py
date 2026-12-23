"""The model prompts: what the server sends the writer's model (and the words it adds to an image
prompt), kept as files beside this module, one prompt a file, ``<group>/<id>.md``.

Called *model prompts* because "prompts" is already the make stage, the prompt library and the
place. The files are read once, through ``workbench_prompts.Registry``, which checks each body
against the variables it declares and renders every sample, so a broken file fails at import.

Code that builds messages takes a ``Render`` (``render`` here, or a fake in a test) as it takes
the model client, rather than reaching for ``PROMPTS``. A user's edits (settings › model prompts)
are one override layer, the settings file's ``model_prompts`` key: the app hands ``use_layer`` a
reader of it as it starts, and ``render`` reads it afresh on every call, so an edit reaches the
next message without a restart. See ``docs/spec/model-prompts.md``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

from prompt_forge.system import PARTS as FORGE_PARTS
from workbench_prompts import PromptState, Registry, Render

PROMPTS = Registry.from_package(__name__)

Layer = Callable[[], Mapping[str, object] | None]


def _no_layer() -> None:
    return None


_layer: Layer = _no_layer


def use_layer(layer: Layer | None) -> None:
    """Read the user's edits from ``layer`` on every render (``None``: the defaults only)."""
    global _layer
    _layer = layer or _no_layer


def state() -> PromptState:
    """The prompts with the user's edits as they stand now."""
    return PROMPTS.state(_layer())


def render(prompt_id: str, /, variant: str | None = None, **values: object) -> str:
    """A model prompt's text (the variant's, when it has one, as the user edited it) with
    ``values`` put in."""
    return state().render(prompt_id, variant, **values)


def json_reply(prompts: Render, shape_id: str) -> str:
    """The lead-in every JSON reply contract shares, with the shape ``shape_id`` holds."""
    return prompts("writer.answer_json", shape=prompts(shape_id))


def forge_parts(prompts: Render) -> dict[str, str]:
    """prompt-forge's embedded pieces as the ``forge.*`` model prompts have them, for its
    ``parts=``: prompt-forge stays standalone, and the app's words reach it.

    Only the built-in forges' pieces (``PARTS``): a forge the person imported (``forges.py``)
    has no model prompt of its own, so it is not edited in settings › model prompts and its
    file's own contract is what the writer is sent. To change it, remove it and import the changed file."""
    parts = {name: prompts(f"forge.{name}") for name in FORGE_PARTS}
    # prompt-forge alone has nobody to ask for the background later, so its own rules still say one.
    parts["qwen"] = "\n\n".join([parts["qwen"], prompts("writer.backdrop")])
    return parts


__all__ = ["PROMPTS", "Render", "forge_parts", "json_reply", "render", "state", "use_layer"]
