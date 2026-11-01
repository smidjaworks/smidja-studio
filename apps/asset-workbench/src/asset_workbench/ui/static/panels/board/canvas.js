"use strict";

// The board drawn: an endless plane, panned and zoomed (`view`: {x, y, zoom}, the screen point of
// the board's origin and its scale), groups behind, then pictures, notes and swatches in the
// document's order, and the relations as lines with their names on them (and, while one is
// selected, its markdown note under its name). All the pointer's work
// is here: a press on a thing selects it (shift adds) and drags the selection with the members of
// a selected group; a group is taken by its title; a press on the plane draws a box that selects
// what it touches; space, or the middle button, pans; the wheel zooms at the pointer. A selected
// thing has a handle at its corner to resize it and a dot on its right to draw a relation from it
// to whatever it is let go over.
//
// What is drawn in a thing's frame, and what a double-click on it does, is its kind's
// (kinds.js: Body, writes, named, keepsShape); a container (a group) is drawn here, behind.
//
// While the pen is held (`pen`, ink.js) a press anywhere draws instead: a stroke goes to
// `onStroke(points, pressure)` when let go (shift: a straight line), and the eraser calls
// `onErase(point, reach, cut, first)` as it goes (alt: cut). Space and the middle button still pan,
// the wheel still zooms; nothing is selected, moved, opened or has a menu.
//
// The place (board.js) holds the document and hears every change: `onBegin()` before a drag or a
// stroke changes anything (for undo), `onItems(map)` with the frames that moved, `onDone()` when
// let go.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useKeymap } from "../../lib/keymap.js";
import { clamp } from "../../lib/format.js";
import { Markdown } from "../../lib/markdown.js";
import { IconNote } from "../../ui/icons.js";
import { edgeLine, inside, membersOf, overlaps } from "./model.js";
import { isContainer, kindFor } from "./kinds.js";
import { SIZES, Stroke, thin } from "./ink.js";
import { t, tw, w } from "../../lib/i18n.js";

export const ZOOM_MIN = 0.1;
export const ZOOM_MAX = 4;

const MADE_TITLE = { character: w("open the character in the catalog"), asset: w("open the asset in the catalog"), background: w("open the background in the catalog"), prompts: w("open the prompts in generate"), palette: w("open generate, where the palette is on") };

