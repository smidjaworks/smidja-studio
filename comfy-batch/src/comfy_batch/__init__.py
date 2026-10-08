"""Run a batch of prompts through ComfyUI and collect the rendered images."""

from .batch import run_batch, write_manifest
from .client import ComfyClient
from .images import output_name, save_image
from .seeds import seed_sequence
from .workflow import (
    NodeMap,
    auto_map,
    find_source_images,
    inject,
    load_workflow,
    param_fields,
    resolve_overrides,
)

__all__ = [
    "ComfyClient",
    "NodeMap",
    "auto_map",
    "find_source_images",
    "inject",
    "load_workflow",
    "output_name",
    "param_fields",
    "resolve_overrides",
    "run_batch",
    "save_image",
    "seed_sequence",
    "write_manifest",
]
