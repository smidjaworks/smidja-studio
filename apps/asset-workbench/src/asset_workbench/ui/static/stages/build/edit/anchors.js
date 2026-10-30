"use strict";

// Anchors on the edit page: a pivot, a hurtbox, a hitbox and named points per frame, in the
// frame's own pixels (sprite_workbench/anchors.py keeps them beside the cutouts). This module is
// the held state and its arithmetic -- pure functions over `{points: [name], frames: {index: entry}}`
// that return a new value -- and the overlay that draws a frame's marks. The pointer work that
// places them is index.js's, like every other tool's.

import { html } from "../../../lib/html.js";
import { plural } from "../../../lib/format.js";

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

// A box is a rectangle, `[x, y, w, h]`, or a shape an engine has a collider for:
// `{shape: "ellipse" | "capsule", box}` or `{shape: "polygon", points: [[x, y], ...]}`, an outline as
// drawn: concave is fine, crossing itself is not.
export const SHAPES = [
  ["rect", "rect"],
  ["ellipse", "ellipse"],
  ["capsule", "capsule"],
  ["polygon", "polygon"],
  ["freehand", "freehand"],
];
export const MAX_CORNERS = 64;

export const empty = () => ({ points: [], frames: {} });

export const shapeOf = (value) => (Array.isArray(value) ? "rect" : value.shape);

// The rectangle around a box of any shape: [x, y, w, h].
export function boundsOf(value) {
  if (Array.isArray(value)) return value;
  if (value.box) return value.box;
  const xs = value.points.map((p) => p[0]);
  const ys = value.points.map((p) => p[1]);
  const x = Math.min(...xs);
  const y = Math.min(...ys);
  return [x, y, Math.max(...xs) - x, Math.max(...ys) - y];
}

// A dragged-out box as the chosen shape; a rectangle keeps its short form.
export const withShape = (shape, box) => (shape === "ellipse" || shape === "capsule" ? { shape, box } : box);

const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);

// The convex hull of some pixels (Andrew's monotone chain), counter-clockwise on screen.
export function hull(points) {
  const pts = [...new Map(points.map((p) => [p[0] + "," + p[1], p])).values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (pts.length < 3) return pts;
  const half = (list) => {
    const out = [];
    for (const p of list) {
      while (out.length >= 2 && cross(out[out.length - 2], out[out.length - 1], p) <= 0) out.pop();
      out.push(p);
    }
    out.pop();
    return out;
  };
  return [...half(pts), ...half([...pts].reverse())];
}

// An outline thinned to at most `max` corners by dropping the corner that adds the least area, so a
// notch that matters stays and a wobble goes.
export function thin(corners, max) {
  const out = [...corners];
  while (out.length > Math.max(3, max)) {
    let least = 0;
    let area = Infinity;
    out.forEach((p, i) => {
      const a = Math.abs(cross(out[(i + out.length - 1) % out.length], p, out[(i + 1) % out.length]));
      if (a < area) {
        area = a;
        least = i;
      }
    });
    out.splice(least, 1);
  }
  return out;
}

export function isConvex(points) {
  if (points.length < 3) return false;
  let sign = 0;
  for (let i = 0; i < points.length; i++) {
    const t = cross(points[i], points[(i + 1) % points.length], points[(i + 2) % points.length]);
    if (t) {
      if (sign && Math.sign(t) !== sign) return false;
      sign = Math.sign(t);
    }
  }
  return sign !== 0;
}

const meets = (a, b, c, d) => {
  const side = (p, q, r) => Math.sign(cross(p, q, r));
  const within = (p, q, r) => Math.min(p[0], q[0]) <= r[0] && r[0] <= Math.max(p[0], q[0]) && Math.min(p[1], q[1]) <= r[1] && r[1] <= Math.max(p[1], q[1]);
  const d1 = side(c, d, a);
  const d2 = side(c, d, b);
  const d3 = side(a, b, c);
  const d4 = side(a, b, d);
  if (d1 !== d2 && d3 !== d4) return true;
  return (d1 === 0 && within(c, d, a)) || (d2 === 0 && within(c, d, b)) || (d3 === 0 && within(a, b, c)) || (d4 === 0 && within(a, b, d));
};

// Whether an edge of the outline touches an edge it is not next to (the server refuses it too).
export function selfIntersects(points) {
  const n = points.length;
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      if (j === i + 1 || (i === 0 && j === n - 1)) continue;
      if (meets(points[i], points[(i + 1) % n], points[j], points[(j + 1) % n])) return true;
    }
  }
  return false;
}

