"""A frame's hand work as a stack of layers over its source, folded into one picture.

The edit page keeps the same stack (``stages/build/edit/model/layers.ts``); both read a layer by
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

from .refusals import Invalid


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
        raise Invalid(
            "edit.layer_kind_unknown",
            "layer kind must be one of {allowed}, not {value!r}",
            allowed=", ".join(KINDS),
            value=name,
        ) from None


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


@dataclass(frozen=True)
class Slot:
    """One layer of a set's layout: every frame of the set has it, in this order, shown or hidden
    and as opaque as here; what is painted on it is each frame's own."""

    id: str
    kind: str
    name: str
    visible: bool = True
    opacity: float = 1.0


def conform(
    source: Image.Image, stack: tuple[Layer, ...], layout: tuple[Slot, ...] | None
) -> tuple[Layer, ...]:
    """A frame's stack laid out as the set's layout says: the layout's order, visibility and
    opacity, a layer the layout no longer has left out. A slot the frame has no pixels for is how
    the layer starts, which for a mask is the source's alpha (it cuts what is under it to the
    silhouette) and for pixels is nothing. No layout: the stack as it is."""
    if layout is None:
        return stack
    held = {layer.id: layer for layer in stack}
    out = []
    for slot in layout:
        layer = held.get(slot.id)
        if layer is not None and layer.kind == slot.kind:
            image = layer.image
        elif slot.kind == "mask":
            image = source.convert("RGBA").getchannel("A")
        else:
            continue
        out.append(Layer(slot.id, slot.kind, image, slot.visible, slot.opacity))
    return tuple(out)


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
    return {
        "source": {"op": "remove-background", "knobs": key} if key is not None else None,
        "layers": layers,
    }
