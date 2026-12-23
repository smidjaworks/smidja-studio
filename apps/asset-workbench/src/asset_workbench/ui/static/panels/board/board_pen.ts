// The pen while it is held on the board (board.tsx, board drawing canvas 2026-10-29): picked up
// (into a drawing, or a new one each time a stroke lands away from the last), its tool, colour and
// width kept between visits, each stroke put into a drawing as one step of undo, and one sweep of
// the eraser one step too. Put down, the drawing last drawn into is left selected.

import { useRef, useState } from "../../vendor/hooks.module.js";
import { clamp } from "../../lib/format.js";
import { pref, setPref } from "../../lib/prefs.js";
import { useBanner } from "../../ui/banner.js";
import { t } from "../../lib/i18n.js";
import { SIZES, erase, putStroke } from "./ink_model.js";
import type { PenPatch, PenState, PenTool } from "./ink.js";
import type { Point, Stroke } from "./model.js";
import { regroup } from "./board_model.js";
import { boardColours } from "./swatch_model.js";
import type { DocState, Selection } from "./board_doc.js";

type Held = Pick<PenState, "tool" | "colour" | "size">;

// What the pen was last held as: its tool, colour and width (0-2), kept between visits.
const PEN: Held = { tool: "pen", colour: "#e8e2d6", size: 1 };
const isHeld = (value: unknown): boolean => {
  const held = value as Partial<Held> | null; // checked field by field here before it is used
  return !!held && (held.tool === "eraser" || !!(held.tool && held.tool in SIZES)) && typeof held.colour === "string"
    && [0, 1, 2].includes(held.size as number); // includes takes any value; a size not one of them fails
};
const penPref = (): Held => pref("board.pen", PEN, isHeld);

// The colours the pen is offered: the swatches', then those drawn with already.
function penColoursOf(docs: DocState): string[] {
  const items = docs.current().items;
  return [...new Set([...boardColours(items).map((colour) => colour.hex),
    ...items.flatMap((it) => (it.kind === "ink" ? it.strokes.map((stroke) => stroke.colour) : []))])].slice(0, 16);
}

export function useBoardPen(docs: DocState, sel: Selection) {
  const showBanner = useBanner();
  const [pen, setPen] = useState<PenState | null>(null);
  const isErasingRef = useRef(false);
  const startPen = (into: string | null = null) => {
    setPen({ ...penPref(), into, forced: !!into });
    sel.setSelection(new Set()); sel.setSelEdge(null); sel.setEditing(null); sel.setPageOpen(null); sel.setNoteEdit(null);
  };
  // Put down, the drawing last drawn into is left selected.
  const stopPen = () => {
    const last = pen?.into && docs.current().items.find((it) => it.id === pen.into);
    setPen(null);
    if (last) sel.setSelection(new Set([last.id]));
  };
  const penWith = (patch: PenPatch) => setPen((was) => {
    const next = { ...(was as PenState), ...patch }; // the pen's keys and bar only answer while it is held
    setPref("board.pen", { tool: next.tool, colour: next.colour, size: next.size });
    return next;
  });
  const widthBy = (by: number) => penWith({ size: clamp((pen?.size ?? 0) + by, 0, 2) });
  const drawn = (points: number[], pressure: number[] | null) => {
    if (!pen) return;
    const tool: Exclude<PenTool, "eraser"> = pen.tool === "eraser" ? "pen" : pen.tool;
    const stroke: Stroke = { pen: tool, colour: pen.colour, size: SIZES[tool][pen.size], points, ...(pressure ? { pressure } : {}) };
    const put = putStroke(docs.current().items, stroke, pen.into, pen.forced);
    if (!put) { showBanner.warn(t("the board holds all the drawing it can; remove a drawing to draw more")); return; }
    docs.remember();
    docs.setDoc((doc) => doc && { ...doc, items: regroup(put.items) });
    setPen((was) => was && { ...was, into: put.into });
  };
  // One sweep of the eraser is one step of undo, taken when it first takes something off.
  const rubbed = (p: Point, reach: number, cut: boolean, isFirst: boolean) => {
    const items = docs.current().items;
    if (isFirst) isErasingRef.current = true;
    if (isErasingRef.current && erase(items, p, reach, cut) !== items) { docs.remember(); isErasingRef.current = false; }
    docs.setDoc((doc) => {
      if (!doc) return doc;
      const left = erase(doc.items, p, reach, cut);
      if (left === doc.items) return doc;
      const kept = new Set(left.map((it) => it.id));
      return { ...doc, items: left, edges: doc.edges.filter((e) => kept.has(e.from) && kept.has(e.to)) };
    });
  };
  return { pen, startPen, stopPen, penWith, widthBy, drawn, rubbed, penColours: () => penColoursOf(docs) };
}

export type PenControls = ReturnType<typeof useBoardPen>;
