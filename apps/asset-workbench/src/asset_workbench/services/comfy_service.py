"""Builds a comfy-batch client from the settings, lists and imports workflows.

A factory rather than a held client, so a changed ComfyUI host takes effect on
the next render. Everything asks the host in use, unless it is asked inside
:meth:`ComfyService.on`, which sends it to another saved one: the render line runs a job
there when the job was asked for that host, or its pipeline runs on it
(:meth:`ComfyService.host_for`). Tests pass their own factory to keep off the network. A hosted
ComfyUI (Comfy Cloud) asks for a key: the one stored for the host in force is read
from the OS keyring for each client and handed to the factory as ``comfy_api_key``,
never kept or said here, and never sent to another host. Comfy Cloud is experimental
(``comfy-cloud``, off until turned on in settings › features), and this is the one place the
server asks: while it is off no key is read or sent, whatever the keyring holds, the host is
asked as a ComfyUI of one's own, and a host that asks for a key has simply failed
(``upstream.comfy``), never ``comfy.key_refused`` or ``comfy.key_needed``. A
workflow's pipeline type (image / video / audio / text) is read off the graph's node
class_types, so the page can tell presets apart at a glance, and says which node gave it
away. A wrong guess is corrected with a kind set by hand, kept beside the preset.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Protocol, TypedDict, TypeVar, cast

from sprite_workbench.web.errors import Conflict, Exists, Gone, Invalid, error_body
from workbench_audit import audited_calls
from workbench_core.jsonstore import read_json
from workbench_fs import write_atomic

from .. import game_ids, saved_connections, settings
from .. import media as media_kinds
from ..feature_registry import COMFY_CLOUD
from ..sources import same_path
from .feature_service import FeatureService
from .media_knobs import combo_options
from .pipeline_takes import Takes, said, say, takes_file, takes_of
from .settings_service import SettingsService

log = logging.getLogger(__name__)

# Where a preset can live, in the order the dialog lists them.
SCOPES = ("project", "global", "starter")
PROJECT_DIR = "pipelines"
STARTER_DIR = Path(__file__).resolve().parent.parent / "starters"

# Workflows are exported as .json; only files count as templates.
_WORKFLOW_SUFFIX = ".json"

# Output-node signatures that give a workflow away as video or audio; anything
# else is taken as image, the common case.
_VIDEO_MARKERS = ("videocombine", "savevideo", "createvideo")

KINDS = media_kinds.IDS
# Every seed is below this, the range comfy-batch draws its random seeds from: a seed a
# render was made with can always be asked for again, and the next ones counted on from it.
SEED_LIMIT = 2**32
# A kind set by hand lives in `<preset>.kind` beside the preset: not a .json, so it is never
# listed as a preset, and the graph itself stays exactly what ComfyUI exported.
_KIND_SUFFIX = ".kind"

# A reachability check answers in seconds, and one answer is shared for a few seconds so
# every open page polling, and the check before a render, cost ComfyUI one request.
HEALTH_TIMEOUT_S = 3.0
HEALTH_TTL_S = 5.0

# The secret a hosted ComfyUI is sent (settings_registry.py); the factory's settings carry it
# under the same name, and whether Comfy Cloud is on (feature_registry.py) as ``comfy_cloud``.
KEY_SETTING = "comfy_api_key"
CLOUD_TOLD = "comfy_cloud"


# The calls to ComfyUI that the audit trail records, and what each says about itself.
COMFY_AUDITED = {
    "queue": {"target": lambda graph, *_, **__: f"{len(graph)} nodes"},
    "await_prompt": {
        "target": lambda prompt_id, *_, **__: prompt_id,
        "outcome": lambda entry: (
            f"{sum(len(o.get('images') or []) for o in (entry.get('outputs') or {}).values())} outputs"
        ),
    },
    "interrupt": {"target": lambda prompt_id, *_, **__: prompt_id, "outcome": lambda where: where},
    "upload_image": {"target": lambda data, filename, *_, **__: f"{filename} · {len(data)} bytes"},
}


class Failure(TypedDict):
    """The API's Error object (``docs/spec/errors.md``), kept on a job that failed."""

    code: str
    message: str
    params: dict[str, object]
    errors: list[dict[str, object]]


def comfy_failure(exc: BaseException) -> Failure | None:
    """How a job that waited on ComfyUI failed, as an Error object the page says in its own
    words: ComfyUI forgot the prompt (``comfy.prompt_gone``: it restarted while the job waited,
    or the prompt was taken off its queue there), or it stopped answering and did not come back
    (``comfy.unreachable``), or the host would not take the key (``comfy.key_refused``,
    ``comfy.key_needed``). None for any other failure, which is said in its own words."""
    import comfy_batch

    if isinstance(exc, comfy_batch.Refused):
        return key_refusal(exc)
    if isinstance(exc, comfy_batch.Gone):
        return _failure(
            error_body(
                "comfy.prompt_gone",
                "ComfyUI no longer knows this render: it restarted, or the render was taken off its "
                "queue there",
            )
        )
    if isinstance(exc, comfy_batch.Unreachable):
        return _failure(
            error_body("comfy.unreachable", "ComfyUI stopped answering and did not come back")
        )
    return None


def _failure(body: dict[str, object]) -> Failure:
    """The Error object ``error_body`` made, as the type it is."""
    return cast("Failure", body)


def key_refusal(exc: BaseException) -> Failure:
    """A host that would not take the key, as an Error object: the key it was sent is wrong
    (``comfy.key_refused``), or it asks for one and none is stored (``comfy.key_needed``).
    The sentence is this server's, so nothing the host answered is repeated."""
    if getattr(exc, "keyed", True):
        return _failure(
            error_body(
                "comfy.key_refused",
                "ComfyUI refused the API key; store a working one in settings › ComfyUI",
            )
        )
    return _failure(
        error_body(
            "comfy.key_needed",
            "this ComfyUI asks for an API key and none is stored; store one in settings › ComfyUI",
        )
    )


def _default_factory(settings: dict):
    from comfy_batch import ComfyClient

    return ComfyClient(
        settings["comfy_host"],
        api_key=settings.get(KEY_SETTING) or None,
        # Off, even cloud.comfy.org is asked as a ComfyUI of one's own.
        cloud=None if settings.get(CLOUD_TOLD) else False,
    )