// `ticking`: things are picked rather than worked on (the sentence dialog's pick on the board): a
// click ticks or unticks one, a box adds what it touches, and nothing moves, opens or relates.
export function BoardCanvas({ doc, view, onView, selection, selEdge, hover = null, onSelect, editing, onEdit, onNoteText, mdFor,
  onBegin, onItems, onDone, onRelate, onMenu, onAddNote, onRename, onEdgeLabel, onMade, noteEdit, onNoteEdit, onEdgeNote,
  ticking = false, pen = null, onStroke, onErase, onDraw }) {
  const stage = useRef(null);
  const drag = useRef(null);
  const [box, setBox] = useState(null);
  const [ghost, setGhost] = useState(null);
  // The stroke being drawn, in board units, until it is let go.
  const [wet, setWet] = useState(null);
  const [space, setSpace] = useState(false);
  const live = useRef({ view, onView });
  live.current = { view, onView };

  // The wheel zooms at the pointer; it has to be a listener of its own to stop the page scrolling.
  useEffect(() => {
    const el = stage.current;
    const wheel = (e) => {
      e.preventDefault();
      const { view: v, onView: set } = live.current;
      const r = el.getBoundingClientRect();
      const px = e.clientX - r.left;
      const py = e.clientY - r.top;
      const zoom = clamp(v.zoom * Math.exp(-e.deltaY * 0.0015), ZOOM_MIN, ZOOM_MAX);
      set({ zoom, x: px - ((px - v.x) * zoom) / v.zoom, y: py - ((py - v.y) * zoom) / v.zoom });
    };
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, []);
  // Space held pans, as in a paint program (the board scope's `pan`, fixed).
  useKeymap("board", {
    pan: (e) => {
      e.preventDefault();
      if (!space) setSpace(true);
    },
  }, { onUp: (e, key, id) => id === "pan" && setSpace(false) });

  const point = (e) => {
    const r = stage.current.getBoundingClientRect();
    return { x: (e.clientX - r.left - view.x) / view.zoom, y: (e.clientY - r.top - view.y) / view.zoom };
  };
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  // What is under a point: a thing other than a container first, then the smallest container.
  const hit = (p, except) => {
    const things = doc.items.filter((it) => !isContainer(it) && it.id !== except && inside(p, it));
    if (things.length) return things[things.length - 1];
    const groups = doc.items.filter((it) => isContainer(it) && it.id !== except && inside(p, it));
    groups.sort((a, b) => a.w * a.h - b.w * b.h);
    return groups[0] || null;
  };

  const capture = (e) => stage.current.setPointerCapture(e.pointerId);

  const pressPlane = (e) => {
    if (e.button === 2) return;
    capture(e);
    if (space || e.button === 1) {
      drag.current = { mode: "pan", sx: e.clientX, sy: e.clientY, vx: view.x, vy: view.y };
      return;
    }
    const p = point(e);
    if (pen?.tool === "eraser") {
      drag.current = { mode: "erase", last: p };
      onErase(p, 8 / view.zoom, e.altKey, true);
      return;
    }
    if (pen) {
      drag.current = { mode: "ink", points: [p.x, p.y], pressure: e.pointerType === "pen" ? [e.pressure] : null };
      setWet({ pen: pen.tool, colour: pen.colour, size: SIZES[pen.tool][pen.size], points: [p.x, p.y] });
      return;
    }
    const adding = e.shiftKey || ticking;
    drag.current = { mode: "box", p, add: adding, before: adding ? selection : new Set() };
    if (!adding) onSelect(new Set(), null);
    setBox({ x: p.x, y: p.y, w: 0, h: 0 });
  };

  const pressItem = (item) => (e) => {
    if (e.button === 2 || editing === item.id) return;
    e.stopPropagation();
    if (space || e.button === 1 || pen) { pressPlane(e); return; }
    capture(e);
    let chosen = selection;
    if (e.shiftKey || ticking) {
      chosen = new Set(selection);
      if (chosen.has(item.id)) chosen.delete(item.id); else chosen.add(item.id);
    } else if (!selection.has(item.id)) {
      chosen = new Set([item.id]);
    }
    onSelect(chosen, null);
    if (ticking) return;
    const moving = new Set(chosen);
    for (const id of chosen) if (isContainer(byId.get(id))) for (const m of membersOf(doc.items, id)) moving.add(m.id);
    drag.current = { mode: "move", p: point(e), from: [...moving].map((id) => byId.get(id)).filter(Boolean).map((it) => ({ id: it.id, x: it.x, y: it.y })), moved: false };
  };

  const pressResize = (item) => (e) => {
    e.stopPropagation();
    if (ticking) return;
    capture(e);
    drag.current = { mode: "resize", p: point(e), item: { ...item }, moved: false };
  };

  const pressRelate = (item) => (e) => {
    e.stopPropagation();
    if (ticking) return;
    capture(e);
    drag.current = { mode: "relate", from: item.id };
    setGhost({ from: item, to: point(e) });
  };

  const move = (e) => {
    const d = drag.current;
    if (!d) return;
    if (d.mode === "pan") {
      onView({ ...view, x: d.vx + e.clientX - d.sx, y: d.vy + e.clientY - d.sy });
      return;
    }
    const p = point(e);
    if (d.mode === "ink") {
      const steps = e.getCoalescedEvents?.() || [];
      for (const c of steps.length ? steps : [e]) {
        const q = point(c);
        const n = d.points.length;
        if (Math.hypot(q.x - d.points[n - 2], q.y - d.points[n - 1]) * view.zoom < 1) continue;
        d.points.push(q.x, q.y);
        if (d.pressure) d.pressure.push(c.pressure);
      }
      // Shift draws a straight line from where it started.
      d.straight = e.shiftKey;
      const shown = d.straight ? [d.points[0], d.points[1], p.x, p.y] : d.points.slice();
      setWet((w) => w && { ...w, points: shown });
      return;
    }
    if (d.mode === "erase") {
      // Along the way from the last point, so a quick swipe misses nothing.
      const r = 8 / view.zoom;
      const steps = Math.max(1, Math.ceil(Math.hypot(p.x - d.last.x, p.y - d.last.y) / r));
      for (let i = 1; i <= steps; i++) {
        onErase({ x: d.last.x + ((p.x - d.last.x) * i) / steps, y: d.last.y + ((p.y - d.last.y) * i) / steps }, r, e.altKey, false);
      }
      d.last = p;
      return;
    }
    if (d.mode === "box") {
      const b = { x: Math.min(d.p.x, p.x), y: Math.min(d.p.y, p.y), w: Math.abs(p.x - d.p.x), h: Math.abs(p.y - d.p.y) };
      setBox(b);
      const touched = doc.items.filter((it) => (isContainer(it) ? inside({ x: it.x, y: it.y }, b) && inside({ x: it.x + it.w, y: it.y + it.h }, b) : overlaps(it, b)));
      onSelect(new Set([...d.before, ...touched.map((it) => it.id)]), null);
      return;
    }
    if (d.mode === "relate") { setGhost((g) => g && { ...g, to: p }); return; }
    const dx = p.x - d.p.x;
    const dy = p.y - d.p.y;
    if (!d.moved && Math.abs(dx) + Math.abs(dy) < 3 / view.zoom) return;
    if (!d.moved) onBegin();
    d.moved = true;
    if (d.mode === "move") {
      onItems(Object.fromEntries(d.from.map((f) => [f.id, { x: Math.round(f.x + dx), y: Math.round(f.y + dy) }])));
    } else if (d.mode === "resize") {
      const it = d.item;
      let w = Math.max(24, it.w + dx);
      let h = Math.max(24, it.h + dy);
      if (kindFor(it).keepsShape && !e.shiftKey) h = Math.max(24, (w * it.h) / it.w);
      onItems({ [it.id]: { w: Math.round(w), h: Math.round(h) } });
    }
  };

  const up = (e) => {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (d.mode === "ink") {
      setWet(null);
      const p = point(e);
      const raw = d.straight ? [d.points[0], d.points[1], p.x, p.y] : d.points;
      const pressure = d.straight ? null : d.pressure;
      // Pressure is kept only when it moved (a pen tablet's); thinned strokes keep none of it.
      const varies = pressure && pressure.some((v) => Math.abs(v - pressure[0]) > 0.05);
      onStroke(varies ? raw.map((v) => Math.round(v * 10) / 10) : thin(raw, 0.6 / view.zoom),
        varies ? pressure.map((v) => Math.round(v * 100) / 100) : null);
      return;
    }
    if (d.mode === "erase") return;
    if (d.mode === "box") setBox(null);
    if (d.mode === "relate") {
      setGhost(null);
      const target = hit(point(e), d.from);
      if (target) onRelate(d.from, target.id);
    }
    if ((d.mode === "move" || d.mode === "resize") && d.moved) onDone(d.mode);
  };

  const menu = (kind, id) => (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (ticking || pen) return;
    if (kind === "item" && !selection.has(id)) onSelect(new Set([id]), null);
    if (kind === "edge") onSelect(new Set(), id);
    onMenu({ kind, id, point: point(e), at: { x: e.clientX, y: e.clientY } });
  };

  // A double-click: the stage captured the pointer at the press, so the browser aims the click at
  // the stage whatever was under it; what was under it is looked up by where it happened. A thing
  // is written (a page: opened) or named, a group's title or a relation's name chip named, and the
  // plane (or a group's frame) gets a note.
  const dblClick = (e) => {
    if (ticking || pen) return;
    const under = document.elementFromPoint(e.clientX, e.clientY);
    const item = under?.closest(".bd-item");
    if (item) {
      const kind = kindFor(byId.get(item.dataset.id));
      if (kind.draws) onDraw(item.dataset.id);
      else if (kind.writes || kind.opens) onEdit(item.dataset.id);
      else if (kind.named) onRename(item.dataset.id);
      return;
    }
    const title = under?.closest(".bd-group-title");
    if (title) { onRename(title.closest(".bd-group").dataset.id); return; }
    const label = under?.closest(".bd-edge-label");
    if (label) { onEdgeLabel(label.dataset.id); return; }
    if (under === stage.current || under?.classList.contains("bd-group")) onAddNote(point(e));
  };

  const one = selection.size === 1 ? byId.get([...selection][0]) : null;
  const groups = doc.items.filter(isContainer);
  const things = doc.items.filter((it) => !isContainer(it));
  const frame = (it) => `left:${it.x}px;top:${it.y}px;width:${it.w}px;height:${it.h}px`;
  // What a thing was made into (make.js), each a link to it.
  const chips = (it) => (it.made || []).length > 0 && html`<span class="bd-made" onPointerDown=${(e) => e.stopPropagation()}>
    ${it.made.map((m, i) => html`<button type="button" key=${i} class="chip ok" title=${tw(MADE_TITLE[m.kind])}
      onClick=${() => onMade(it, m)}>→ ${m.label}</button>`)}</span>`;

  return html`<div ref=${stage} class=${"bd-stage" + (space ? " panning" : "") + (ticking ? " ticking" : "") + (pen ? " drawing " + pen.tool : "")} tabindex="-1"
    style=${`background-position:${view.x}px ${view.y}px;background-size:${24 * view.zoom}px ${24 * view.zoom}px`}
    onPointerDown=${pressPlane} onPointerMove=${move} onPointerUp=${up} onPointerCancel=${up}
    onDblClick=${dblClick} onContextMenu=${menu("board", null)}>
    <div class="bd-world" style=${`transform:translate(${view.x}px, ${view.y}px) scale(${view.zoom})`}>
      ${groups.map((g) => html`<div key=${g.id} data-id=${g.id} class=${"bd-group" + (selection.has(g.id) ? " on" : "") + (hover === g.id ? " hover" : "")} style=${frame(g)}
        onContextMenu=${menu("item", g.id)}>
        <button type="button" class="bd-group-title" onPointerDown=${pressItem(g)}
          title=${t("drag to move the group and what is in it")}>${g.name || t("group")}</button>
        ${chips(g)}
      </div>`)}
      <svg class="bd-edges" aria-hidden="true">
        <defs><marker id="bd-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">
          <path d="M0 0L10 5L0 10z" /></marker></defs>
        ${doc.edges.map((ed) => {
          const a = byId.get(ed.from);
          const b = byId.get(ed.to);
          if (!a || !b) return null;
          const l = edgeLine(a, b);
          return html`<g key=${ed.id} class=${"bd-edge" + (ed.loose ? " loose" : "") + (selEdge === ed.id ? " on" : "")}>
            <line x1=${l.x1} y1=${l.y1} x2=${l.x2} y2=${l.y2} class="bd-edge-hit"
              onPointerDown=${(e) => { e.stopPropagation(); onSelect(new Set(), ed.id); }} onContextMenu=${menu("edge", ed.id)} />
            <line x1=${l.x1} y1=${l.y1} x2=${l.x2} y2=${l.y2} marker-end=${ed.loose ? null : "url(#bd-arrow)"} />
          </g>`;
        })}
        ${ghost && html`<line class="bd-ghost" x1=${ghost.from.x + ghost.from.w} y1=${ghost.from.y + ghost.from.h / 2} x2=${ghost.to.x} y2=${ghost.to.y} />`}
      </svg>
      ${doc.edges.map((ed) => {
        const a = byId.get(ed.from);
        const b = byId.get(ed.to);
        const writing = noteEdit === ed.id;
        if (!a || !b || !(ed.label || ed.note || writing)) return null;
        const l = edgeLine(a, b);
        return html`<button type="button" key=${"l" + ed.id} data-id=${ed.id} class=${"bd-edge-label" + (ed.loose ? " loose" : "") + (selEdge === ed.id ? " on" : "")}
          style=${`left:${l.mx}px;top:${l.my}px`} onPointerDown=${(e) => { e.stopPropagation(); onSelect(new Set(), ed.id); }}
          title=${ed.note ? t("this relation has a note; select it to read it") : null} onContextMenu=${menu("edge", ed.id)}>
          ${ed.note && html`<${IconNote} size="xs" />`}${ed.label || (ed.note || writing ? "note" : "")}</button>`;
      })}
      ${doc.edges.map((ed) => {
        // A relation's note, under its chip while it is selected: read, or written after a click.
        const writing = noteEdit === ed.id;
        if (selEdge !== ed.id || !(ed.note || writing)) return null;
        const a = byId.get(ed.from);
        const b = byId.get(ed.to);
        if (!a || !b) return null;
        const l = edgeLine(a, b);
        return html`<div key=${"n" + ed.id} class=${"bd-edge-note" + (writing ? " editing" : "")} style=${`left:${l.mx}px;top:${l.my + 16}px`}
          onPointerDown=${(e) => e.stopPropagation()} onWheel=${(e) => e.stopPropagation()} onContextMenu=${menu("edge", ed.id)}>
          ${writing
            ? html`<${EdgeNoteText} value=${ed.note || ""} onText=${(text) => onEdgeNote(ed.id, text)} onDone=${() => onNoteEdit(null)} />`
            : html`<div class="bd-edge-note-read" title="click to write" onClick=${() => onNoteEdit(ed.id)}><${Markdown} text=${ed.note} /></div>`}
        </div>`;
      })}
      ${things.map((it) => {
        const kind = kindFor(it);
        return html`<div key=${it.id} data-id=${it.id}
          class=${"bd-item bd-" + it.kind + (it.page ? " page" : "") + (selection.has(it.id) ? " on" : "") + (hover === it.id ? " hover" : "") + (editing === it.id ? " editing" : "")}
          style=${frame(it)} onPointerDown=${pressItem(it)} onContextMenu=${menu("item", it.id)}>
          ${kind.Body && html`<${kind.Body} item=${it} zoom=${view.zoom} editing=${editing === it.id} mdOpts=${kind.writes ? mdFor(it) : null}
            onText=${(text) => onNoteText(it.id, text)} onDone=${() => onEdit(null)} />`}
          ${chips(it)}
        </div>`;
      })}
      ${wet && html`<svg class="bd-wet" aria-hidden="true"><${Stroke} s=${wet} /></svg>`}
      ${one && editing !== one.id && !pen && html`
        <span class="bd-resize" style=${`left:${one.x + one.w}px;top:${one.y + one.h}px;--z:${1 / view.zoom}`}
          title=${t("drag to resize (shift: free)")} onPointerDown=${pressResize(one)}></span>
        <span class="bd-relate" style=${`left:${one.x + one.w}px;top:${one.y + one.h / 2}px;--z:${1 / view.zoom}`}
          title=${t("drag to another thing to relate them")} onPointerDown=${pressRelate(one)}></span>`}
      ${box && html`<div class="bd-box" style=${frame(box)}></div>`}
    </div>
  </div>`;
}

// The whole board small, in a corner: what is where, and the part shown; a press moves there.
export function Minimap({ doc, view, size, onView }) {
  const all = doc.items;
  if (!all.length || !size.w) return null;
  const shown = { x: -view.x / view.zoom, y: -view.y / view.zoom, w: size.w / view.zoom, h: size.h / view.zoom };
  const xs = all.flatMap((i) => [i.x, i.x + i.w]).concat([shown.x, shown.x + shown.w]);
  const ys = all.flatMap((i) => [i.y, i.y + i.h]).concat([shown.y, shown.y + shown.h]);
  const x0 = Math.min(...xs);
  const y0 = Math.min(...ys);
  const W = 180;
  const H = 110;
  const s = Math.min(W / (Math.max(...xs) - x0 || 1), H / (Math.max(...ys) - y0 || 1));
  const at = (r) => `left:${(r.x - x0) * s}px;top:${(r.y - y0) * s}px;width:${Math.max(2, r.w * s)}px;height:${Math.max(2, r.h * s)}px`;
  const go = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const bx = (e.clientX - r.left) / s + x0;
    const by = (e.clientY - r.top) / s + y0;
    onView({ ...view, x: size.w / 2 - bx * view.zoom, y: size.h / 2 - by * view.zoom });
  };
  return html`<div class="bd-minimap" style=${`width:${W}px;height:${H}px`} aria-label=${t("the whole board")}
    onPointerDown=${(e) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); go(e); }}
    onPointerMove=${(e) => e.buttons & 1 && go(e)}>
    ${all.map((i) => html`<span key=${i.id} class=${"bd-mini-" + i.kind} style=${at(i)}></span>`)}
    <span class="bd-mini-view" style=${at(shown)}></span>
  </div>`;
}

// A relation's note being written: focused at once; Escape or leaving it stops.
function EdgeNoteText({ value, onText, onDone }) {
  const ref = useRef(null);
  useEffect(() => { ref.current?.focus(); }, []);
  return html`<textarea ref=${ref} class="bd-edge-note-text" value=${value} spellcheck="false" maxLength=${4000}
    aria-label=${t("the relation's note, in markdown")} placeholder=${t("why the two are related…")}
    onInput=${(e) => onText(e.currentTarget.value)}
    onKeyDown=${(e) => { e.stopPropagation(); if (e.key === "Escape") onDone(); }} onBlur=${onDone}></textarea>`;
}
