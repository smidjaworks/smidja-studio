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
There a choice that brings settings of its own (*Save Video*'s format, *Resize Image/Mask*'s type)
is followed by the settings of the option saved, as ComfyUI's page lays them out. A node whose values cannot be told apart for certain is refused by name (:class:`Unreadable`),
never read by a guess: a setting on the wrong input renders the wrong thing and says nothing.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import TypeGuard, cast

# Nodes that are words on the canvas and never reach the server.
_NOTES = frozenset({"Note", "MarkdownNote"})
# Nodes only ComfyUI's page resolves: what they stand for is not in the file as a wire. The
# "Everywhere" ones (cg-use-everywhere) hand what they are given to every open input.
_PAGE_ONLY = frozenset(
    {
        "SetNode",
        "GetNode",
        "easy setNode",
        "easy getNode",
        "Anything Everywhere",
        "Anything Everywhere?",
        "Anything Everywhere3",
        "Prompts Everywhere",
        "Seed Everywhere",
    }
)
# Nodes that help on the canvas and never reach the server (rgthree-comfy's virtual nodes): left
# out, unless a node that runs is wired from one.
_HELPERS = frozenset(
    f"{name} (rgthree)"
    for name in (
        "Label",
        "Bookmark",
        "Reroute",
        "Fast Muter",
        "Fast Bypasser",
        "Fast Groups Muter",
        "Fast Groups Bypasser",
        "Fast Actions Button",
        "Node Collector",
        "Mute / Bypass Relay",
        "Mute / Bypass Repeater",
        "Random Unmuter",
    )
)
_PRIMITIVE = "PrimitiveNode"
_REROUTE = "Reroute"
_MUTED, _BYPASSED = 2, 4
# The page's own ids for a subgraph's input side and output side.
_INPUT_SIDE, _OUTPUT_SIDE = -10, -20
# What the widget after a seed says; the page acts on it, the server never sees it.
_CONTROL = "control_after_generate"
_CONTROL_WORDS = frozenset({"fixed", "increment", "decrement", "randomize"})
_SEEDS = frozenset({"seed", "noise_seed"})
# Input types ComfyUI's page draws a widget for, one value each.
_WIDGET_TYPES = frozenset({"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COLOR", "PAINTER"})
# Widgets that only show something, and how many values each is saved with. None is sent.
_SHOWN = {"RESOLUTION_PREVIEW": 0, "IMAGECOMPARE": 1}
# A choice whose options bring inputs of their own: ``<choice>.<input>``, saved right after it.
_BRINGING_CHOICE = "COMFY_DYNAMICCOMBO_V3"
# Inputs that grow sockets, never a widget.
_GROWING = "COMFY_AUTOGROW_V3"
# The page's own upload button, drawn after the required inputs, and what it is saved as.
_UPLOAD, _UPLOAD_VALUE = "UPLOAD", "image"
# Its choices are written by hand on the node, so its node info names none of them.
_CUSTOM_CHOICE = "CustomCombo"
_MAX_DEPTH = 64

Json = Mapping[str, object]


class NeedsNodeInfo(ValueError):
    """An older save lists its widget values without names: ComfyUI has to be asked for them."""

    def __init__(self, classes: Iterable[str]) -> None:
        self.classes: list[str] = sorted(set(classes))
        super().__init__(
            "this workflow was saved without its widgets' names, as an older ComfyUI saves it; "
            f"save it with Save (API Format) (nodes: {', '.join(self.classes)})"
        )


