"""Name and save the images ComfyUI produced.

ComfyUI names its outputs (``ComfyUI_00012_.png``); we rename each to a stable
``prompt-<p>_<i>`` so a batch's files sort by prompt and are easy to trace back to
the manifest, keeping the extension the render came out as.
"""

from __future__ import annotations

from pathlib import Path


def output_name(prompt_index: int, image_index: int, source_filename: str) -> str:
    """A stable name for one saved image, keeping the render's extension."""
    suffix = Path(source_filename).suffix or ".png"
    return f"prompt-{prompt_index:03d}_{image_index}{suffix}"


def save_image(data: bytes, output_dir: str | Path, name: str) -> Path:
    """Write image bytes under ``output_dir`` and return the path."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / name
    path.write_bytes(data)
    return path
