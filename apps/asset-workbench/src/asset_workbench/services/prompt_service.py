"""The user's edits to the model prompts (settings › model prompts).

What the prompts are is ``model_prompts/``; a user's edits are the settings file's
``model_prompts`` key, ``{id or id@variant: text}``, only what differs from a default, read fresh on
every call like every other setting. A change is checked against the registry and refused with a
code the page can say in its language; a key the file holds that the registry does not list (a
prompt a newer version added, or one an older version had) is kept as it is.
"""

from __future__ import annotations

from collections.abc import Mapping

from sprite_workbench.web.errors import Invalid, Missing
from workbench_prompts import (
    BadTemplate,
    LockedPrompt,
    MissingVariable,
    PromptState,
    UnknownPrompt,
    UnknownVariable,
)

from .. import model_prompts
from .settings_service import SettingsService

KEY = "model_prompts"


class PromptService:
    """The model prompts with the user's edits, and changing them."""

    def __init__(self, settings: SettingsService) -> None:
        self.settings = settings

    def layer(self) -> dict[str, object]:
        """The user's edits as the settings file holds them (anything else read as none)."""
        return _edits(self.settings.get().get(KEY))

    def state(self) -> PromptState:
        return model_prompts.PROMPTS.state(self.layer())

    def answer(self) -> dict:
        """Every prompt and variant with its words, its text now and its default."""
        return {"prompts": self.state().describe()}

    def change(self, changes: Mapping[str, object]) -> dict:
        """Set (a text) or take back (``None``) the prompts ``changes`` names; nothing is written
        when one is refused."""
        _check(changes)
        self.settings.put(
            KEY, lambda kept: model_prompts.PROMPTS.state(_edits(kept)).overrides_after(changes)
        )
        return self.answer()


def _edits(kept: object) -> dict[str, object]:
    return dict(kept) if isinstance(kept, Mapping) else {}


def _check(changes: Mapping[str, object]) -> None:
    """Refuse ``changes`` with the first thing wrong, in a code the page can say."""
    try:
        model_prompts.PROMPTS.check(changes)
    except UnknownPrompt as refused:
        raise Missing(
            "model_prompts.unknown", "there is no model prompt {prompt}", prompt=refused.prompt
        ) from None
    except LockedPrompt as refused:
        raise Invalid(
            "model_prompts.locked",
            "{prompt} is read word for word by the app; it cannot be edited",
            prompt=refused.prompt,
        ) from None
    except UnknownVariable as refused:
        raise Invalid(
            "model_prompts.unknown_variable",
            "{prompt} has no variable ${variable}",
            prompt=refused.prompt,
            variable=refused.variable,
        ) from None
    except MissingVariable as refused:
        raise Invalid(
            "model_prompts.missing_variable",
            "{prompt} needs ${variable}",
            prompt=refused.prompt,
            variable=refused.variable,
        ) from None
    except BadTemplate as refused:
        raise Invalid(
            "model_prompts.bad_template",
            "{prompt} is not a template: write $name for a variable and $$ for a dollar sign",
            prompt=refused.prompt,
        ) from None
