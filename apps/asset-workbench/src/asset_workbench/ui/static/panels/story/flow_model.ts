// Where a dialog's flow (flow.tsx) puts its nodes, worked out from the flow alone: pure, so the
// view only draws.

import type { Place } from "../../shared/plane.js";
import type { DialogView } from "./model.js";

export const NODE_W = 240;
export const NODE_H = 130;
export const PAD = 40;
const GAP_X = 90;
const GAP_Y = 60;

type Flow = DialogView["flow"];

export const GLYPH: Record<string, string> = { background: "▣", music: "♪", sound: "🔊" };

// Each node's level: a column per step away from the start, walking the edges, in the order they
// are reached; a node no edge reaches sits in a last column.
function levelsOf(flow: Flow): { level: Map<string, number>; order: string[] } {
  const level = new Map<string, number>();
  const order: string[] = [];
  const out = new Map<string, string[]>();
  flow.edges.forEach((edge) => out.set(edge.from, [...(out.get(edge.from) || []), edge.to]));
  const queue = flow.nodes.filter((node) => node.start).map((node) => node.id);
  queue.forEach((id) => level.set(id, 0));
  while (queue.length) {
    const id = queue.shift() as string; // the loop runs only while the queue holds one
    order.push(id);
    for (const to of out.get(id) || []) {
      if (!level.has(to)) { level.set(to, (level.get(id) ?? 0) + 1); queue.push(to); }
    }
  }
  const last = Math.max(-1, ...level.values()) + 1;
  flow.nodes.forEach((node) => { if (!level.has(node.id)) { level.set(node.id, last); order.push(node.id); } });
  return { level, order };
}

// Where each node sits: its saved place, or its level and its row in that level.
export function layout(flow: Flow): Map<string, Place> {
  const { level, order } = levelsOf(flow);
  const rows = new Map<number, number>();
  const places = new Map<string, Place>();
  for (const id of order) {
    const column = level.get(id) ?? 0;
    const row = rows.get(column) || 0;
    rows.set(column, row + 1);
    places.set(id, { x: PAD + column * (NODE_W + GAP_X), y: PAD + row * (NODE_H + GAP_Y) });
  }
  flow.nodes.forEach((node) => {
    if (node.map_x != null || node.map_y != null) {
      const place = places.get(node.id) as Place; // every node was placed above
      places.set(node.id, { x: node.map_x ?? place.x, y: node.map_y ?? place.y });
    }
  });
  return places;
}
