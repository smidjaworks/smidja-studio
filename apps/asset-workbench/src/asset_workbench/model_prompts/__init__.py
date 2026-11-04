"""The model prompts: what the server sends the writer's model (and the words it adds to an image
prompt), kept as files beside this module, one prompt a file, ``<group>/<id>.md``.

Called *model prompts* because "prompts" is already the make stage, the prompt library and the
place. The files are read once, through ``workbench_prompts.Registry``, which checks each body
against the variables it declares and renders every sample, so a broken file fails at import.

Code that builds messages takes a ``Render`` (``render`` here, or a fake in a test) as it takes
the model client, rather than reaching for ``PROMPTS``. Overrides (a user's, a game's) are the
library's ``PromptState`` and are not wired yet. See ``docs/spec/model-prompts.md``.
"""

from __future__ import annotations

from prompt_forge.system import PARTS as FORGE_PARTS
from workbench_prompts import Registry, Render

PROMPTS = Registry.from_package(__name__)


def render(prompt_id: str, /, variant: str | None = None, **values: object) -> str:
    """A model prompt's text (the variant's, when it has one) with ``values`` put in."""
    return PROMPTS.render(prompt_id, variant, **values)


def json_reply(prompts: Render, shape_id: str) -> str:
    """The lead-in every JSON reply contract shares, with the shape ``shape_id`` holds."""
    return prompts("writer.answer_json", shape=prompts(shape_id))


def forge_parts(prompts: Render) -> dict[str, str]:
    """prompt-forge's embedded pieces as the ``forge.*`` model prompts have them, for its
    ``parts=``: prompt-forge stays standalone, and the app's words reach it."""
    return {name: prompts(f"forge.{name}") for name in FORGE_PARTS}


__all__ = ["PROMPTS", "Render", "forge_parts", "json_reply", "render"]
