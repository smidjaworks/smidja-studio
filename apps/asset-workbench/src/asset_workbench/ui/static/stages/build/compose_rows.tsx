// What compose's layers strip lists (canvas 5B): its rows top first -- the front layers, the base,
// the behind ones -- each with the line under its name and its picture, and a row's right-click
// menu. Drawn by compose.tsx; the changes they make are compose_state.ts's.

import type { JSX } from "preact";
import { IconArrowDown, IconArrowUp, IconCopy, IconEye, IconImage, IconPencil, IconTrash } from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";
import * as api from "./api.js";
import { BASE, isShadow, nameOf, sourceLabel, blendWord } from "./compose_model.js";
import type { ComposeData, Layer } from "./compose_model.js";
import type { LayerRowData } from "../../shared/layers_strip.js";
import { keyOf } from "../../lib/keymap.js";
import { t, tn } from "../../lib/i18n.js";

// A menu row that runs something when it is picked.
export type RunItem = Exclude<MenuItem, "divider"> & { run: () => void };
type LayerMenu = { label: string; head?: JSX.Element; items: (RunItem | "divider")[] };

type RowsOptions = {
  layers: Layer[]; data: ComposeData; sheet: string; selected: string | null; isBaseHidden: boolean; v?: string | null;
};

// The line under a layer's name: where it rides, its window, its opacity and blend.
function lineOf(layer: Layer, isGone: boolean): string {
  if (isGone) return t("its set is gone");
  const opacity = (layer.opacity ?? 100) < 100 ? ` · ${Math.round(layer.opacity)}%` : "";
  if (isShadow(layer)) return t("under the base") + opacity;
  const span = layer.use ? ` · ${layer.use[0] + 1}–${layer.use[1] + 1}` : "";
  const blend = layer.blend && layer.blend !== "normal" ? ` · ${blendWord(layer.blend)}` : "";
  return t("on {point}", { point: layer.to }) + span + opacity + blend;
}

function thumbOf(layer: Layer, isGone: boolean, v?: string | null): JSX.Element | false {
  return isShadow(layer)
    ? <span class="layer-thumb cl-shadow" aria-hidden="true"></span>
    : !isGone && <img class="layer-thumb" alt="" draggable={false} src={api.compose.layerUrl(layer.set, layer.use ? layer.use[0] : 0, v)} />;
}

// The base's row: the sheet animation the layers ride, never renamed.
function baseRow({ data, sheet, isBaseHidden, v }: RowsOptions): LayerRowData {
  const on = data.base.animation;
  const frames = tn(data.base.count, "{n} frame", "{n} frames");
  return {
    id: BASE,
    name: t("base"),
    kind: on ? `${sheet} › ${on} · ${frames}` : frames,
    thumb: <img class="layer-thumb" alt="" draggable={false} src={api.compose.baseThumbUrl(0, 68, v)} />,
    visible: !isBaseHidden,
    renamable: false,
    title: t("the base: a layer above it stands in front, below it behind"),
    className: "base",
  };
}

function layerRow(layer: Layer, { data, sheet, selected, v }: RowsOptions): LayerRowData {
  const isGone = data.gone.includes(layer.id);
  return {
    id: layer.id,
    name: nameOf(layer),
    kind: lineOf(layer, isGone),
    thumb: thumbOf(layer, isGone, v),
    visible: layer.visible,
    on: layer.id === selected,
    locked: !!layer.lock,
    title: isShadow(layer) ? sourceLabel(layer.set) : `${sourceLabel(layer.set, sheet)}${layer.use ? ` ${layer.use[0] + 1}–${layer.use[1] + 1}` : ""}`,
    className: isGone ? "gone" : "",
  };
}

// The strip's rows, top first: the front layers, the base, the behind ones.
export function stripRows(options: RowsOptions): LayerRowData[] {
  const { layers } = options;
  return [
    ...layers.filter((l) => l.order !== "behind").reverse().map((l) => layerRow(l, options)),
    baseRow(options),
    ...layers.filter((l) => l.order === "behind").reverse().map((l) => layerRow(l, options)),
  ];
}

// What a layer's menu does; each names the layer it was opened on.
type MenuActions = {
  rename: (id: string) => void; duplicate: (id: string) => void; replace: (id: string) => void;
  toFront: (id: string) => void; behind: (id: string) => void; solo: (id: string) => void; remove: (id: string) => void;
};

type MenuOptions = { target: Layer; rows: LayerRowData[]; isFull: boolean; solo: string | null; actions: MenuActions };

const icon = (Icon: (props: IconProps) => JSX.Element) => <Icon size="md" />;

// The right-click menu of a layer's row.
export function layerMenu({ target, rows, isFull, solo, actions }: MenuOptions): LayerMenu {
  const id = target.id;
  const isTop = rows[0].id === id;
  const under = rows[rows.findIndex((row) => row.id === BASE) + 1];
  const items: (RunItem | "divider" | false)[] = [
    { id: "rename", label: t("rename"), icon: icon(IconPencil), key: keyOf("compose", "renameLayer"), run: () => actions.rename(id) },
    { id: "duplicate", label: t("duplicate"), icon: icon(IconCopy), key: keyOf("compose", "duplicateLayer"),
      disabled: isFull || isShadow(target), run: () => actions.duplicate(id) },
    !isShadow(target) && { id: "replace", label: t("replace the picture…"), icon: icon(IconImage), run: () => actions.replace(id) },
    "divider",
    { id: "front", label: t("bring to the front"), icon: icon(IconArrowUp), key: keyOf("compose", "toFront"), disabled: isTop,
      run: () => actions.toFront(id) },
    { id: "behind", label: t("send behind the base"), icon: icon(IconArrowDown), disabled: !!under && under.id === id,
      run: () => actions.behind(id) },
    { id: "solo", label: solo === id ? t("show all layers") : t("show only this"), icon: icon(IconEye), key: t("alt+click"),
      run: () => actions.solo(id) },
    "divider",
    { id: "remove", label: t("remove"), icon: icon(IconTrash), danger: true, run: () => actions.remove(id) },
  ];
  return {
    label: t("{name} menu", { name: nameOf(target) }),
    head: <span>{nameOf(target)}</span>,
    items: items.filter((item): item is RunItem | "divider" => !!item),
  };
}

// The row of a menu called `id`, to run.
export const menuRun = (menu: LayerMenu, id: string): RunItem | undefined =>
  menu.items.find((item): item is RunItem => item !== "divider" && item.id === id);
