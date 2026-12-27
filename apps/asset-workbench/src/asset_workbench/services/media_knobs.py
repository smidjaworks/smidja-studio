"""Where a video pipeline's own arguments are in its graph: size, length, frame rate, steps.

Generate's how card shows these for a video pipeline (the picture sizes and the sampler
knobs do not say what a clip is). Each is read from what the graph actually holds, never
guessed from a wired value, and each names the node it is set on, so the page sends a
change as an ordinary override (``{node: {widget: value}}``) that comfy-batch patches in.

Two shapes are understood. ComfyUI's MiniMax H3 template sets its size with a
``ResolutionSelector`` (aspect ratio and megapixels, wired into the video node) and its
length with a float primitive titled "duration", in seconds, which a math node turns into
H3's legal frame counts (5, 22, 39 ... at 24 fps). A Wan or Hunyuan graph types its width,
height and frame count straight into its latent node.

A music pipeline has knobs of its own, under ``track``. ComfyUI's MiniMax Music 3 template
caps a song's length with ``max_duration`` on its text encoder (the encoder decides the song's
own length, which sizes the audio, and may end it sooner), and picks a tiled audio decode (less memory for a long song) with an if/else
switch between the tiled and the plain decode node.
"""

from __future__ import annotations

import re

from comfy_batch import auto_map

# The widgets a frame count, a frame rate and a duration go by.
FRAME_WIDGETS = ("length", "num_frames", "frames", "frame_count", "video_length")
FPS_WIDGETS = ("frame_rate", "fps")
_DURATION_TITLE = re.compile(r"duration|seconds|length", re.IGNORECASE)


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _is_link(value) -> bool:
    return isinstance(value, (list, tuple)) and len(value) == 2 and isinstance(value[1], int)


def _title(graph: dict, node_id: str) -> str:
    node = graph.get(node_id, {})
    return (node.get("_meta") or {}).get("title") or node.get("class_type", node_id)


def _feeds(graph: dict, node_id: str) -> list[tuple[str, str]]:
    """``(consumer node, input name)`` for every input wired from ``node_id``."""
    return [
        (other, name)
        for other, node in graph.items()
        for name, value in (node.get("inputs") or {}).items()
        if _is_link(value) and str(value[0]) == node_id
    ]


def combo_options(object_info: dict | None, class_type: str, widget: str) -> list | None:
    """The values a node's choice input allows, as ComfyUI's node info lists them, or None
    when the input is not a choice (or is not known). Both spellings are read: the list as
    the type (``[["a", "b"], {...}]``) and the newer ``["COMBO", {"options": [...]}]``."""
    spec = (object_info or {}).get(class_type, {}).get("input", {})
    entry = {**spec.get("required", {}), **spec.get("optional", {})}.get(widget)
    if not isinstance(entry, (list, tuple)) or not entry:
        return None
    if isinstance(entry[0], (list, tuple)):
        return list(entry[0])
    if (
        entry[0] == "COMBO"
        and len(entry) > 1
        and isinstance(entry[1], dict)
        and isinstance(entry[1].get("options"), list)
    ):
        return list(entry[1]["options"])
    return None


def _size(graph: dict, object_info: dict | None) -> dict | None:
    for node_id, node in graph.items():
        inputs = node.get("inputs") or {}
        aspect, megapixels = inputs.get("aspect_ratio"), _number(inputs.get("megapixels"))
        # A selector counts only when it actually sets a size somewhere.
        if (
            isinstance(aspect, str)
            and megapixels is not None
            and any(name in ("width", "height") for _, name in _feeds(graph, node_id))
        ):
            options = combo_options(object_info, node["class_type"], "aspect_ratio")
            return {
                "mode": "aspect",
                "node": node_id,
                "source": _title(graph, node_id),
                "aspect": {
                    "widget": "aspect_ratio",
                    "value": aspect,
                    "options": options or [aspect],
                },
                "megapixels": {"widget": "megapixels", "value": megapixels},
                "multiple": _number(inputs.get("multiple")),
            }
    try:
        latent = auto_map(graph).latent
    except ValueError:
        latent = None
    inputs = graph.get(latent, {}).get("inputs", {}) if latent else {}
    width, height = _number(inputs.get("width")), _number(inputs.get("height"))
    if width and height:
        return {
            "mode": "wh",
            "node": latent,
            "source": _title(graph, latent),
            "width": int(width),
            "height": int(height),
        }
    return None


# H3's snapping, as its template writes it: max(5, round(a * 24)) + (5 - (... % 17)) % 17.
_PER_SECOND = re.compile(r"round\(\s*a\s*\*\s*(\d+(?:\.\d+)?)\s*\)")
_MINIMUM = re.compile(r"max\(\s*(\d+)\s*,")
_STEP = re.compile(r"%\s*(\d+)")


def _snap(graph: dict, node_id: str) -> dict | None:
    """How a duration becomes frames, when a math node between it and the video says so."""
    for consumer, _ in _feeds(graph, node_id):
        expression = (graph[consumer].get("inputs") or {}).get("expression")
        if not isinstance(expression, str):
            continue
        per_second, minimum, step = (
            _PER_SECOND.search(expression),
            _MINIMUM.search(expression),
            _STEP.search(expression),
        )
        if per_second:
            return {
                "per_second": float(per_second.group(1)),
                "min": int(minimum.group(1)) if minimum else 1,
                "step": int(step.group(1)) if step else 1,
            }
    return None