class _Keyless:
    """A client while Comfy Cloud is off: it was handed no key, and a host that asks for one
    (``Refused``) has failed like any host that will not answer, in its own words, so nothing
    asks for a key the page has no row for."""

    def __init__(self, client: object) -> None:
        self._client = client

    def __getattr__(self, name: str) -> object:
        value = getattr(self._client, name)
        if not callable(value):
            return value

        def call(*args: object, **kwargs: object) -> object:
            from comfy_batch.client import ComfyError, Refused

            try:
                return value(*args, **kwargs)
            except Refused as exc:
                raise ComfyError(str(exc)) from None

        return call


Client = TypeVar("Client")


def _keyless(client: Client) -> Client:
    """``client`` as a ``_Keyless`` stands in for it: every attribute passed through."""
    return cast("Client", _Keyless(client))


# A host that would not take the key: the wrong one, or none where one is asked for.
KEY_CODES = ("comfy.key_refused", "comfy.key_needed")


def _health_error(exc: BaseException, host: str) -> Failure:
    """Why a health check failed, as an Error object: the key was not taken, or (anything
    else) the host could not be reached."""
    import comfy_batch

    if isinstance(exc, comfy_batch.Refused):
        return key_refusal(exc)
    return _failure(
        error_body(
            "upstream.comfy", str(exc) or f"could not reach ComfyUI at {host}", {"host": host}
        )
    )


# How long a ComfyUI is waited for to unload its models, looked at this often; it is done once two
# looks find the same room on the card, give or take.
FREE_S = 8.0
FREE_LOOK_S = 0.5
SAME_ROOM = 64 * 2**20


class _Stats(Protocol):
    def system_stats(self, timeout: float) -> object: ...


class _Holds(_Stats, Protocol):
    def free_memory(self, timeout: float) -> None: ...


def _room_on_card(client: _Stats) -> int | None:
    """The bytes free on the first card a ComfyUI sees; None when it says nothing of one."""
    stats = client.system_stats(timeout=FREE_S)
    devices = stats.get("devices") if isinstance(stats, dict) else None
    first = devices[0] if isinstance(devices, list) and devices else None
    free = first.get("vram_free") if isinstance(first, dict) else None
    return free if isinstance(free, int) else None


def _wait_until_freed(client: _Stats) -> None:
    """ComfyUI answers a ``/free`` at once and does it a moment later."""
    room = _room_on_card(client)
    until = time.monotonic() + FREE_S
    while room is not None and time.monotonic() < until:
        time.sleep(FREE_LOOK_S)
        now = _room_on_card(client)
        if now is None or abs(now - room) < SAME_ROOM:
            return
        room = now


def _asked(client: object, host: str) -> dict[str, object]:
    """What ``host`` said asked for its version with a short timeout: ``{ok, host, version, ms}``
    or ``{ok: False, host, error, ms}``; never raises."""
    started = time.perf_counter()
    try:
        stats = cast("_Stats", client).system_stats(timeout=HEALTH_TIMEOUT_S)
        system = stats.get("system") if isinstance(stats, dict) else None
        answer = {"ok": True, "host": host, "version": (system or {}).get("comfyui_version")}
    except Exception as exc:  # noqa: BLE001 -- any failure to answer means "not reachable"
        answer = {"ok": False, "host": host, "error": _health_error(exc, host)}
    answer["ms"] = round((time.perf_counter() - started) * 1000)
    return answer


def read_graph(path: Path) -> dict[str, object]:
    """A workflow file's graph; empty when it is unreadable or not an object. One of ComfyUI's
    plain saves, put in the folder by hand, is read as the graph it would run."""
    from comfy_batch import is_plain_save, to_api

    graph = read_json(Path(path))
    if is_plain_save(graph):
        try:
            return dict(to_api(graph))
        except ValueError:  # an older save, or one only ComfyUI's page can resolve
            return {}
    return graph


def _class_types(path: Path) -> set[str]:
    """The set of node class_types in a workflow, or empty if unreadable."""
    types = set()
    for node in read_graph(path).values():
        if isinstance(node, dict) and isinstance(node.get("class_type"), str):
            types.add(node["class_type"])
    return types


def check_graph(graph: dict, object_info: dict) -> dict:
    """What a workflow needs that this ComfyUI does not have: ``missing``, the node classes it
    lacks, and ``values``, each choice input set to something its list does not offer (a
    checkpoint, a LoRA, a VAE not in its folder), as ``{node, class_type, input, value}``; and
    ``unset``, each input a node must be given and is not, as ``{node, class_type, input}``.

    Only literal strings are compared; a link to another node or a number never is, nor an
    input of a class ComfyUI does not know (that is in ``missing`` already).
    """
    missing, values = set(), []
    for node_id, node in graph.items():
        if not isinstance(node, dict) or not isinstance(node.get("class_type"), str):
            continue
        cls = node["class_type"]
        if cls not in object_info:
            missing.add(cls)
            continue
        for name, value in (node.get("inputs") or {}).items():
            if not isinstance(value, str):
                continue
            options = combo_options(object_info, cls, name)
            if options is not None and value not in options:
                values.append(
                    {"node": str(node_id), "class_type": cls, "input": name, "value": value}
                )
    return {
        "missing": sorted(missing),
        "values": values,
        "unset": _unset_inputs(graph, object_info),
    }


# Required inputs a graph may hold under other names (``images.image_1``), or not at all: those
# that grow, and the view a comparing node only draws.
_NOT_BY_NAME = (
    "COMFY_AUTOGROW_V3",
    "COMFY_DYNAMICSLOT_V3",
    "COMFY_DYNAMICGROUP_V3",
    "IMAGECOMPARE",
)


class _NodeInfo(TypedDict, total=False):
    """What is read here of a class's entry in ComfyUI's node info."""

    input: dict[str, dict[str, object]]
    output_node: bool


class UnsetInput(TypedDict):
    node: str
    class_type: str
    input: str