// An outline from clicked or drawn pixels, as drawn: inside the frame, repeats and straight-through
// corners dropped, thinned to `max` corners. `convex` takes the hull instead. A loop that crosses
// itself falls back to its hull (a figure of eight has no outline); null when there is no area.
export function polygonFrom(points, size, max = MAX_CORNERS, convex = false) {
  const inside = points.map((p) => [Math.max(0, Math.min(size.width, Math.round(p[0]))), Math.max(0, Math.min(size.height, Math.round(p[1])))]);
  const apart = inside.filter((p, i) => i === 0 || p[0] !== inside[i - 1][0] || p[1] !== inside[i - 1][1]);
  while (apart.length > 1 && apart[0][0] === apart[apart.length - 1][0] && apart[0][1] === apart[apart.length - 1][1]) apart.pop();
  const bent = apart.filter((p, i) => cross(apart[(i + apart.length - 1) % apart.length], p, apart[(i + 1) % apart.length]) !== 0);
  let corners = convex || selfIntersects(bent) ? thin(hull(inside), max) : thin(bent, max);
  if (!convex && corners.length >= 3 && selfIntersects(corners)) corners = thin(hull(inside), max);
  return corners.length >= 3 ? { shape: "polygon", points: corners } : null;
}

// A polygon replaced by its convex hull, for an engine or a physics body that wants one.
export const convexOf = (value) => polygonFrom(value.points, { width: Infinity, height: Infinity }, MAX_CORNERS, true);

// How many marks a clear would take, for the clear menu's counts.
export function countOf(held, scope, index = null) {
  const frames = index === null ? Object.values(held.frames) : [held.frames[index]].filter(Boolean);
  let n = 0;
  for (const entry of frames) {
    if (scope === "all" || scope === "pivot") n += entry.pivot ? 1 : 0;
    if (scope === "all" || scope === "hurtbox") n += entry.hurtbox ? 1 : 0;
    if (scope === "all" || scope === "hitbox") n += entry.hitbox ? 1 : 0;
    if (scope === "all" || scope === "points") n += Object.keys(entry.points || {}).length;
  }
  return n;
}

// Take one kind of mark (or every mark) off every frame, or off `indices` only.
export function clearKind(held, scope, indices = Object.keys(held.frames).map(Number)) {
  return touch(held, indices, (entry) => {
    if (scope === "all" || scope === "pivot") delete entry.pivot;
    if (scope === "all" || scope === "hurtbox") delete entry.hurtbox;
    if (scope === "all" || scope === "hitbox") delete entry.hitbox;
    if (scope === "all" || scope === "points") delete entry.points;
  });
}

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
    const next = Array.isArray(at) ? [...at] : at;
    if (kind === "pivot" || kind === "point") {
      next[0] = Math.max(0, Math.min(size.width, at[0] + dx));
      next[1] = Math.max(0, Math.min(size.height, at[1] + dy));
    } else {
      const b = boundsOf(at);
      const mx = Math.max(-b[0], Math.min(size.width - b[2] - b[0], dx));
      const my = Math.max(-b[1], Math.min(size.height - b[3] - b[1], dy));
      if (!Array.isArray(at) && at.points) {
        entry[kind] = { ...at, points: at.points.map((q) => [q[0] + mx, q[1] + my]) };
        return;
      }
      if (!Array.isArray(at)) {
        entry[kind] = { ...at, box: [at.box[0] + mx, at.box[1] + my, at.box[2], at.box[3]] };
        return;
      }
      next[0] = at[0] + mx;
      next[1] = at[1] + my;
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
  if (n) parts.push(`${plural(n, "point")}`);
  return parts.join(" · ");
}

// A box of any shape as svg, in the frame's pixels. A capsule's ends are half-circles of its
// narrower side; a polygon is its corners.
function ShapeEl({ value, cls }) {
  if (Array.isArray(value)) {
    return html`<rect class=${"mark-box " + cls} x=${value[0]} y=${value[1]} width=${value[2]} height=${value[3]} />`;
  }
  if (value.points) {
    return html`<polygon class=${"mark-box " + cls} points=${value.points.map((q) => q.join(",")).join(" ")} />`;
  }
  const [x, y, w, h] = value.box;
  if (value.shape === "ellipse") {
    return html`<ellipse class=${"mark-box " + cls} cx=${x + w / 2} cy=${y + h / 2} rx=${w / 2} ry=${h / 2} />`;
  }
  const r = Math.min(w, h) / 2;
  return html`<rect class=${"mark-box " + cls} x=${x} y=${y} width=${w} height=${h} rx=${r} ry=${r} />`;
}

const label = (kind, value) => {
  const shape = shapeOf(value);
  const b = boundsOf(value);
  if (shape === "polygon") return `${kind} · polygon · ${value.points.length} pts`;
  return `${kind}${shape === "rect" ? "" : " " + shape} ${b[2]}×${b[3]}`;
};

