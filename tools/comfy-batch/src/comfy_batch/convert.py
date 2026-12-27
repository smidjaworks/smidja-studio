"""A workflow as ComfyUI's plain *Save* writes it, made into the API graph it would queue.

The plain save is the canvas: nodes with their widgets by position, wires as a list, subgraphs
as definitions of their own. The API graph is flat, ``{id: {class_type, inputs}}``, so this does
what ComfyUI's page does when it queues: subgraphs are opened (a node inside gets
``<instance>:<id>``), notes are left out, reroutes and bypassed nodes are passed through, a
muted node goes, and a primitive's value is written into every input it is wired to.

What the API export loses is kept, in each node's ``_meta``, which ComfyUI does not read:
``_meta.shared`` maps a widget to ``{"id", "label", "order"}``. Widgets of one ``id`` are one
value the author set in one place (a subgraph's input, a primitive), under the name they gave it.

A save by a recent ComfyUI names its widget values. An older one lists them by position only, and
is read with ComfyUI's node info (``object_info``); without it :class:`NeedsNodeInfo` is raised.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import TypeGuard, cast

# Nodes that are words on the canvas and never reach the server.
_NOTES = frozenset({"Note", "MarkdownNote"})
# Nodes only ComfyUI's page resolves: what they stand for is not in the file as a wire.
_PAGE_ONLY = frozenset({"SetNode", "GetNode"})
_PRIMITIVE = "PrimitiveNode"
_REROUTE = "Reroute"
_MUTED, _BYPASSED = 2, 4
# The page's own ids for a subgraph's input side and output side.
_INPUT_SIDE, _OUTPUT_SIDE = -10, -20
# What the widget after a seed says; the page acts on it, the server never sees it.
_CONTROL = "control_after_generate"
_CONTROL_WORDS = frozenset({"fixed", "increment", "decrement", "randomize"})
_SEEDS = frozenset({"seed", "noise_seed"})
# Input types a widget is drawn for; anything else is a socket.
_WIDGET_TYPES = frozenset({"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"})
_MAX_DEPTH = 64

Json = Mapping[str, object]


class NeedsNodeInfo(ValueError):
    """An older save lists its widget values without names: ComfyUI has to be asked for them."""

    def __init__(self, classes: Iterable[str]) -> None:
        self.classes: list[str] = sorted(set(classes))
        super().__init__(
            "this workflow was saved without its widgets' names; start ComfyUI so they can be "
            f"looked up, or use Save (API Format) (nodes: {', '.join(self.classes)})"
        )


@dataclass(frozen=True)
class _Shared:
    """One value the author set in one place, and what they called it."""

    id: str
    label: str
    order: int


@dataclass(frozen=True)
class _Wire:
    node: str
    slot: int


@dataclass(frozen=True)
class _Value:
    value: object
    shared: _Shared


# What an input is given: a wire to a node, a value written in, or nothing (a muted source).
_Given = _Wire | _Value | None


def is_plain_save(data: object) -> TypeGuard[Json]:
    """Is this the canvas a plain *Save* writes, rather than an API graph?"""
    return isinstance(data, Mapping) and isinstance(data.get("nodes"), list)


def to_api(saved: Json, object_info: Json | None = None) -> dict[str, dict[str, object]]:
    """The API graph of a plain save. ``ValueError`` when it holds what only the page resolves."""
    return _Converter(saved, object_info).run()


def _dicts(value: object) -> list[Json]:
    return (
        [cast("Json", v) for v in value if isinstance(v, Mapping)]
        if isinstance(value, list)
        else []
    )


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


@dataclass
class _Scope:
    """One canvas: the workflow's own, or a subgraph's inside one of its instances."""

    prefix: str
    nodes: dict[int, Json]
    # link id -> (origin node, origin slot)
    origins: dict[int, tuple[int, int]]
    # link into the output side, by its slot
    leaving: dict[int, int]
    # What each input of the instance is given, by slot; empty on the workflow's own canvas.
    given: list[_Given] = field(default_factory=list)
    inner: dict[int, _Scope] = field(default_factory=dict)


class _Converter:
    def __init__(self, saved: Json, object_info: Json | None) -> None:
        definitions = saved.get("definitions")
        subgraphs = definitions.get("subgraphs") if isinstance(definitions, Mapping) else None
        self.subgraphs: dict[str, Json] = {_text(s.get("id")): s for s in _dicts(subgraphs)}
        self.saved: Json = saved
        self.info: Json = object_info or {}
        self.graph: dict[str, dict[str, object]] = {}
        self.unnamed: set[str] = set()
        self.primitives: dict[str, _Shared] = {}
        self.order: int = 0

    def run(self) -> dict[str, dict[str, object]]:
        top = self._scope(self.saved, "", [])
        self._write(top, 0)
        if self.unnamed:
            raise NeedsNodeInfo(self.unnamed)
        if not self.graph:
            raise ValueError("the workflow has no nodes to run")
        return self.graph

    # --- reading a canvas

    def _scope(self, canvas: Json, prefix: str, given: list[_Given]) -> _Scope:
        nodes = {int(cast("int", n["id"])): n for n in _dicts(canvas.get("nodes")) if "id" in n}
        origins: dict[int, tuple[int, int]] = {}
        leaving: dict[int, int] = {}
        links = canvas.get("links")
        for link in links if isinstance(links, list) else []:
            at, origin, slot, target, target_slot = _link(link)
            origins[at] = (origin, slot)
            if target == _OUTPUT_SIDE:
                leaving[target_slot] = at
        return _Scope(prefix, nodes, origins, leaving, given)

    def _open(self, scope: _Scope, node_id: int) -> _Scope:
        """The canvas inside a subgraph's instance, its inputs resolved from outside."""
        if node_id not in scope.inner:
            node = scope.nodes[node_id]
            definition = self.subgraphs[_text(node.get("type"))]
            scope.inner[node_id] = self._scope(
                definition, f"{scope.prefix}{node_id}:", self._instance_inputs(scope, node_id)
            )
        return scope.inner[node_id]

    def _instance_inputs(self, scope: _Scope, node_id: int) -> list[_Given]:
        node = scope.nodes[node_id]
        definition = self.subgraphs[_text(node.get("type"))]
        named = self._widgets(node)
        links = {_text(i.get("name")): i.get("link") for i in _dicts(node.get("inputs"))}
        given: list[_Given] = []
        for slot in _dicts(definition.get("inputs")):
            name = _text(slot.get("name"))
            link = links.get(name)
            if isinstance(link, int):
                given.append(self._source(scope, link, 0))
            elif named.get(name) is not None:
                label = _text(slot.get("label")) or name
                given.append(
                    _Value(named[name], self._share(f"{scope.prefix}{node_id}/{name}", label))
                )
            else:  # the instance says nothing: the node inside keeps its own value
                given.append(None)
        return given

    def _share(self, at: str, label: str) -> _Shared:
        self.order += 1
        return _Shared(at, label, self.order)

    # --- following a wire back

    def _source(self, scope: _Scope, link: int, depth: int) -> _Given:
        """What a wire brings, past everything the server never sees."""
        if depth > _MAX_DEPTH or link not in scope.origins:
            return None
        origin, slot = scope.origins[link]
        if origin == _INPUT_SIDE:
            return scope.given[slot] if slot < len(scope.given) else None
        node = scope.nodes.get(origin)
        if node is None or node.get("mode") == _MUTED:
            return None
        kind = _text(node.get("type"))
        if kind == _REROUTE or node.get("mode") == _BYPASSED:
            through = _passed_through(node, slot)
            return self._source(scope, through, depth + 1) if through is not None else None
        if kind == _PRIMITIVE:
            return self._primitive(scope, origin)
        if kind in self.subgraphs:
            inside = self._open(scope, origin)
            left = inside.leaving.get(slot)
            return self._source(inside, left, depth + 1) if left is not None else None
        return _Wire(f"{scope.prefix}{origin}", slot)

    def _primitive(self, scope: _Scope, node_id: int) -> _Given:
        node = scope.nodes[node_id]
        values = node.get("widgets_values")
        if not isinstance(values, list) or not values:
            return None
        at = f"{scope.prefix}{node_id}"
        outputs = _dicts(node.get("outputs"))
        widget = outputs[0].get("widget") if outputs else None
        name = _text(widget.get("name")) if isinstance(widget, Mapping) else ""
        title = _text(node.get("title"))
        label = title if title and title != _PRIMITIVE else name or "value"
        if at not in self.primitives:  # wired to several inputs, it is still one value
            self.primitives[at] = self._share(at, label)
        return _Value(values[0], self.primitives[at])

    # --- writing the graph

    def _write(self, scope: _Scope, depth: int) -> None:
        if depth > _MAX_DEPTH:
            raise ValueError("the workflow's subgraphs hold each other")
        for node_id, node in scope.nodes.items():
            kind = _text(node.get("type"))
            if kind in _NOTES or kind in (_PRIMITIVE, _REROUTE):
                continue
            if node.get("mode") in (_MUTED, _BYPASSED):
                continue
            if kind in self.subgraphs:
                self._write(self._open(scope, node_id), depth + 1)
                continue
            if kind in _PAGE_ONLY or kind.startswith(("workflow>", "workflow/")):
                raise ValueError(
                    f"the workflow holds a node only ComfyUI's page can resolve ({kind}); "
                    "use Save (API Format)"
                )
            self.graph[f"{scope.prefix}{node_id}"] = self._node(scope, node, kind)

    def _node(self, scope: _Scope, node: Json, kind: str) -> dict[str, object]:
        inputs = self._widgets(node)
        shared: dict[str, dict[str, object]] = {}
        for socket in _dicts(node.get("inputs")):
            name, link = _text(socket.get("name")), socket.get("link")
            if not isinstance(link, int):
                continue
            given = self._source(scope, link, 0)
            if isinstance(given, _Wire):
                inputs[name] = [given.node, given.slot]
            elif isinstance(given, _Value):
                inputs[name] = given.value
                shared[name] = {
                    "id": given.shared.id,
                    "label": given.shared.label,
                    "order": given.shared.order,
                }
        meta: dict[str, object] = {"title": _text(node.get("title")) or self._called(kind)}
        if shared:
            meta["shared"] = shared
        return {"class_type": kind, "inputs": inputs, "_meta": meta}

    def _called(self, kind: str) -> str:
        info = self.info.get(kind)
        return (_text(info.get("display_name")) if isinstance(info, Mapping) else "") or kind

    # --- a node's widgets

    def _widgets(self, node: Json) -> dict[str, object]:
        """A node's widget values by name, without what only the page acts on."""
        named, values = node.get("widgets_values_named"), node.get("widgets_values")
        if not isinstance(named, Mapping) and isinstance(values, Mapping):
            named = values  # some nodes (Video Helper Suite) save theirs by name themselves
        if isinstance(named, Mapping):
            return {
                str(name): value
                for name, value in named.items()
                if name != _CONTROL
                and value is not None
                and not (name in _CONTROL_WORDS and value in _CONTROL_WORDS)
            }
        if not isinstance(values, list) or not values:
            return {}
        kind = _text(node.get("type"))
        names = self._widget_names(kind, len(values))
        if names is None:
            self.unnamed.add(kind)
            return {}
        return _by_position(names, values)

    def _widget_names(self, kind: str, count: int) -> list[str] | None:
        """The names an older save's values go by, in order; None when nothing tells."""
        definition = self.subgraphs.get(kind)
        if definition is not None:
            inputs = _dicts(definition.get("inputs"))
            names = [_text(i.get("name")) for i in inputs if i.get("type") in _WIDGET_TYPES]
            if len(names) != count:
                raise ValueError(
                    f"the values of the subgraph {_text(definition.get('name'))!r} cannot be told "
                    "apart in this older save; use Save (API Format)"
                )
            return names
        info = self.info.get(kind)
        spec = info.get("input") if isinstance(info, Mapping) else None
        if not isinstance(spec, Mapping):
            return None
        entries: dict[str, object] = {}
        for part in ("required", "optional"):
            named = spec.get(part)
            if isinstance(named, Mapping):
                entries.update(cast("Json", named))
        return [name for name, entry in entries.items() if _has_widget(entry)]