def _unset_inputs(
    graph: Mapping[str, object], object_info: Mapping[str, object]
) -> list[UnsetInput]:
    """The required inputs nothing is given to, on the nodes that something saved is made from:
    ComfyUI refuses those, and never looks at a node left aside."""
    unset: list[UnsetInput] = []
    for node_id, class_type, given in _running(graph, object_info):
        info = cast("_NodeInfo", object_info.get(class_type) or {})
        required = (info.get("input") or {}).get("required") or {}
        unset += [
            UnsetInput(node=node_id, class_type=class_type, input=name)
            for name, spec in required.items()
            if name not in given
            and not (isinstance(spec, list | tuple) and spec and spec[0] in _NOT_BY_NAME)
        ]
    return unset


def _running(
    graph: Mapping[str, object], object_info: Mapping[str, object]
) -> list[tuple[str, str, dict[str, object]]]:
    """The nodes a run goes through, in the graph's order, each ``(id, class, inputs)``: the ones
    ComfyUI calls outputs, and every node their wires come from."""
    from comfy_batch.graph import is_link

    nodes: dict[str, tuple[str, str, dict[str, object]]] = {}
    for at, node in graph.items():
        if isinstance(node, dict) and isinstance(node.get("class_type"), str):
            nodes[str(at)] = (str(at), node["class_type"], node.get("inputs") or {})
    left = [
        at
        for at, (_, class_type, _) in nodes.items()
        if cast("_NodeInfo", object_info.get(class_type) or {}).get("output_node") is True
    ]
    seen: set[str] = set()
    while left:
        at = left.pop()
        if at in seen or at not in nodes:
            continue
        seen.add(at)
        left += [str(value[0]) for value in nodes[at][2].values() if is_link(value)]
    return [node for at, node in nodes.items() if at in seen]


def _source_labels(path: Path) -> list[str]:
    """The labels of a workflow's ``LoadImage`` nodes: what it needs a picture for."""
    from comfy_batch import find_source_images

    graph = read_graph(path)
    if not graph:
        return []
    try:
        return [found["label"] for found in find_source_images(graph)]
    except (TypeError, AttributeError):
        return []


def prompt_enhancer(path: Path) -> dict | None:
    """The switch that sends the prompt through an LLM that rewrites it, or None (comfy-batch's
    ``find_prompt_enhancer``): an edit may skip it, which is far quicker."""
    from comfy_batch import auto_map, find_prompt_enhancer, with_takes

    graph = with_takes(read_graph(path), said(path))
    if not graph:
        return None
    try:
        return find_prompt_enhancer(graph, auto_map(graph))
    except (ValueError, TypeError, AttributeError, KeyError):
        return None


def guess_kind(path: Path) -> tuple[str, str | None]:
    """image / video / audio / text, inferred from the workflow's output nodes, and the
    class_type that decided it (None when nothing did and image is the fallback).

    ``text`` is a workflow that reads a picture and answers in words (a Generate
    Text node and nothing that saves a file); it is never offered for rendering.

    Tolerant: a file that will not parse is called ``image`` rather than an
    error, since this only decides which kind a preset wears.
    """
    types = sorted(_class_types(path))
    for t in types:
        if any(m in t.lower() for m in _VIDEO_MARKERS):
            return "video", t
    for t in types:
        low = t.lower()
        if "saveaudio" in low or ("audio" in low and "save" in low):
            return "audio", t
    savers = [t for t in types if "save" in t.lower() or t.lower() == "previewimage"]
    readers = [t for t in types if t.lower() == "textgenerate"]
    if readers and not savers:
        return "text", readers[0]
    return "image", (savers[0] if savers else None)


# What a saving node writes, when its class says so rather than a widget.
_FORMAT_OF_SAVER = {
    "saveimage": "png",
    "saveaudio": "flac",
    "saveaudiomp3": "mp3",
    "saveaudioopus": "opus",
    "saveanimatedwebp": "webp (animated)",
    "saveanimatedpng": "png (animated)",
}
_FRAME_WIDGETS = ("length", "num_frames", "frames", "frame_count", "video_length")
_FPS_WIDGETS = ("frame_rate", "fps")
_SECONDS_WIDGETS = ("seconds", "duration")


def _number(value) -> float | None:
    """A literal widget value as a number; a wire (a list) or a bool is not one."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


# A graph node: its class and its inputs. A row of what a render comes out as.
Node = tuple[str, dict[str, object]]
ShapeRow = dict[str, str | None]


def _nodes(path: Path) -> list[Node]:
    return [
        (n["class_type"], n.get("inputs") or {})
        for _, n in sorted(read_graph(path).items())
        if isinstance(n, dict)
        and isinstance(n.get("class_type"), str)
        and isinstance(n.get("inputs") or {}, dict)
    ]


def _first(nodes, widgets, prefer=lambda ct: True):
    """The first literal number among ``widgets`` on a node, preferring nodes ``prefer`` likes."""
    for wanted in (True, False):
        for class_type, inputs in nodes:
            if prefer(class_type) != wanted:
                continue
            for widget in widgets:
                value = _number(inputs.get(widget))
                if value is not None:
                    return value, class_type
    return None, None


def read_shape(path: Path, kind: str) -> list[ShapeRow]:
    """What one render of the workflow comes out as, read from its saved widgets:
    ``[{"label", "value", "source"}]`` for size, length and format, each naming the
    node it came from. Anything wired rather than typed in is left out, not guessed.
    A music graph (MiniMax Music 3) also says what it takes (a caption and lyrics), its
    length cap and how its audio is decoded; it goes first when it is there.
    """
    nodes = _nodes(path)
    shape: list[ShapeRow] = []
    latent = lambda ct: "latent" in ct.lower()  # noqa: E731 -- a one-line preference

    width, from_w = _first(nodes, ("width",), latent)
    height, _ = _first([n for n in nodes if n[0] == from_w], ("height",))
    if width and height and kind in ("image", "video"):
        shape.append({"label": "size", "value": f"{int(width)}×{int(height)}", "source": from_w})

    if kind == "video":
        shape.extend(_video_length(nodes, latent))
    if kind == "audio":
        seconds, from_s = _first(nodes, _SECONDS_WIDGETS, latent)
        if seconds:
            singer = next((ct for ct, inputs in nodes if "lyrics" in inputs), None)
            if singer:
                shape.append({"label": "takes", "value": "a caption + lyrics", "source": singer})
            shape.append({"label": "length", "value": f"{seconds:g} s", "source": from_s})
        else:
            shape.extend(_song_shape(path))

    shape.extend(_saved_as(nodes))
    return shape


def _video_length(nodes: list[Node], latent: Callable[[str], bool]) -> list[ShapeRow]:
    """A video graph's length: its frames and fps, whichever of them are typed in."""
    frames, from_f = _first(nodes, _FRAME_WIDGETS, latent)
    fps, from_r = _first(nodes, _FPS_WIDGETS)
    if frames and fps:
        return [
            {
                "label": "length",
                "source": f"{from_f}, {from_r}",
                "value": f"{int(frames)} frames at {fps:g} fps ≈ {frames / fps:.1f} s",
            }
        ]
    if frames:
        return [{"label": "length", "value": f"{int(frames)} frames", "source": from_f}]
    if fps:
        return [{"label": "length", "value": f"{fps:g} fps", "source": from_r}]
    return []