// The marks of one frame, drawn over it. The wrap that holds it is the frame at `zoom`, so the
// svg takes the frame's pixels as its coordinates. `draft` is a box still being dragged; `corners`
// the polygon being clicked (with the pointer's `cursor`), `lasso` the loop being drawn, and
// `pending` the shape a lasso became, before it is accepted.
export function AnchorLayer({ entry, draft, draftKind, draftShape = "rect", corners, cursor, lasso, pending, width, height, zoom, selected }) {
  const cross = (at, cls, key) => html`<g class=${"mark-cross " + cls} key=${key}>
    <path d=${`M${at[0]} ${at[1] - 3.5}V${at[1] + 3.5}M${at[0] - 3.5} ${at[1]}H${at[0] + 3.5}`} />
    <circle cx=${at[0]} cy=${at[1]} r="1.6" />
  </g>`;
  const at = (x, y) => `left:${x * zoom}px;top:${y * zoom}px`;
  const handle = (q, i, first = false) => html`<rect key=${i} class=${"mark-handle" + (first ? " first" : "")}
    x=${q[0] - 3.5 / zoom} y=${q[1] - 3.5 / zoom} width=${7 / zoom} height=${7 / zoom} />`;
  const picked = selected === "hurtbox" ? entry.hurtbox : selected === "hitbox" ? entry.hitbox : null;
  const draftValue = draft && withShape(draftShape, draft);
  const path = (list) => list.map((q) => q.join(",")).join(" ");
  const ring = corners && corners.length >= 3;
  return html`<svg class="anchor-layer" viewBox=${`0 0 ${width} ${height}`} preserveAspectRatio="none"
                    aria-label="anchors of this frame">
    ${entry.hurtbox && html`<${ShapeEl} value=${entry.hurtbox} cls=${"hurt" + (selected === "hurtbox" ? " on" : "")} />`}
    ${entry.hitbox && html`<${ShapeEl} value=${entry.hitbox} cls=${"hit" + (selected === "hitbox" ? " on" : "")} />`}
    ${draftValue && html`<${ShapeEl} value=${draftValue} cls=${(draftKind === "hitbox" ? "hit" : "hurt") + " draft"} />`}
    ${picked && picked.points && picked.points.map((q, i) => handle(q, i))}
    ${corners && corners.length > 0 &&
    html`<polyline class=${"mark-box open " + (draftKind === "hitbox" ? "hit" : "hurt")}
        points=${path(cursor ? [...corners, cursor] : corners)} />
      ${corners.map((q, i) => handle(q, i, i === 0 && ring))}
      ${ring && html`<circle class="mark-ring" cx=${corners[0][0]} cy=${corners[0][1]} r=${9 / zoom} />`}`}
    ${lasso && lasso.length > 1 && html`<polyline class="mark-lasso" points=${path(lasso)} />`}
    ${pending && html`<${ShapeEl} value=${pending} cls=${(draftKind === "hitbox" ? "hit" : "hurt") + " draft"} />
      ${pending.points.map((q, i) => handle(q, i))}`}
    ${entry.pivot && cross(entry.pivot, "pivot" + (selected === "pivot" ? " on" : ""), "pivot")}
    ${Object.entries(entry.points || {}).map(([name, at]) => html`<g class=${"mark-point" + (selected === "point:" + name ? " on" : "")} key=${name}>
      <path d=${`M${at[0]} ${at[1] - 3}L${at[0] + 3} ${at[1]}L${at[0]} ${at[1] + 3}L${at[0] - 3} ${at[1]}Z`} />
    </g>`)}
  </svg>
  <div class="anchor-chips">
    ${entry.hurtbox && html`<span class="size-chip ok mark-chip" style=${at(boundsOf(entry.hurtbox)[0], boundsOf(entry.hurtbox)[1])}>${label("hurtbox", entry.hurtbox)}</span>`}
    ${entry.hitbox && html`<span class="size-chip warn mark-chip" style=${at(boundsOf(entry.hitbox)[0], boundsOf(entry.hitbox)[1])}>${label("hitbox", entry.hitbox)}</span>`}
    ${draft && html`<span class="size-chip mark-chip" style=${at(draft[0], draft[1])}>${draft[2]}×${draft[3]}</span>`}
    ${corners && corners.length > 0 && html`<span class="size-chip warn mark-chip" style=${at(corners[0][0], corners[0][1])}>${ring ? "click the ring to close" : `${plural(corners.length, "point")}`}</span>`}
    ${entry.pivot && html`<span class="size-chip mark-chip below" style=${at(entry.pivot[0], entry.pivot[1])}>pivot ${entry.pivot[0]}, ${entry.pivot[1]}</span>`}
    ${Object.entries(entry.points || {}).map(([name, p]) => html`<span key=${name} class="size-chip warn mark-chip side" style=${at(p[0], p[1])}>${name} ${p[0]}, ${p[1]}</span>`)}
  </div>`;
}
