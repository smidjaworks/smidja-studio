"""asset-workbench's HTTP API, as one bundled OpenAPI schema."""

from __future__ import annotations

import importlib.resources
from pathlib import Path

__all__ = ["get_schema_content", "get_schema_path"]


def get_schema_path() -> Path:
    """Where the bundled ``openapi.yaml`` is.

    The bundle is generated, not tracked: ``sh bundle-schema.sh`` writes it.
    """
    path = Path(str(importlib.resources.files("workbench_api") / "openapi.yaml"))
    if not path.is_file():
        raise FileNotFoundError(
            f"{path} is not bundled yet: run `sh bundle-schema.sh` in schemas/workbench-api"
        )
    return path


def get_schema_content() -> str:
    """The bundled schema's YAML text."""
    return get_schema_path().read_text(encoding="utf-8")