def _saved_as(nodes: list[Node]) -> list[ShapeRow]:
    """What the first saving node writes, as one ``saves as`` row; none when none says."""
    for class_type, inputs in nodes:
        low = class_type.lower()
        fmt = inputs.get("format")
        if isinstance(fmt, str) and ("save" in low or "combine" in low):
            # VHS writes "video/h264-mp4": the container after the dash, the codec before it.
            media, _, rest = fmt.partition("/")
            codec, _, container = rest.rpartition("-")
            value = f"{container} ({codec})" if codec and container else (rest or media)
            return [{"label": "saves as", "value": value, "source": class_type}]
        if low in _FORMAT_OF_SAVER:
            return [{"label": "saves as", "value": _FORMAT_OF_SAVER[low], "source": class_type}]
    return []


def _song_shape(path: Path) -> list[ShapeRow]:
    """A music graph's takes, length cap and decode, from where it holds them; none for another."""
    from .media_knobs import (
        track_knobs,  # media_knobs imports comfy_batch; keep it off the import path
    )

    graph = read_graph(path)
    if not graph:
        return []
    track = track_knobs({k: v for k, v in graph.items() if isinstance(v, dict)})
    shape = []
    length = track["length"]
    if length:
        node = graph.get(length["node"])
        inputs = node.get("inputs") if isinstance(node, dict) else None
        lyrics = isinstance(inputs, dict) and "lyrics" in inputs
        if lyrics:
            shape.append(
                {"label": "takes", "value": "a caption + lyrics", "source": length["source"]}
            )
        shape.append(
            {
                "label": "length",
                "value": f"up to {length['value']:g} s" + ("; the lyrics set it" if lyrics else ""),
                "source": length["source"],
            }
        )
    if track["tiled"]:
        shape.append(
            {
                "label": "decode",
                "value": "tiled" if track["tiled"]["value"] else "in one go",
                "source": track["tiled"]["source"],
            }
        )
    return shape


# The loader widgets that name a workflow's model, the main one first: a text pipeline
# has only its text encoder to go by.
_MODEL_WIDGETS = ("unet_name", "ckpt_name", "model_name", "clip_name")
# A file name's words from the first of these on say how it was stored, not what it is:
# qwen_image_2.1_int8_convrot -> qwen image 2.1.
_STORAGE_WORD = re.compile(
    r"^(fp\d+|bf16|int\d+|nvfp4|awq|gguf|q\d\w*|scaled|pruned|convrot|dit|ema|e4m3fn|e5m2)$"
)
_TASKS = {
    "image": ("text to image", "image to image"),
    "video": ("text to video", "image to video"),
    "audio": ("text to audio", "image to audio"),
    "text": ("describe image", "describe image"),
}


def read_model(path: Path) -> str | None:
    """The model a workflow loads, as words from its loader's file name; None when no
    loader names one (`sd_xl_base_1.0.safetensors` -> `sd xl base 1.0`)."""
    nodes = _nodes(path)
    for widget in _MODEL_WIDGETS:
        for _, inputs in nodes:
            value = inputs.get(widget)
            if isinstance(value, str) and value.strip():
                stem = Path(value.replace("\\", "/")).name
                stem = (
                    stem.rsplit(".", 1)[0]
                    if "." in stem and not stem.rsplit(".", 1)[1].isdigit()
                    else stem
                )
                words = []
                for word in re.split(r"[_\-\s]+", stem):
                    if _STORAGE_WORD.match(word.lower()):
                        break
                    if word:
                        words.append(word.lower())
                return " ".join(words) or None
    return None


def title_of(name: str, kind: str, model: str | None, needs: list[str], shape: list[dict]) -> str:
    """What the dialog calls a preset: its model and task (`qwen image 2.1 · image to image`),
    or the file name without `.json` when no loader names a model."""
    if model is None:
        return name[: -len(_WORKFLOW_SUFFIX)] if _is_workflow_name(name) else name
    task = _TASKS.get(kind, _TASKS["image"])[1 if needs else 0]
    if kind == "audio" and any(fact["label"] == "takes" for fact in shape):
        task = "text to song"
    return f"{model} · {task}"


def _kind_file(path: Path) -> Path:
    return path.with_name(path.name + _KIND_SUFFIX)


def _kind_set_by_hand(path: Path) -> str | None:
    """The kind set by hand for a preset, or None; an unreadable or unknown one is ignored."""
    try:
        kind = _kind_file(path).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return kind if kind in KINDS else None


