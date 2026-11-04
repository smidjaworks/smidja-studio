"""Prompts a workbench sends its models, kept as files: listed once, checked at load, overridable."""

from __future__ import annotations

from .errors import (
    BadRegistry,
    BadTemplate,
    BadValue,
    LockedPrompt,
    MissingVariable,
    PromptError,
    UnknownPrompt,
    UnknownVariable,
)
from .loader import load_directory, load_package, parse
from .model import PromptSpec, Render, Var, split_key
from .registry import Registry
from .state import PromptState

__all__ = [
    "BadRegistry",
    "BadTemplate",
    "BadValue",
    "LockedPrompt",
    "MissingVariable",
    "PromptError",
    "PromptSpec",
    "PromptState",
    "Registry",
    "Render",
    "UnknownPrompt",
    "UnknownVariable",
    "Var",
    "load_directory",
    "load_package",
    "parse",
    "split_key",
]
