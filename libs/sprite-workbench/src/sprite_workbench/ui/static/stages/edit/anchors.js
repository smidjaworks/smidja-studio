"use strict";

// Anchors on the edit page: a pivot, a hurtbox, a hitbox and named points per frame, in the
// frame's own pixels (sprite_workbench/anchors.py keeps them beside the cutouts). This module is
// the held state and its arithmetic -- pure functions over `{points: [name], frames: {index: entry}}`
// that return a new value -- and the overlay that draws a frame's marks. The pointer work that
// places them is index.js's, like every other tool's.

import { html } from "../../html.js";

export const PLACES = [
  ["pivot", "pivot"],
  ["hurtbox", "hurtbox"],
  ["hitbox", "hitbox"],
  ["point", "point"],
];
export const APPLY = [
  ["frame", "this frame"],
  ["checked", "checked"],
  ["all", "all frames"],
];

export const empty = () => ({ points: [], frames: {} });

// The server's document (frames keyed by file stem) as the page holds it (keyed by frame index).
export function fromServer(doc, frames) {
  const held = empty();
  if (!doc) return held;
  held.points = [...(doc.points || [])];
  const stems = new Map(frames.map((f) => [f.name.replace(/\.[^.]+$/, ""), f.index]));
  for (const [stem, entry] of Object.entries(doc.frames || {})) {
    if (stems.has(stem)) held.frames[stems.get(stem)] = JSON.parse(JSON.stringify(entry));
  }
  return held;
}

export const isEmpty = (held) => Object.keys(held.frames).length === 0;

// What a save sends: the held marks, and -- when `follow` is on -- a pivot on the feet of every
// measured frame that has none, so the set's pivots stay on its foot line.
export function toServer(held, survey, follow) {
  const frames = {};
  for (const [index, entry] of Object.entries(held.frames)) frames[index] = entry;
  if (follow && survey && !isEmpty(held)) {
    survey.frames.forEach((f, index) => {
      if (!f.height) return;
      const entry = frames[index] || {};
      if (!entry.pivot) frames[index] = { ...entry, pivot: footPivot(f) };
    });
  }
  return { points: held.points, frames };
}

// Where the feet are in a surveyed frame: the middle of the character box, on its bottom row.
export const footPivot = (f) => [Math.round(f.left + f.width / 2), f.foot + 1];

export const entryOf = (held, index) => held.frames[index] || {};

function touch(held, indices, change) {
  const frames = { ...held.frames };
  for (const index of indices) {
    const entry = { ...(frames[index] || {}) };
    change(entry, index);
    if (entry.points && !Object.keys(entry.points).length) delete entry.points;
    if (Object.keys(entry).length) frames[index] = entry;
    else delete frames[index];
  }
  return { ...held, frames };
}

// Put a mark on `indices`. `value` is [x, y] for a pivot or a point, [x, y, w, h] for a box;
// a function is called per frame, for a value that depends on the frame.
export function place(held, indices, kind, value, name = "") {
  const next = touch(held, indices, (entry, index) => {
    const v = typeof value === "function" ? value(index) : value;
    if (v == null) return;
    if (kind === "point") entry.points = { ...(entry.points || {}), [name]: v };
    else entry[kind] = v;
  });
  if (kind === "point" && name && !next.points.includes(name)) next.points = [...next.points, name];
  return next;
}

export function clear(held, indices, kind, name = "") {
  return touch(held, indices, (entry) => {
    if (kind === "point") {
      if (entry.points) {
        entry.points = { ...entry.points };
        delete entry.points[name];
      }
    } else {
      delete entry[kind];
    }
  });
}

export function addPoint(held, name) {
  return held.points.includes(name) ? held : { ...held, points: [...held.points, name] };
}

// A point name goes from the set, and from every frame that placed it.
export function removePoint(held, name) {
  const next = touch(held, Object.keys(held.frames).map(Number), (entry) => {
    if (entry.points) {
      entry.points = { ...entry.points };
      delete entry.points[name];
    }
  });
  return { ...next, points: held.points.filter((p) => p !== name) };
}

// Every mark of frame `from` on frame `to`.
export function copyFrom(held, from, to) {
  const source = held.frames[from];
  if (!source) return held;
  return touch(held, [to], (entry) => {
    Object.assign(entry, JSON.parse(JSON.stringify(source)));
  });
}

