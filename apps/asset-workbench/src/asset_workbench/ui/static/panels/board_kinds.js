"use strict";

// What each kind of thing on a board is: one entry per kind, holding all that the place (board.js),
// the canvas (board_canvas.js) and make… (board_make.js) need to know of it, so that nothing else
// asks what kind a thing is. A new kind is an entry here and a `@kind` cleaner in board.py.
//
// An entry has:
//   label       what the bar calls it
//   container   holds the things whose centre is in its frame, drawn behind them, taken by its
//               title; making from it takes what it holds (a group)
//   named       has a name: a double-click or "name it…" puts the bar's name field on it, and a
//               note's [[name]] can point at it; `namePlaceholder` is that field's
//   writes      has markdown text: a double-click or Enter writes it; [[name]] can point at it
//   keepsShape  a resize keeps its shape unless shift is held
//   reads       what make… reads of it: "pictures" (its `source`), "notes" (its `text`) or
//               "colours" (its `colours`)
//   create(at, fields)  a new one: `at` the board point it goes at (a picture's centre; for a
//                       container, the frame of what it is to hold)
//   nameOf(item)        what it is called in a list, a relation or a [[link]]
//   Body                what is drawn in its frame: {item, zoom, editing, mdOpts, onText, onDone}
//   bar(item, ctx)      the bar's controls while it alone is selected
//   menu(item)          the entries of its own in its right-click menu; act(id, item, ctx) does one
//   adds                its entries in the board's dock, the empty board and the board's menu:
//                       {id, label, here, icon, key?, desc, put(point, ctx)}
//
// `ctx` is the place's: patch(patch), edit(), coloursFrom(), count(id) (what a container holds),
// nameField (the bar's), add(item, {write?}), pick(point) (the picture dialog, for there).

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { plural } from "../lib/format.js";
import { Markdown, titleOf } from "../lib/markdown.js";
import { ColorBox, Segmented } from "../ui/components.js";
import { IconImage, IconNote, IconPage, IconPalette, IconPlus } from "../ui/icons.js";

export const newId = () => Math.random().toString(36).slice(2, 10);

export function pictureUrl(item, thumb = 0) {
  const { kind, ref } = item.source;
  if (kind === "library") return thumb ? api.library.thumbUrl(ref, thumb) : `/library/image/${encodeURIComponent(ref)}`;
  return api.board.pictureUrl(ref);
}

const MAX_COLOURS = 16;
const FIRST_COLOUR = "#f08a4b";
// A swatch is as wide as its colours.
const swatchWidth = (n) => Math.max(120, n * 30 + 16);
// A note made a page grows to a page's size; made a note again it keeps its size.
const asPage = (item, on) => ({ page: on || undefined, ...(on && item.w < 420 ? { w: 520, h: 420 } : {}) });

function Note({ item, editing, zoom, onText, onDone, mdOpts }) {
  const ref = useRef(null);
  useEffect(() => { if (editing && ref.current) ref.current.focus(); }, [editing]);
  if (item.page && !editing && zoom < 0.45) {
    return html`<div class="bd-page-small"><span>${titleOf(item.text) || "page"}</span></div>`;
  }
  const area = editing && html`<textarea ref=${ref} class="bd-note-text" value=${item.text} spellcheck="false"
    aria-label="the note, in markdown" onInput=${(e) => onText(e.currentTarget.value)}
    onPointerDown=${(e) => e.stopPropagation()} onWheel=${(e) => e.stopPropagation()}
    onKeyDown=${(e) => { e.stopPropagation(); if (e.key === "Escape") onDone(); }} onBlur=${onDone}></textarea>`;
  if (item.page) {
    return html`<div class="bd-page">
      <div class="bd-page-head"><span class="bd-page-title">${titleOf(item.text) || "page"}</span><span class="hint">page</span></div>
      <div class=${"bd-page-body" + (editing ? " split" : "")} onWheel=${(e) => e.stopPropagation()}>
        ${area}
        <div class="bd-page-read"><${Markdown} text=${item.text} opts=${mdOpts} /></div>
      </div>
    </div>`;
  }
  return editing ? area : html`<div class="bd-note-read" onWheel=${(e) => e.stopPropagation()}><${Markdown} text=${item.text} opts=${mdOpts} /></div>`;
}

function Swatch({ item }) {
  return html`<div class="bd-swatch">
    ${item.colours.length === 0 && html`<span class="hint">no colours yet</span>`}
    ${item.colours.map((c, i) => html`<span key=${i} class="bd-colour" style=${`background:${c}`} title=${c}></span>`)}
  </div>`;
}

function Picture({ item, zoom }) {
  return html`<img src=${pictureUrl(item, item.w * zoom > 300 ? 0 : 400)} alt=${item.name || "picture"} draggable="false" />
    ${item.name && html`<span class="bd-caption">${item.name}</span>`}`;
}

