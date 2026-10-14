"""asset-workbench's HTTP API, as one bundled OpenAPI schema."""

from __future__ import annotations

import importlib.resources
from pathlib import Path

__all__ = ["get_schema_content", "get_schema_path"]


def get_schema_path() -> Path:
    """Where the bundled ``openapi.yaml`` is."""
    return Path(str(importlib.resources.files("asset_workbench_api") / "openapi.yaml"))


def get_schema_content() -> str:
    """The bundled schema's YAML text."""
    return (
        importlib.resources.files("asset_workbench_api")
        .joinpath("openapi.yaml")
        .read_text(encoding="utf-8")
    )