def graph_key(graph: dict[str, object]) -> str:
    """What a graph is, whatever its file's name or the order its keys were written in: the
    sha256 of its JSON with sorted keys and no spaces. Two presets with one key are one graph."""
    canonical = json.dumps(graph, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_workflow_name(name: str) -> bool:
    """Whether a file name is a preset's: ``.json`` in any case (``.JSON`` from Windows)."""
    return name.lower().endswith(_WORKFLOW_SUFFIX)


def workflow_files(directory: Path) -> list[Path]:
    """The presets of ``directory``, by name without case, then exactly (the same on every
    system); a glob would miss ``.JSON`` where case is told apart."""
    return sorted(
        (p for p in directory.iterdir() if _is_workflow_name(p.name) and p.is_file()),
        key=lambda p: (p.name.lower(), p.name),
    )


def _twin(directory: Path, key: str) -> Path | None:
    """The preset in `directory` whose graph has `key`, or None; an unreadable one is no twin."""
    if not directory.is_dir():
        return None
    for path in workflow_files(directory):
        graph = read_graph(path)
        if graph and graph_key(graph) == key:
            return path
    return None


def _dedupe(path: Path) -> Path:
    """`path`, or the first `<stem>-N.json` beside it that is free."""
    if not path.exists():
        return path
    stem, suffix = path.stem, path.suffix
    index = 2
    while True:
        candidate = path.with_name(f"{stem}-{index}{suffix}")
        if not candidate.exists():
            return candidate
        index += 1


class _Runs(Protocol):
    """What :class:`StoppableClient` needs of a ComfyUI client."""

    def queue(self, graph: dict[str, object]) -> str: ...

    def interrupt(self, prompt_id: str) -> str: ...


class StoppableClient:
    """A ComfyUI client whose run another thread can stop (a page that left, ``web/leaving.py``):
    it remembers the prompt it queued last, :meth:`stop` interrupts that one, and nothing is
    queued once stopped. Everything else is the client's own."""

    def __init__(self, client: _Runs) -> None:
        self._client = client
        self._queued: str | None = None
        self._stopped = False

    def queue(self, graph: dict[str, object]) -> str:
        if self._stopped:
            from comfy_batch import Interrupted

            raise Interrupted("stopped before it was queued")
        self._queued = self._client.queue(graph)
        if self._stopped:  # while ComfyUI was taking it: `stop` had no id to interrupt
            from comfy_batch import Interrupted

            self._client.interrupt(self._queued)
            raise Interrupted("stopped as it was queued")
        return self._queued

    def stop(self) -> None:
        self._stopped = True
        if self._queued is not None:
            self._client.interrupt(self._queued)

    def __getattr__(self, name: str) -> object:
        return getattr(self._client, name)


# The saved host (its id) that what is asked now goes to (``ComfyService.on``); None: the one in use.
_ASKED_HOST: ContextVar[str | None] = ContextVar("comfy_asked_host", default=None)


class _Asked:
    """What one ComfyUI host was last asked: its health and its node info. Each host has its
    own, so one that is slow to answer, or does not, holds up nothing asked of another."""

    def __init__(self) -> None:
        self.health_lock = threading.Lock()
        self.health: tuple[float, dict[str, object]] | None = None  # (monotonic time asked, answer)
        # A digest of the key that answer was asked with (never the key): a changed one asks afresh.
        self.health_key = ""
        # ComfyUI builds /object_info on its one event loop, seconds on a big install, and
        # answers nothing else meanwhile. So one ask at a time, its answer shared with whoever
        # waited for it; and while it is being answered, ComfyUI is plainly up.
        self.info_lock = threading.Lock()
        self.info: dict[str, object] | None = None
        self.info_count = 0  # asks finished, so a waiting caller sees one finished meanwhile
        self.info_asking = False


class HostListed(TypedDict):
    """One saved ComfyUI host as ``GET /comfy/hosts`` lists it."""

    id: str
    name: str
    url: str
    in_use: bool
    health: dict[str, object]
    pipelines: list[str]


class ComfyService:
    """Hands out a ComfyUI client, and lists, resolves and imports presets."""

    def __init__(
        self,
        settings: SettingsService,
        factory: Callable[[dict], object] | None = None,
    ) -> None:
        self._settings = settings
        self._features = FeatureService(settings)
        self._factory = factory or _default_factory
        self._asked_lock = threading.Lock()
        self._asked: dict[str, _Asked] = {}  # by the host's address

    def _asked_of(self, host: str) -> _Asked:
        with self._asked_lock:
            return self._asked.setdefault(host, _Asked())

    @contextmanager
    def on(self, host_id: str | None) -> Iterator[None]:
        """What is asked of ComfyUI inside goes to the saved host ``host_id``; with None, to the
        one in use, whichever that is as it is asked. A host no longer saved is refused."""
        if host_id is not None:
            saved_connections.host(self._settings.get(), host_id)
        before = _ASKED_HOST.set(host_id)
        try:
            yield
        finally:
            _ASKED_HOST.reset(before)

    def host_for(
        self, ref: str | None, project: Path | None = None, asked: str | None = None
    ) -> str | None:
        """The saved host a run of the pipeline ``ref`` goes to: the one ``asked`` for (refused
        when none is saved under that id), else the one the pipeline runs on. None is the host in
        use as the run starts, so a waiting run follows a switch, as it always did."""
        told = self._settings.get()
        if asked is not None:
            return saved_connections.host(told, asked)["id"]
        return (
            saved_connections.pipeline_host(told, self._pipeline_key(ref, project)) if ref else None
        )

    def _pipeline_key(self, ref: str, project: Path | None, *, new: bool = False) -> str:
        """What a pipeline is kept under in ``pipeline_hosts``: its ref, a game's own under the
        game's id (``new``: given one when it has none), since every game has a ``project:``."""
        scope, _, name = ref.partition(":")
        if not name or scope not in SCOPES:
            is_own = project is not None and (Path(project) / PROJECT_DIR / ref).is_file()
            scope, name = ("project" if is_own else "global"), ref
        if scope != "project" or project is None:
            return f"{scope}:{name}"
        game = game_ids.of(project) if new else game_ids.read(project)
        return f"project:{game}:{name}"

    def _told(self, host: str | None = None) -> dict[str, object]:
        """The settings a client is made from: with the key stored for the host in force (or
        ``host``, another saved one) while Comfy Cloud is on, and none (``""``) while it is off."""
        told = self._settings.get()
        asked = _ASKED_HOST.get()
        if host is None and asked is not None:
            host = saved_connections.host(told, asked)["url"]
        cloud = self._features.state().is_enabled(COMFY_CLOUD)
        told[CLOUD_TOLD] = cloud
        if host is not None:
            told["comfy_host"] = host
        host = str(told["comfy_host"])
        told[KEY_SETTING] = self._settings.secret(KEY_SETTING, host) if cloud else ""
        return told

    def client(self):
        """A client for the host in force (:meth:`on`), with the key stored for it (only while Comfy Cloud
        is on: off, a ``_Keyless`` one). What it sends ComfyUI is audited; its reads (the health
        check, the node list) are not."""
        return self._client_of(self._told())

    def _client_of(self, told: dict[str, object]):
        client = audited_calls(self._factory(told), "comfy", COMFY_AUDITED)
        return client if told[CLOUD_TOLD] else _keyless(client)

    def let_go_of_memory(self) -> None:
        """Have every saved ComfyUI on this computer unload its models, so another program's fits
        on the card, and wait until it has; it loads them again with its next render. One
        elsewhere, or not answering, is left."""
        import comfy_batch

        saved = [str(host["url"]) for host in saved_connections.hosts(self._settings.get())]
        for host in dict.fromkeys([str(self._told()["comfy_host"]), *saved]):
            if not saved_connections.is_here(host):
                continue
            client = cast("_Holds", self._client_of(self._told(host)))
            try:
                client.free_memory(timeout=FREE_S)
                _wait_until_freed(client)
            except (comfy_batch.ComfyError, OSError) as error:
                log.info("the ComfyUI at %s kept its memory: %s", host, error)

    @staticmethod
    def media_of(path: Path) -> str:
        """What the workflow at ``path`` makes, as a render's file is told: ``video`` (a clip),
        ``audio`` (a track), else ``image``. Its kind as set by hand, else as read off its graph."""
        kind = _kind_set_by_hand(path) or guess_kind(path)[0]
        return kind if kind in ("video", "audio") else "image"

    def stoppable(self) -> StoppableClient:
        """A client whose run can be stopped from another thread (a request whose page left)."""
        return StoppableClient(cast("_Runs", self.client()))

    def health(self, force: bool = False) -> dict:
        """Whether ComfyUI answers, asked with a short timeout; never raises.

        ``{"ok": True, "host", "version", "ms"}`` or ``{"ok": False, "host", "error", "ms"}`` (``error`` an Error object).
        An answer is reused for ``HEALTH_TTL_S`` unless ``force``; a changed host or key is
        always asked afresh. A host that will not take the key is not "unreachable": its
        error says so (``comfy.key_refused``, ``comfy.key_needed``). While this server is being sent ComfyUI's node info, the
        last answer stands: ComfyUI is busy answering, and a check sent then would wait
        behind it and time out, calling a working ComfyUI offline.
        """
        told = self._told()
        host, secret = str(told["comfy_host"]), str(told[KEY_SETTING] or "")
        key = hashlib.sha256(secret.encode("utf-8")).hexdigest() if secret else ""
        kept = self._asked_of(host)
        with kept.health_lock:
            now = time.monotonic()
            if key != kept.health_key:
                kept.health, kept.health_key = None, key
            if kept.health is not None:
                asked_at, last = kept.health
                if last["ok"] and kept.info_asking:
                    return last
                if not force and now - asked_at < HEALTH_TTL_S:
                    return last
            answer = _asked(self.client(), host)
            kept.health = (time.monotonic(), answer)
            return answer

    def forget(self) -> None:
        """Drop what was asked of every host (its health, its node info): the saved hosts
        changed, and what one said may not be another's."""
        with self._asked_lock:
            self._asked = {}

    def host_called(self, said: str) -> str:
        """The id of the saved host ``said`` names, by its id or its name; refused when none is."""
        return saved_connections.host_called(self._settings.get(), said)["id"]

    def host_names(self) -> dict[str, str]:
        """Each saved host's name by its id, asking none of them."""
        return {host["id"]: host["name"] for host in saved_connections.hosts(self._settings.get())}

    def hosts(self, project: Path | None = None) -> list[HostListed]:
        """Every saved host: whether it is the one in use, whether it answers (:meth:`health`,
        asked of all at once, so one that is down keeps nobody waiting for the others), and the
        pipelines here that run on it whichever is in use."""
        told = self._settings.get()
        placed = [(w["ref"], w["host"]) for w in self.workflows(project)]

        def listed(saved: saved_connections.ComfyHost) -> HostListed:
            with self.on(saved["id"]):
                health = self.health()
            return {
                "id": saved["id"],
                "name": saved["name"],
                "url": saved["url"],
                "in_use": saved["id"] == told[saved_connections.HOST_IN_USE],
                "health": health,
                "pipelines": [ref for ref, host in placed if host == saved["id"]],
            }

        saved = saved_connections.hosts(told)
        with ThreadPoolExecutor(max_workers=max(len(saved), 1)) as asking:
            return list(asking.map(listed, saved))

    def probe(self, host: str) -> dict[str, object]:
        """Whether a saved host, in use or not, answers, as :meth:`health` says it, asked now
        with the key stored for it and kept nowhere: its row's *test* in settings › ComfyUI."""
        told = self._told(host)
        client = self._factory(told)
        return _asked(client if told[CLOUD_TOLD] else _keyless(client), host)

    def require_reachable(self, host_id: str | None = None) -> None:
        """Raise ``ComfyError`` (a 502 to the page) when ComfyUI does not answer, before
        anything is queued that could only fail; ``Refused`` when it will not take the key.
        ``host_id`` is the saved host the work goes to (:meth:`host_for`), None the one in use."""
        with self.on(host_id):
            answer = self.health()
        if not answer["ok"]:
            from comfy_batch.client import ComfyError, Refused

            error = answer["error"]
            if error["code"] in KEY_CODES:
                raise Refused(error["message"], keyed=error["code"] == "comfy.key_refused")
            raise ComfyError(error["message"])

    def workflows(self, project: Path | None = None) -> list[dict]:
        """Every preset the dialog can offer: project, global, then bundled starters.

        Each entry has ``ref`` (``scope:name``, what the rest of the API takes), the
        bare ``name``, its ``path`` and ``scope``, and its kind: ``type`` (the one in
        force), ``guessed`` (read off the graph), ``because`` (the node that decided the
        guess, or None) and ``set_by_hand``; and ``host``, the saved ComfyUI it runs on, None for
        the one in use.
        """
        found: list[dict] = []
        for scope in SCOPES:
            directory = self._directory(scope, project)
            if directory is None or not directory.is_dir():
                continue
            for path in workflow_files(directory):
                found.append(self._listed(path, scope, project))
        return found

    def _listed(self, path: Path, scope: str, project: Path | None) -> dict[str, object]:
        """A preset as it is listed: what its graph says, and the saved host it runs on."""
        host = self.host_for(f"{scope}:{path.name}", project)
        return {**self._entry(path, scope), "host": host}

    @staticmethod
    def _entry(path: Path, scope: str) -> dict:
        guessed, because = guess_kind(path)
        by_hand = _kind_set_by_hand(path) if scope != "starter" else None
        kind = by_hand or guessed
        shape, needs, model = read_shape(path, kind), _source_labels(path), read_model(path)
        return {
            "name": path.name,
            "path": str(path),
            "scope": scope,
            "ref": f"{scope}:{path.name}",
            "type": kind,
            "guessed": guessed,
            "because": because,
            "set_by_hand": by_hand is not None,
            "model": model,
            "title": title_of(path.name, kind, model, needs, shape),
            "shape": shape,
            # What the card says before it is chosen: pictures it needs and the
            # nodes it uses (compared with ComfyUI's in `compatibility`).
            "needs": needs,
            # Whether its prompt goes through a prompt enhancer an edit can skip.
            "enhancer": prompt_enhancer(path) is not None,
            "class_types": sorted(_class_types(path)),
        }

    def set_kind(self, ref: str, kind: str | None, project: Path | None = None) -> dict:
        """Say what kind a preset is when the guess is wrong; None goes back to the guess.

        A starter is the app's own file and is not changed: import it first.
        """
        if ref.partition(":")[0] == "starter":
            raise Invalid(
                "pipeline.starter_kind",
                "a starter's kind cannot be changed; add it to this project or globally first",
            )
        if kind is not None and kind not in KINDS:
            raise Invalid(
                "pipeline.kind_unknown", "a kind is one of {allowed}", allowed=", ".join(KINDS)
            )
        path = self.resolve_workflow(ref, project)
        marker = _kind_file(path)
        if kind is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_text(kind + "\n", encoding="utf-8")
        # Listed rather than built here, so a bare (pre-scope) ref still comes back with its scope.
        return next(w for w in self.workflows(project) if w["path"] == str(path))

    def takes(self, ref: str, project: Path | None = None) -> Takes:
        """Where a preset's prompt and lyrics go, and what other inputs could take them."""
        path = self.resolve_workflow(ref, project)
        with self.on(self.host_for(ref, project)):
            return takes_of(path, self.object_info())

    def set_takes(
        self, ref: str, prompt: str | None, lyrics: str | None, project: Path | None = None
    ) -> Takes:
        """Say which input takes a preset's prompt and which its lyrics; None finds it again.

        A starter is the app's own file and maps as it should: import it to change it.
        """
        if ref.partition(":")[0] == "starter":
            raise Invalid(
                "pipeline.starter_takes",
                "a starter's inputs cannot be changed; add it to this project or globally first",
            )
        say(self.resolve_workflow(ref, project), {"prompt": prompt, "lyrics": lyrics})
        return self.takes(ref, project)

    def set_host(
        self, ref: str, host_id: str | None, project: Path | None = None
    ) -> dict[str, object]:
        """Say which saved ComfyUI a preset runs on, a bundled starter too; None goes back to
        the one in use. Kept in the settings, not beside the preset: the hosts are this
        person's, and a game's folder may be opened on another computer."""
        path = self.resolve_workflow(ref, project)
        key = self._pipeline_key(ref, project, new=True)
        self._settings.rewrite(lambda kept: saved_connections.run_pipeline_on(kept, key, host_id))
        return next(w for w in self.workflows(project) if w["path"] == str(path))

    def object_info(self) -> dict | None:
        """ComfyUI's node info, or None when it cannot be asked (asked only when it answers,
        which spares the long wait on a host that is not there).

        Asked once at a time: a caller that comes while it is being asked waits for that
        answer and shares it, so a page opening the generate step (its fields, its knobs,
        the pipelines' check) costs ComfyUI one. A caller after that asks afresh.
        """
        health = self.health()
        if not health["ok"]:
            return None
        kept = self._asked_of(health["host"])
        waited_for = kept.info_count
        with kept.info_lock:
            if kept.info_count != waited_for:
                return kept.info  # asked while this caller waited
            kept.info_asking = True
            try:
                info = self.client().object_info()
            except Exception:  # noqa: BLE001 -- any failure to ask means "unknown", not "missing"
                info = None
            finally:
                kept.info_asking = False
            kept.info = info if isinstance(info, dict) else None
            kept.info_count += 1
            return kept.info

    def compatibility(self, project: Path | None = None) -> dict:
        """Which presets their ComfyUI cannot run, by ref: ``missing``, the node classes it
        lacks, ``values``, the choices it does not offer, and ``unset``, the inputs nothing is
        given to (``check_graph``). A preset is
        checked against the host it runs on, most against the one in use.

        ``live`` is false when the host in use cannot be asked. Nothing is claimed missing from
        a host that cannot be: an offline server must not make every preset look broken; the
        presets that run on it are named in ``unchecked``.
        """
        infos = {None: self.object_info()}
        lacks: dict[str, dict[str, list[object]]] = {"missing": {}, "values": {}, "unset": {}}
        unchecked: list[str] = []
        for entry in self.workflows(project):
            host = entry["host"]
            if host not in infos:
                with self.on(host):
                    infos[host] = self.object_info()
            info = infos[host]
            if info is None:
                unchecked.append(entry["ref"])
                continue
            found = check_graph(read_graph(Path(entry["path"])), info)
            for what, by_ref in lacks.items():
                if found[what]:
                    by_ref[entry["ref"]] = found[what]
        return {"live": infos[None] is not None, **lacks, "unchecked": unchecked}

    def check(self, path: Path) -> dict:
        """One workflow's ``check_graph`` against this ComfyUI, with ``live`` as in
        ``compatibility``."""
        info = self.object_info()
        if info is None:
            return {"live": False, "missing": [], "values": [], "unset": []}
        return {"live": True, **check_graph(read_graph(path), info)}

    def _directory(self, scope: str, project: Path | None) -> Path | None:
        if scope == "project":
            return Path(project) / PROJECT_DIR if project is not None else None
        if scope == "global":
            return self._settings.workflow_dir()
        if scope == "starter":
            return STARTER_DIR
        raise Invalid("pipeline.scope_unknown", "unknown pipeline scope: {scope}", scope=scope)

    def resolve_workflow(self, ref: str, project: Path | None = None) -> Path:
        """The path of a preset, refusing anything but a plain file in its folder.

        ``ref`` is ``scope:name``; a bare name tries the project, then the
        global folder, which is how a pre-scope workflow name still resolves.
        """
        scope, _, name = ref.partition(":")
        if name and scope in SCOPES:
            scopes = (scope,)
        else:
            scopes, name = ("project", "global"), ref
        if scopes == ("global",) and self._settings.workflow_dir() is None:
            raise Invalid("pipeline.no_folder", "no workflow folder set; choose one in settings")
        for each in scopes:
            directory = self._directory(each, project)
            if directory is None:
                continue
            # Only a plain filename inside the folder, never a path that climbs out.
            candidate = (directory / name).resolve()
            # A preset is a .json file: removing or marking one must never reach a note
            # or a kind marker that happens to sit in the same folder.
            if (
                candidate.parent == directory.resolve()
                and candidate.suffix.lower() == _WORKFLOW_SUFFIX
                and candidate.is_file()
            ):
                return candidate
        raise Invalid("pipeline.missing", "no such workflow: {ref}", ref=ref)

    def remove_workflow(self, ref: str, project: Path | None = None) -> None:
        """Delete a project or global preset; the bundled starters stay."""
        if ref.partition(":")[0] == "starter":
            raise Invalid("pipeline.starter_kept", "the bundled starters cannot be removed")
        path = self.resolve_workflow(ref, project)
        key = self._pipeline_key(ref, project)
        path.unlink()
        _kind_file(path).unlink(missing_ok=True)
        takes_file(path).unlink(missing_ok=True)
        if saved_connections.pipeline_host(self._settings.get(), key) is not None:
            self._settings.rewrite(lambda kept: saved_connections.run_pipeline_on(kept, key, None))

    def _handed_in(self, src: Path) -> dict[str, object]:
        """The API graph of a workflow file being imported, or why it cannot be one."""
        from comfy_batch import NeedsNodeInfo, Unreadable, load_workflow

        try:
            try:
                return load_workflow(src)
            except NeedsNodeInfo as unnamed:
                info = self.object_info()
                if info is None:
                    raise Invalid(
                        "pipeline.needs_comfy",
                        "this workflow was saved by an older ComfyUI and can be read only while "
                        "ComfyUI answers; start it, or save it with Save (API Format)",
                    ) from unnamed
                return load_workflow(src, info)
        except Invalid:
            raise
        except NeedsNodeInfo as exc:  # ComfyUI answered, and does not know these
            raise Invalid(
                "pipeline.nodes_unknown",
                "an older ComfyUI saved this workflow, and this ComfyUI has no {nodes} to read it "
                "by; install what is missing, or save it with Save (API Format)",
                nodes=", ".join(exc.classes),
            ) from exc
        except Unreadable as exc:
            raise Invalid(
                "pipeline.node_unreadable",
                "the node {node} cannot be read for certain from this save; in ComfyUI save the "
                "workflow with Save (API Format)",
                node=exc.node,
            ) from exc
        except ValueError as exc:  # a broken file, or not a workflow
            raise Invalid(
                "pipeline.not_api_format",
                "this workflow cannot be read here; in ComfyUI save it with Save (API Format)",
            ) from exc

    def import_workflow(
        self, src: Path, scope: str = "global", project: Path | None = None
    ) -> dict:
        """Bring a ComfyUI workflow into the global or the project folder.

        With no global folder set yet, a managed one is created under the
        workbench home and remembered, so the first import just works. An API
        export is copied as it is; a plain save is kept as the API graph it
        makes (an older one is read with ComfyUI's node info). A graph the folder already holds, under any name and
        in any key order (`graph_key`), is refused with that file's name: only
        this scope is compared, so copying a preset into the other scope works.
        A different graph whose name is taken comes in as `<stem>-N.json`.

        A preset of this list copied into the other scope brings what was said of
        it by hand: its kind, where its prompt and lyrics go, the ComfyUI it runs on.
        """
        if scope not in ("global", "project"):
            raise Invalid(
                "pipeline.import_scope", "a preset is imported into the project or globally"
            )
        if scope == "project" and project is None:
            raise Conflict("project.none_open", "no project open")
        src = Path(src)
        if not src.is_file():
            raise Gone("pipeline.file_missing", "no such file: {path}", path=src)
        if src.suffix.lower() != _WORKFLOW_SUFFIX:
            raise Invalid("pipeline.not_json", "a preset is a ComfyUI workflow .json file")
        from comfy_batch import is_plain_save

        graph = self._handed_in(src)

        directory = self._directory(scope, project)
        if directory is not None:
            twin = _twin(directory, graph_key(graph))
            if twin is not None:
                raise Exists(
                    "pipeline.exists", "this pipeline is here already as {name}", name=twin.name
                )
        if directory is None:
            directory = settings.home() / "workflows"
            directory.mkdir(parents=True, exist_ok=True)
            self._settings.update({"workflow_dir": str(directory)})
        else:
            directory.mkdir(parents=True, exist_ok=True)

        dest = _dedupe(directory / src.name)
        if is_plain_save(read_json(src)):
            write_atomic(dest, json.dumps(graph, ensure_ascii=False, indent=2) + "\n")
        else:
            shutil.copyfile(src, dest)
        self._say_as_of(src, dest, scope, project)
        return self._listed(dest, scope, project)

    def _say_as_of(self, src: Path, dest: Path, scope: str, project: Path | None) -> None:
        """What was said by hand of ``src``, when it is a preset of the list, said of its copy
        ``dest``; never what was once said of another preset of the copy's name."""
        folders = {s: self._directory(s, project) for s in SCOPES}
        origin = next((s for s, d in folders.items() if d and same_path(d, src.parent)), None)
        for beside in (_kind_file, takes_file):
            if origin is not None and beside(src).is_file():
                shutil.copyfile(beside(src), beside(dest))
            else:
                beside(dest).unlink(missing_ok=True)
        host = self.host_for(f"{origin}:{src.name}", project) if origin else None
        if host != self.host_for(f"{scope}:{dest.name}", project):
            key = self._pipeline_key(f"{scope}:{dest.name}", project, new=True)
            self._settings.rewrite(lambda kept: saved_connections.run_pipeline_on(kept, key, host))