class Unreadable(ValueError):
    """A node whose saved values, or what it stands for, cannot be told for certain."""

    def __init__(self, node: str, why: str) -> None:
        self.node = node
        super().__init__(f"{node}: {why}; use Save (API Format)")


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
        self.wired: frozenset[str] | None = None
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
        if kind in _HELPERS:
            raise _page_only(kind)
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
            if kind in _NOTES or kind in _HELPERS or kind in (_PRIMITIVE, _REROUTE):
                continue
            if node.get("mode") in (_MUTED, _BYPASSED):
                continue
            if kind in self.subgraphs:
                self._write(self._open(scope, node_id), depth + 1)
                continue
            if kind in _PAGE_ONLY or kind.startswith(("workflow>", "workflow/")):
                raise _page_only(kind)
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
        if kind in self.subgraphs:
            return dict(zip(self._subgraph_names(kind, len(values)), values, strict=True))
        if kind == _CUSTOM_CHOICE:
            return _custom_choice(values)
        spec = self._spec(kind)
        if spec is None:
            self.unnamed.add(kind)
            return {}
        return _Places(kind, values, _sockets(node), self._wired_types()).read(spec)

    def _wired_types(self) -> frozenset[str]:
        """Every type some node hands on: what an input of it takes comes over a wire."""
        if self.wired is None:
            outputs = [i.get("output") for i in self.info.values() if isinstance(i, Mapping)]
            self.wired = frozenset(
                type_
                for given in outputs
                if isinstance(given, list)
                for type_ in given
                if isinstance(type_, str)
            )
        return self.wired

    def _subgraph_names(self, kind: str, count: int) -> list[str]:
        """The names the values of a subgraph's instance go by in an older save, in order."""
        definition = self.subgraphs[kind]
        inputs = _dicts(definition.get("inputs"))
        drawn = _WIDGET_TYPES | {_BRINGING_CHOICE}  # what a choice brings is an input beside it
        names = [_text(i.get("name")) for i in inputs if i.get("type") in drawn]
        if len(names) != count:
            raise _uncertain(_text(definition.get("name")) or kind)
        return names

    def _spec(self, kind: str) -> tuple[Json, Json] | None:
        """A class's required inputs and its optional ones; None when ComfyUI does not say."""
        info = self.info.get(kind)
        spec = info.get("input") if isinstance(info, Mapping) else None
        if not isinstance(spec, Mapping):
            return None
        return _parts(spec)


def _page_only(kind: str) -> Unreadable:
    return Unreadable(kind, "only ComfyUI's page can resolve this node")


def _uncertain(kind: str) -> Unreadable:
    return Unreadable(kind, "its values cannot be told apart in this older save")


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


def _sockets(node: Json) -> frozenset[str]:
    """The inputs a save lists as sockets: one drawn as a widget says so, or is not listed."""
    return frozenset(
        _text(i.get("name")) for i in _dicts(node.get("inputs")) if not i.get("widget")
    )


def _parts(spec: Json) -> tuple[Json, Json]:
    """The required inputs of a class, or of a choice's option, and the optional ones."""
    required, optional = spec.get("required"), spec.get("optional")
    return (
        cast("Json", required) if isinstance(required, Mapping) else {},
        cast("Json", optional) if isinstance(optional, Mapping) else {},
    )


@dataclass(frozen=True)
class _Widget:
    name: str
    type: str
    options: Json
    required: bool

    @property
    def has_control(self) -> bool:
        """Whether the page draws what comes after a run (*randomize*) beside it."""
        return self.name.rpartition(".")[2] in _SEEDS or bool(self.options.get(_CONTROL))