def _link(link: object) -> tuple[int, int, int, int, int]:
    """``(id, origin, origin slot, target, target slot)`` of a wire, a list or a record."""
    if isinstance(link, Mapping):
        keys = ("id", "origin_id", "origin_slot", "target_id", "target_slot")
        parts = [link.get(key) for key in keys]
    else:
        parts = list(link[:5]) if isinstance(link, list) else []
    if len(parts) != 5 or not all(isinstance(p, int) for p in parts):
        raise ValueError("the workflow has a wire that cannot be read")
    at, origin, slot, target, target_slot = cast("list[int]", parts)
    return at, origin, slot, target, target_slot


def _passed_through(node: Json, slot: int) -> int | None:
    """The wire a bypassed node or a reroute hands on at ``slot``: its input of that type, the
    one at the same place first, as ComfyUI's page picks it."""
    inputs, outputs = _dicts(node.get("inputs")), _dicts(node.get("outputs"))
    wanted = outputs[slot].get("type") if slot < len(outputs) else None
    ordered = inputs[slot : slot + 1] + inputs
    for socket in ordered:
        link = socket.get("link")
        fits = node.get("type") == _REROUTE or socket.get("type") == wanted
        if fits and isinstance(link, int):
            return link
    return None


def _has_widget(entry: object) -> bool:
    if not isinstance(entry, (list, tuple)):
        return False
    kind, options = (*entry, None, None)[:2]
    if isinstance(options, Mapping) and options.get("forceInput"):
        return False
    return isinstance(kind, (list, tuple)) or kind in _WIDGET_TYPES


def _by_position(names: list[str], values: list[object]) -> dict[str, object]:
    """Values given their names in order; the word a seed is followed by is stepped over."""
    named: dict[str, object] = {}
    at = 0
    for name in names:
        if at >= len(values):
            break
        if values[at] is not None:
            named[name] = values[at]
        at += 1
        if name in _SEEDS and at < len(values) and values[at] in _CONTROL_WORDS:
            at += 1
    return named