export const KINDS = {
  note: {
    label: "note",
    writes: true,
    reads: "notes",
    create: (at, { page = false, text = "", w, h } = {}) => ({ id: newId(), kind: "note", x: Math.round(at.x), y: Math.round(at.y),
      w: w ?? (page ? 520 : 220), h: h ?? (page ? 420 : 140), text, ...(page ? { page: true } : {}) }),
    nameOf: (it) => titleOf(it.text) || "note",
    Body: Note,
    bar: (it, ctx) => html`
      <${Segmented} label="note or page" value=${it.page ? "page" : "note"} options=${[["note", "note"], ["page", "page"]]}
        onChange=${(v) => ctx.patch(asPage(it, v === "page"))} />
      <button type="button" class="btn tonal small" onClick=${ctx.edit}>write <kbd>enter</kbd></button>`,
    menu: (it) => [{ id: "page", label: it.page ? "make it a note" : "make it a page" }],
    act: (id, it, ctx) => {
      if (id !== "page") return false;
      ctx.patch(asPage(it, !it.page));
      return true;
    },
    adds: [
      { id: "note", label: "note", here: "note here", icon: IconNote, key: "dbl-click", desc: "markdown; double-click the board",
        put: (p, ctx) => ctx.add(KINDS.note.create(p), { write: true }) },
      { id: "page", label: "page", here: "page here", icon: IconPage, desc: "a long note: the design doc",
        put: (p, ctx) => ctx.add(KINDS.note.create(p, { page: true }), { write: true }) },
    ],
  },
  picture: {
    label: "picture",
    named: true,
    keepsShape: true,
    reads: "pictures",
    // `at` is its centre; `w` and `h` its frame, already fitted.
    create: (at, { source, name = "", w, h }) => ({ id: newId(), kind: "picture", x: Math.round(at.x - w / 2), y: Math.round(at.y - h / 2),
      w, h, source, name }),
    nameOf: (it) => it.name || "picture",
    Body: Picture,
    bar: (it, ctx) => html`<span class="hint">picture</span>${ctx.nameField}
      <button type="button" class="btn tonal small" onClick=${ctx.coloursFrom}>its colours</button>`,
    menu: () => [{ id: "colours", label: "its colours, as a swatch" }],
    act: (id, it, ctx) => {
      if (id !== "colours") return false;
      ctx.coloursFrom();
      return true;
    },
    adds: [
      { id: "pictures", label: "pictures…", here: "pictures here…", icon: IconImage, desc: "renders, the library or a file; or drop or paste them",
        put: (p, ctx) => ctx.pick(p) },
    ],
  },
  swatch: {
    label: "colours",
    reads: "colours",
    create: (at, { colours = [] } = {}) => ({ id: newId(), kind: "swatch", x: Math.round(at.x), y: Math.round(at.y),
      w: swatchWidth(colours.length), h: 46, colours }),
    nameOf: (it) => `${it.colours?.length || 0} colours`,
    Body: Swatch,
    bar: (it, ctx) => html`<span class="hint">colours</span>
      ${it.colours.map((c, i) => html`<${ColorBox} key=${i} label=${`colour ${i + 1}`} value=${c}
        onInput=${(e) => ctx.patch({ colours: it.colours.map((x, j) => (j === i ? e.currentTarget.value : x)) })} />`)}
      <button type="button" class="icon-btn" title="add a colour" aria-label="add a colour" disabled=${it.colours.length >= MAX_COLOURS}
        onClick=${() => ctx.patch({ colours: [...it.colours, it.colours[it.colours.length - 1] || FIRST_COLOUR], w: Math.max(it.w, swatchWidth(it.colours.length + 1)) })}>
        <${IconPlus} size="md" /></button>
      ${it.colours.length > 0 && html`<button type="button" class="btn text small" onClick=${() => ctx.patch({ colours: it.colours.slice(0, -1) })}>take the last off</button>`}`,
    adds: [
      { id: "swatch", label: "colours", here: "colours here", icon: IconPalette, desc: "a swatch of colours",
        put: (p, ctx) => ctx.add(KINDS.swatch.create(p, { colours: [FIRST_COLOUR] })) },
    ],
  },
  group: {
    label: "group",
    container: true,
    named: true,
    namePlaceholder: "name the group",
    // `at` is the frame of what it holds; the title sits above it.
    create: (at) => ({ id: newId(), kind: "group", x: at.x - 24, y: at.y - 44, w: at.w + 48, h: at.h + 68, name: "" }),
    nameOf: (it) => it.name || "group",
    bar: (it, ctx) => html`<span class="hint">group · ${plural(ctx.count(it.id), "thing")}</span>${ctx.nameField}`,
  },
};

// A thing's entry; a kind the page does not know (a newer server's) is drawn as a bare frame.
const UNKNOWN = { label: "thing", nameOf: (it) => it.kind };
export const kindFor = (item) => KINDS[item?.kind] || UNKNOWN;

export const isContainer = (item) => !!kindFor(item).container;

// What an item is called in a list or a relation.
export const nameOf = (item) => (item ? kindFor(item).nameOf(item) : "?");

// What make… reads of each, by what it is: "pictures", "notes" or "colours".
export const reading = (items, what) => items.filter((it) => kindFor(it).reads === what);

// Every kind's add entries, in the order of KINDS.
export const ADDS = Object.values(KINDS).flatMap((k) => k.adds || []);