@dataclass
class _Places:
    """An older save's values given their names, in the order the page draws a class's widgets.

    What only the page acts on is stepped over; anything else that does not fit, or is left over,
    means the places are not known, and the node is refused.
    """

    kind: str
    values: list[object]
    sockets: frozenset[str]
    wired: frozenset[str]
    at: int = 0
    named: dict[str, object] = field(default_factory=dict)

    def read(self, spec: tuple[Json, Json]) -> dict[str, object]:
        self._take(spec, "")
        if any(value is not None for value in self.values[self.at :]):
            raise _uncertain(self.kind)
        return self.named

    def _take(self, spec: tuple[Json, Json], within: str) -> None:
        for widget in self._drawn(spec, within):
            if self.at >= len(self.values):
                self._drawn_since(widget)
            elif widget.type == _UPLOAD:
                self.at += self.values[self.at] == _UPLOAD_VALUE
            elif widget.type in _SHOWN:
                self.at += _SHOWN[widget.type]
            elif widget.type == _BRINGING_CHOICE:
                self._choose(widget, self.values[self.at])
            else:
                self._name(widget, self.values[self.at], brought=bool(within))

    def _drawn(self, spec: tuple[Json, Json], within: str) -> Iterator[_Widget]:
        """The widgets of a class, or of the option chosen of ``within``, as its values are saved."""
        for part, is_required in zip(spec, (True, False), strict=True):
            has_upload = False
            for key, entry in part.items():
                name = f"{within}{key}"
                type_, options = _typed(entry)
                has_upload = has_upload or any(
                    o.endswith("_upload") and options[o] for o in options
                )
                if name not in self.sockets and not _is_socket(type_, options, self.wired):
                    yield _Widget(name, type_, options, is_required)
            if has_upload:
                yield _Widget("", _UPLOAD, {}, False)

    def _name(self, widget: _Widget, value: object, *, brought: bool) -> None:
        # Another option's settings, or one the option was given since, would shift those a choice
        # brings: there a word that is none of the choices is not taken for one that is gone.
        if not _fits(widget.type, value) or (brought and not _is_offered(widget, value)):
            raise _uncertain(self.kind)
        if value is not None:
            self.named[widget.name] = value
        self.at += 1
        after = self.values[self.at : self.at + 1]
        if widget.has_control and any(_text(value) in _CONTROL_WORDS for value in after):
            self.at += 1

    def _choose(self, widget: _Widget, chosen: object) -> None:
        brought = _brought(widget.options).get(_text(chosen))
        if brought is None:
            raise _uncertain(self.kind)
        self.named[widget.name] = chosen
        self.at += 1
        self._take(brought, f"{widget.name}.")

    def _drawn_since(self, widget: _Widget) -> None:
        """A widget nothing was saved for: the class was given it since. A required one is what
        the page would show, and send, on opening the file; an optional one is left to ComfyUI."""
        if not widget.required:
            return
        if widget.type == _BRINGING_CHOICE:
            chosen = widget.options.get("default") or next(iter(_brought(widget.options)), None)
            if chosen is not None:
                self._choose(widget, chosen)
        elif widget.type in _WIDGET_TYPES and widget.options.get("default") is not None:
            self.named[widget.name] = widget.options["default"]


def _custom_choice(values: list[object]) -> dict[str, object]:
    """*Custom Combo*'s values: the choice, which of the options it is, and the options. The page
    draws them, so the place of the choice among them says whether this is what was saved."""
    choice, index, options = values[0], (values[1:2] or [None])[0], values[2:]
    if not isinstance(index, int) or options[index : index + 1] != [choice]:
        raise _uncertain(_CUSTOM_CHOICE)
    named = {f"option{at}": option for at, option in enumerate(options, start=1)}
    return {"choice": choice, "index": index, **named}


def _typed(entry: object) -> tuple[str, Json]:
    """An input's type, as its widget is drawn, and its options, from its node info."""
    if not isinstance(entry, (list, tuple)):
        return "", {}
    type_, options = (*entry, None, None)[:2]
    said = cast("Json", options) if isinstance(options, Mapping) else {}
    if isinstance(type_, (list, tuple)):  # the choices themselves, in place of a type
        return "COMBO", {**said, "options": type_}
    return _text(said.get("widgetType")) or _text(type_), said


def _is_socket(type_: str, options: Json, wired: frozenset[str]) -> bool:
    """Whether an input the save does not list is one all the same: the class got it since."""
    if options.get("forceInput") or type_ == _GROWING:
        return True
    if type_ in _WIDGET_TYPES or options.get("socketless") or "default" in options:
        return False
    return any(one in wired for one in type_.split(","))


def _brought(options: Json) -> dict[str, tuple[Json, Json]]:
    """What each option of a choice brings, by the option."""
    return {
        _text(option.get("key")): _parts(cast("Json", option.get("inputs") or {}))
        for option in _dicts(options.get("options"))
    }


def _is_offered(widget: _Widget, value: object) -> bool:
    choices = widget.options.get("options") if widget.type == "COMBO" else None
    return value is None or not isinstance(choices, (list, tuple)) or value in choices


def _fits(type_: str, value: object) -> bool:
    """Whether a value can be one of this type; one that cannot was saved for another input."""
    if value is None:
        return True
    if type_ in ("INT", "FLOAT"):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_ == "BOOLEAN":
        return isinstance(value, bool)
    if type_ in ("STRING", "PAINTER"):
        return isinstance(value, str)
    return type_ in _WIDGET_TYPES
