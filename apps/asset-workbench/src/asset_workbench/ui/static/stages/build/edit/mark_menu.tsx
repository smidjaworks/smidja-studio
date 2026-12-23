// The right-click menu on an anchor mark (canvas 2026-10-25, E), a builder as menus.tsx's are: which
// mark a press is on (`markAt`), and copying it to other frames, changing a box's shape, taking it off.

import * as marks from "./anchors.js";
import type { MarkBox, MarkEntry, MarkKind } from "./anchors.js";
import { keyOf } from "../../../lib/keymap.js";
import { tidyMenu } from "../../../ui/menus.js";
import type { EditMenu, Maybe, RunItem } from "./menus.js";
import type { Point } from "./model/types.js";
import { t, tw } from "../../../lib/i18n.js";
import { sizeText } from "../../../lib/format.js";

// A mark under the pointer: its kind, its name (a point's), its value.
export type Mark = { kind: MarkKind; name: string; value: MarkBox };

// What a press at `p` (frame pixels) is on, among this frame's marks: a point or the pivot within a
// few screen pixels, else the box it is inside (the hitbox first, as it is drawn over the hurtbox).
export function markAt(entry: MarkEntry, p: Point, zoom: number): Mark | null {
  const isNear = (q: number[]) => Math.hypot(q[0] - p.x, q[1] - p.y) * zoom <= 8;
  for (const [name, at] of Object.entries(entry.points || {})) if (isNear(at)) return { kind: "point", name, value: at };
  if (entry.pivot && isNear(entry.pivot)) return { kind: "pivot", name: "", value: entry.pivot };
  for (const kind of ["hitbox", "hurtbox"] as const) {
    const value = entry[kind];
    if (!value) continue;
    const [x, y, w, h] = marks.boundsOf(value);
    if (p.x >= x && p.x <= x + w && p.y >= y && p.y <= y + h) return { kind, name: "", value };
  }
  return null;
}

const BOX_SHAPES = marks.BOX_SHAPES.map(([id]) => id);

export type MarkActs = {
  copyMark: (mark: Mark, indices: number[] | null) => void;
  setMark: (mark: Mark, value: MarkBox) => void;
  convex: (kind: MarkKind) => void;
  deleteMark: (mark: Mark) => void;
};

type MarkMenuAbout = { mark: Mark; index: number; count: number; checkedOthers: number[]; foot: number | null };

// A box's shape and bounds; null for a point or the pivot.
function boxOf(mark: Mark): { shape: string; bounds: number[] } | null {
  if (!marks.isBoxKind(mark.kind)) return null;
  return { shape: marks.shapeOf(mark.value), bounds: marks.boundsOf(mark.value) };
}

function markTitle(mark: Mark, box: { shape: string; bounds: number[] } | null): string {
  const xy = mark.value as number[]; // a point's and the pivot's value is [x, y]
  if (mark.kind === "point") return `${mark.name} · ${xy[0]}, ${xy[1]}`;
  if (mark.kind === "pivot") return `${t("pivot")} · ${xy[0]}, ${xy[1]}`;
  return box ? `${tw(mark.kind)} · ${tw(box.shape)} ${sizeText(box.bounds[2], box.bounds[3])}` : tw(mark.kind);
}

// A box's other shapes, and "make convex" for an outline that is not.
function shapeItems(mark: Mark, box: { shape: string; bounds: number[] } | null, acts: MarkActs): Maybe[] {
  if (!box) return [];
  const { value } = mark;
  const isConcave = !Array.isArray(value) && value.shape === "polygon" && !marks.isConvex(value.points);
  return [
    ...(BOX_SHAPES.includes(box.shape)
      ? BOX_SHAPES.filter((shape) => shape !== box.shape).map((shape) => ({
        id: "as-" + shape, label: shape === "ellipse" ? t("make it an ellipse") : shape === "capsule" ? t("make it a capsule") : t("make it a rect"), run: () => acts.setMark(mark, marks.withShape(shape, box.bounds)),
      }))
      : []),
    isConcave && { id: "convex", label: t("make convex"), run: () => acts.convex(mark.kind) },
  ];
}

// On an anchor mark: copy it to other frames, change a box's shape, take it off.
export function markMenu({ mark, index, count, checkedOthers, foot }: MarkMenuAbout, acts: MarkActs): EditMenu {
  const box = boxOf(mark);
  const xy = mark.value as number[]; // read only for the pivot, whose value is [x, y]
  return {
    label: t("{name} menu", { name: tw(mark.kind) }),
    head: <span class="ctx-hex">{markTitle(mark, box)}</span>,
    items: tidyMenu<RunItem>([
      { id: "next", label: t("copy to the next frame"), disabled: index >= count - 1, run: () => acts.copyMark(mark, [index + 1]) },
      {
        id: "checked", label: t("copy to the checked"), desc: t("{n} checked", { n: checkedOthers.length }), disabled: !checkedOthers.length,
        run: () => acts.copyMark(mark, checkedOthers),
      },
      { id: "every", label: t("copy to every frame"), run: () => acts.copyMark(mark, null) },
      mark.kind === "pivot" && foot != null && {
        id: "foot", label: t("snap to the foot line"), desc: `y ${foot}`, disabled: xy[1] === foot,
        run: () => acts.setMark(mark, [xy[0], foot]),
      },
      "divider",
      ...shapeItems(mark, box, acts),
      "divider",
      { id: "delete", label: t("remove"), key: keyOf("edit.tools", "anchorDelete"), danger: true, run: () => acts.deleteMark(mark) },
    ]),
  };
}
