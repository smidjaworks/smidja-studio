"use strict";

// The board's document and what can be worked out from it, with no drawing: which group an item
// falls in, the frames of a selection, where a relation's line meets two frames, and the colours
// of a picture. The board place (board.js) holds the document; the
// canvas (board_canvas.js) draws it.
//
// A document is {items, edges}, as the server keeps it (board.py). Items are drawn in their order,
// containers (groups) always behind the rest. What each kind of item is lives in board_kinds.js.

import { isContainer } from "./board_kinds.js";
import { t } from "../lib/i18n.js";

export const RELATIONS = ["wields", "wears", "lives in", "enemy of", "friend of", "variant of", "favourite weapon", "made from"];

export const centre = (it) => ({ x: it.x + it.w / 2, y: it.y + it.h / 2 });

export const inside = (p, it) => p.x >= it.x && p.x <= it.x + it.w && p.y >= it.y && p.y <= it.y + it.h;

export const overlaps = (a, b) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;

// The smallest container (a group) whose frame holds the item's centre, or null.
export function groupAt(items, item) {
  const c = centre(item);
  const holding = items.filter((g) => isContainer(g) && g.id !== item.id && inside(c, g));
  holding.sort((a, b) => a.w * a.h - b.w * b.h);
  return holding[0] || null;
}

// The items of a group, by their `group` field.
export const membersOf = (items, groupId) => items.filter((it) => it.group === groupId);

// The frame round a list of items, or null for none.
export function bounds(items) {
  if (!items.length) return null;
  const x = Math.min(...items.map((i) => i.x));
  const y = Math.min(...items.map((i) => i.y));
  return { x, y, w: Math.max(...items.map((i) => i.x + i.w)) - x, h: Math.max(...items.map((i) => i.y + i.h)) - y };
}

// Where the line from a frame's centre towards `to` leaves the frame.
function edgePoint(it, to) {
  const c = centre(it);
  const dx = to.x - c.x;
  const dy = to.y - c.y;
  if (!dx && !dy) return c;
  const sx = dx ? (it.w / 2) / Math.abs(dx) : Infinity;
  const sy = dy ? (it.h / 2) / Math.abs(dy) : Infinity;
  const s = Math.min(sx, sy);
  return { x: c.x + dx * s, y: c.y + dy * s };
}

// A relation's line: from the edge of one frame to the edge of the other, and its middle.
export function edgeLine(a, b) {
  const p = edgePoint(a, centre(b));
  const q = edgePoint(b, centre(a));
  return { x1: p.x, y1: p.y, x2: q.x, y2: q.y, mx: (p.x + q.x) / 2, my: (p.y + q.y) / 2 };
}

// A frame `w` × `h` no bigger than `max` on its long side.
export function fitted(w, h, max = 240) {
  const s = Math.min(1, max / Math.max(w, h, 1));
  return { w: Math.max(16, Math.round(w * s)), h: Math.max(16, Math.round(h * s)) };
}

const hex2 = (n) => n.toString(16).padStart(2, "0");

// The `count` colours a picture is mostly made of, by a coarse count of its pixels (transparent
// ones left out), most common first, near repeats skipped.
export function coloursOf(url, count = 5) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const side = 64;
      const canvas = document.createElement("canvas");
      const s = Math.min(1, side / Math.max(img.width, img.height));
      canvas.width = Math.max(1, Math.round(img.width * s));
      canvas.height = Math.max(1, Math.round(img.height * s));
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
      const bins = new Map();
      for (let i = 0; i < data.length; i += 4) {
        if (data[i + 3] < 128) continue;
        const key = ((data[i] >> 4) << 8) | ((data[i + 1] >> 4) << 4) | (data[i + 2] >> 4);
        const bin = bins.get(key) || { n: 0, r: 0, g: 0, b: 0 };
        bin.n++; bin.r += data[i]; bin.g += data[i + 1]; bin.b += data[i + 2];
        bins.set(key, bin);
      }
      const ranked = [...bins.values()].sort((a, b) => b.n - a.n)
        .map((b) => [Math.round(b.r / b.n), Math.round(b.g / b.n), Math.round(b.b / b.n)]);
      const picked = [];
      for (const c of ranked) {
        if (picked.every((p) => Math.abs(p[0] - c[0]) + Math.abs(p[1] - c[1]) + Math.abs(p[2] - c[2]) > 60)) picked.push(c);
        if (picked.length >= count) break;
      }
      resolve(picked.map(([r, g, b]) => `#${hex2(r)}${hex2(g)}${hex2(b)}`));
    };
    img.onerror = () => reject(new Error(t("the picture could not be read")));
    img.src = url;
  });
}