def frames_for(seconds: float, snap: dict) -> int:
    """The frame count a duration becomes under ``snap``, as the graph's math node works it out.

    Nothing here calls it: the page works it out as the length is typed (``framesFor`` in
    generate_knobs.js). It is kept as the reference that copy follows, with its tests.
    """
    frames = max(snap["min"], round(seconds * snap["per_second"]))
    step = snap["step"]
    return frames + (snap["min"] - frames % step) % step if step > 1 else frames


def _length(graph: dict) -> tuple[dict | None, dict | None]:
    """A duration in seconds (a titled primitive), else a frame count typed into a node."""
    for node_id, node in graph.items():
        value = _number((node.get("inputs") or {}).get("value"))
        if (
            value is not None
            and node.get("class_type", "").startswith("Primitive")
            and _DURATION_TITLE.search(_title(graph, node_id))
        ):
            return {
                "node": node_id,
                "widget": "value",
                "value": value,
                "source": _title(graph, node_id),
                "snap": _snap(graph, node_id),
            }, None
    for prefer_latent in (True, False):
        for node_id, node in graph.items():
            if (
                "latent" in node.get("class_type", "").lower()
                or "video" in node.get("class_type", "").lower()
            ) != prefer_latent:
                continue
            inputs = node.get("inputs") or {}
            for widget in FRAME_WIDGETS:
                if _number(inputs.get(widget)) is not None:
                    return None, {
                        "node": node_id,
                        "widget": widget,
                        "value": int(inputs[widget]),
                        "source": _title(graph, node_id),
                    }
    return None, None


def _fps(graph: dict) -> dict | None:
    for node_id, node in graph.items():
        inputs = node.get("inputs") or {}
        for widget in FPS_WIDGETS:
            if _number(inputs.get(widget)) is not None:
                return {
                    "node": node_id,
                    "widget": widget,
                    "value": inputs[widget],
                    "source": _title(graph, node_id),
                }
    return None


def _steps(graph: dict) -> dict | None:
    from comfy_batch.workflow import knob_node

    try:
        node_map = auto_map(graph)
    except ValueError:
        return None
    node_id = knob_node(graph, node_map, "steps")
    value = _number(graph.get(node_id, {}).get("inputs", {}).get("steps"))
    if value is None:
        return None
    return {
        "node": node_id,
        "widget": "steps",
        "value": int(value),
        "source": _title(graph, node_id),
    }


# A song's length cap, by the widget names an audio model's nodes use, most telling first.
TRACK_LENGTH_WIDGETS = ("max_duration", "duration", "seconds", "audio_length")
# Longest song MiniMax Music 3 makes: its encoder's max_duration goes up to 360 s.
TRACK_MAX_SECONDS = 360


def _track_length(graph: dict) -> dict | None:
    for widget in TRACK_LENGTH_WIDGETS:
        for node_id in sorted(graph):
            value = _number((graph[node_id].get("inputs") or {}).get(widget))
            if value is not None:
                return {
                    "node": node_id,
                    "widget": widget,
                    "value": value,
                    "max": TRACK_MAX_SECONDS,
                    # Only a cap lets a song end sooner, when its lyrics run out.
                    "exact": not widget.startswith("max_"),
                    "source": _title(graph, node_id),
                }
    return None


def _tiled(graph: dict) -> dict | None:
    """The switch that picks the tiled audio decode: ``on`` is the switch value that means tiled."""
    for node_id, node in graph.items():
        inputs = node.get("inputs") or {}
        if not isinstance(inputs.get("switch"), bool):
            continue
        for branch, on in (("on_true", True), ("on_false", False)):
            link = inputs.get(branch)
            if (
                _is_link(link)
                and "tiled" in graph.get(str(link[0]), {}).get("class_type", "").lower()
            ):
                return {
                    "node": node_id,
                    "widget": "switch",
                    "value": inputs["switch"] == on,
                    "on": on,
                    "source": _title(graph, str(link[0])),
                }
    return None


def track_knobs(graph: dict) -> dict:
    """``{length, tiled}`` of a music pipeline, each as the graph holds it, or None."""
    return {"length": _track_length(graph), "tiled": _tiled(graph)}


def media_knobs(graph: dict, object_info: dict | None = None) -> dict:
    """``{size, duration, frames, fps, steps, track}``, each the knob as the graph holds it, or None.

    ``duration`` (seconds, with ``snap`` when the graph rounds it to legal frame counts) and
    ``frames`` exclude each other. ``fps`` is shown, not set: a model renders at its own.
    ``track`` is :func:`track_knobs`, for a music pipeline.
    """
    duration, frames = _length(graph)
    return {
        "size": _size(graph, object_info),
        "duration": duration,
        "frames": frames,
        "fps": _fps(graph),
        "steps": _steps(graph),
        "track": track_knobs(graph),
    }


def length_override(
    graph: dict[str, dict[str, object]], seconds: float
) -> dict[str, dict[str, object]] | None:
    """A clip's length as the overrides of its graph's nodes: its duration in seconds, else its
    frame count at its frame rate, as make moves asks it (``moves_model.ts`` ``lengthOverride``).
    None when the graph has neither."""
    duration, frames = _length(graph)
    if duration:
        return {duration["node"]: {duration["widget"]: seconds}}
    fps = _fps(graph)
    if frames and fps and fps["value"]:
        return {frames["node"]: {frames["widget"]: round(seconds * fps["value"])}}
    return None