export function move(held, indices, kind, name, dx, dy, size) {
  return touch(held, indices, (entry) => {
    const at = kind === "point" ? (entry.points || {})[name] : entry[kind];
    if (!at) return;
    const next = [...at];
    if (kind === "pivot" || kind === "point") {
      next[0] = Math.max(0, Math.min(size.width, at[0] + dx));
      next[1] = Math.max(0, Math.min(size.height, at[1] + dy));
    } else {
      next[0] = Math.max(0, Math.min(size.width - at[2], at[0] + dx));
      next[1] = Math.max(0, Math.min(size.height - at[3], at[1] + dy));
    }
    if (kind === "point") entry.points = { ...entry.points, [name]: next };
    else entry[kind] = next;
  });
}

// A corner dragged to another: the box between them, kept inside the frame and at least 1×1.
export function boxBetween(a, b, size) {
  const x0 = Math.max(0, Math.min(a.x, b.x));
  const y0 = Math.max(0, Math.min(a.y, b.y));
  const x1 = Math.min(size.width, Math.max(a.x, b.x));
  const y1 = Math.min(size.height, Math.max(a.y, b.y));
  return [x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0)];
}

// How many frames carry anything, for the fold's summary and the filmstrip.
export function marked(held) {
  return Object.keys(held.frames).length;
}

export function summary(held, index) {
  const entry = entryOf(held, index);
  const parts = [];
  if (entry.pivot) parts.push("pivot");
  if (entry.hurtbox) parts.push("hurtbox");
  if (entry.hitbox) parts.push("hitbox");
  const n = Object.keys(entry.points || {}).length;
  if (n) parts.push(`${n} point${n === 1 ? "" : "s"}`);
  return parts.join(" · ");
}

// The marks of one frame, drawn over it. The wrap that holds it is the frame at `zoom`, so the
// svg takes the frame's pixels as its coordinates. `draft` is a box still being dragged.
export function AnchorLayer({ entry, draft, draftKind, width, height, zoom, selected }) {
  const box = (kind, b, cls) =>
    html`<rect class=${"mark-box " + cls} x=${b[0]} y=${b[1]} width=${b[2]} height=${b[3]} />`;
  const cross = (at, cls, key) => html`<g class=${"mark-cross " + cls} key=${key}>
    <path d=${`M${at[0]} ${at[1] - 3.5}V${at[1] + 3.5}M${at[0] - 3.5} ${at[1]}H${at[0] + 3.5}`} />
    <circle cx=${at[0]} cy=${at[1]} r="1.6" />
  </g>`;
  const at = (x, y) => `left:${x * zoom}px;top:${y * zoom}px`;
  return html`<svg class="anchor-layer" viewBox=${`0 0 ${width} ${height}`} preserveAspectRatio="none"
                    aria-label="anchors of this frame">
    ${entry.hurtbox && box("hurtbox", entry.hurtbox, "hurt" + (selected === "hurtbox" ? " on" : ""))}
    ${entry.hitbox && box("hitbox", entry.hitbox, "hit" + (selected === "hitbox" ? " on" : ""))}
    ${draft && box(draftKind, draft, (draftKind === "hitbox" ? "hit" : "hurt") + " draft")}
    ${entry.pivot && cross(entry.pivot, "pivot" + (selected === "pivot" ? " on" : ""), "pivot")}
    ${Object.entries(entry.points || {}).map(([name, at]) => html`<g class=${"mark-point" + (selected === "point:" + name ? " on" : "")} key=${name}>
      <path d=${`M${at[0]} ${at[1] - 3}L${at[0] + 3} ${at[1]}L${at[0]} ${at[1] + 3}L${at[0] - 3} ${at[1]}Z`} />
    </g>`)}
  </svg>
  <div class="anchor-chips">
    ${entry.hurtbox && html`<span class="size-chip ok mark-chip" style=${at(entry.hurtbox[0], entry.hurtbox[1])}>hurtbox ${entry.hurtbox[2]}×${entry.hurtbox[3]}</span>`}
    ${entry.hitbox && html`<span class="size-chip warn mark-chip" style=${at(entry.hitbox[0], entry.hitbox[1])}>hitbox ${entry.hitbox[2]}×${entry.hitbox[3]}</span>`}
    ${draft && html`<span class="size-chip mark-chip" style=${at(draft[0], draft[1])}>${draft[2]}×${draft[3]}</span>`}
    ${entry.pivot && html`<span class="size-chip mark-chip below" style=${at(entry.pivot[0], entry.pivot[1])}>pivot ${entry.pivot[0]}, ${entry.pivot[1]}</span>`}
    ${Object.entries(entry.points || {}).map(([name, p]) => html`<span key=${name} class="size-chip warn mark-chip side" style=${at(p[0], p[1])}>${name} ${p[0]}, ${p[1]}</span>`)}
  </div>`;
}
