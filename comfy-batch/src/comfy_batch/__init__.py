"""Run a batch of prompts through ComfyUI and collect the rendered images."""

from .batch import run_batch, write_manifest
from .client import ComfyClient, collect_text
from .describe import describe_image, describe_workflow_ok, patch_describe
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
    "collect_text",
    "describe_image",
    "describe_workflow_ok",
    "find_source_images",
    "inject",
    "load_workflow",
    "output_name",
    "patch_describe",
    "param_fields",
    "resolve_overrides",
    "run_batch",
    "save_image",
    "seed_sequence",
    "write_manifest",
]
