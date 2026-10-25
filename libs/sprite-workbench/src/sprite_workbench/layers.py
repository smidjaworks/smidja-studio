"""A frame's hand work as a stack of layers over its source, folded into one picture.

The edit page keeps the same stack (``stages/edit/model/layers.js``); both read a layer by
its kind, so a new kind is one entry here and one there. A frame's source is the original
or what a source operation (the key) made of it; the layers go over it in order:

    mask     one channel; replaces the alpha of what is under it (what stays)
    pixels   RGBA; laid over what is under it (paint)

A layer that is hidden is skipped; ``opacity`` (0-1) fades it into what is under it.
A new source resets the layers whose kind ``follows_source``: a mask cut for the old
source's edges means nothing on the new one, so it starts again from the new alpha.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image, ImageChops


@dataclass(frozen=True)
class LayerKind:
    name: str
    mode: str  # the PIL mode a layer of this kind is held in
    apply: Callable[[Image.Image, Image.Image, float], Image.Image]
    follows_source: bool = False


@dataclass(frozen=True)
class Layer:
    id: str
    kind: str
    image: Image.Image
    visible: bool = True
    opacity: float = 1.0


def _mask(under: Image.Image, mask: Image.Image, opacity: float) -> Image.Image:
    out = under.copy()
    if opacity >= 1:
        out.putalpha(mask)
    else:
        out.putalpha(ImageChops.blend(under.getchannel("A"), mask, opacity))
    return out


def _pixels(under: Image.Image, paint: Image.Image, opacity: float) -> Image.Image:
    if opacity < 1:
        paint = paint.copy()
        paint.putalpha(paint.getchannel("A").point(lambda a: round(a * opacity)))
    return Image.alpha_composite(under, paint)


KINDS: dict[str, LayerKind] = {}


def register(kind: LayerKind) -> LayerKind:
    KINDS[kind.name] = kind
    return kind


register(LayerKind("mask", "L", _mask, follows_source=True))
register(LayerKind("pixels", "RGBA", _pixels))


def kind(name: str) -> LayerKind:
    try:
        return KINDS[name]
    except KeyError:
        raise ValueError(f"layer kind must be one of {', '.join(KINDS)}, not {name!r}") from None


def fold(source: Image.Image, layers: tuple[Layer, ...]) -> Image.Image:
    """The source with every visible layer applied in order."""
    image = source.convert("RGBA")
    for layer in layers:
        if layer.visible and layer.opacity > 0:
            image = kind(layer.kind).apply(image, layer.image, layer.opacity)
    return image


def under_new_source(layers: tuple[Layer, ...]) -> tuple[Layer, ...]:
    """The layers that stay when the source is replaced."""
    return tuple(layer for layer in layers if not kind(layer.kind).follows_source)


# The stack the page has always kept, by the names its first wire format used.
CUT, PAINT = "mask", "paint"
DEFAULT = ((CUT, "mask"), (PAINT, "pixels"))


def upgrade(spec: dict | None) -> dict | None:
    """One frame's work in the first wire format (``key``, ``mask``, ``paint``) as a stack:
    ``{"source": {"op", "knobs"} | None, "layers": [{"id", "kind", "png"}]}``; a stack as it is."""
    if spec is None or "layers" in spec or "source" in spec:
        return spec
    layers = []
    if spec.get("mask") is not None:
        layers.append({"id": CUT, "kind": "mask", "png": spec["mask"]})
    if spec.get("paint") is not None:
        layers.append({"id": PAINT, "kind": "pixels", "png": spec["paint"]})
    key = spec.get("key")
    return {"source": {"op": "remove-background", "knobs": key} if key is not None else None, "layers": layers}
