"use strict";

// What each kind of thing on a board is: one entry per kind, holding all that the place (board.js),
// the canvas (canvas.js) and make… (make.js) need to know of it, so that nothing else
// asks what kind a thing is. A new kind is an entry here and a `@kind` cleaner in board.py.
//
// An entry has:
//   label       what the bar calls it
//   container   holds the things whose centre is in its frame, drawn behind them, taken by its
//               title; making from it takes what it holds (a group)
//   named       has a name: a double-click or "name it…" puts the bar's name field on it, and a
//               note's [[name]] can point at it; `namePlaceholder` is that field's
//   writes      has markdown text: a double-click or Enter writes it (a page: opens it); [[name]]
//               can point at it
//   opens       is changed in a sheet of its own: a double-click, Enter or "colours…" opens it (a
//               swatch's colours, swatch.js)
//   draws       is drawn with the pen: a double-click, Enter or "draw into" picks the pen up to
//               draw into it (a drawing, ink.js)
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
//   icon(item)          its icon in the board's list (list.js), drawn in its thumbnail's place
//   line(item)          what the list says under its name (a note's words, a drawing's strokes)
//   thumb(item)         its thumbnail in the list, when it is more than its icon (a picture, a swatch)
//
// `ctx` is the place's: patch(patch, opts), edit(), draw() (the pen, into it), remove(), coloursFrom(), count(id) (what a container holds),
// nameField (the bar's), add(item, {write?}), pick(point) (the picture dialog, for there),
// pictures (the board's), colours(picture) (a picture's colours), boardColours (the swatches').

import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import * as api from "../../lib/api.js";
import { Markdown, countsOf, titleOf } from "../../lib/markdown.js";
import { Segmented } from "../../ui/toggles.js";
import { MenuButton } from "../../ui/menus.js";
import { IconImage, IconNote, IconPage, IconPalette, IconPencil, IconPlus, IconRectDashed } from "../../ui/icons.js";
import { PageCard } from "./page.js";
import { Ink, SIZES } from "./ink.js";
import { ColorBox } from "../../ui/color_box.js";
import { FIRST_COLOUR, MAX_COLOURS, addItems, addTo, swatchWidth } from "./swatch.js";
import { keyOf } from "../../lib/keymap.js";
import { knob } from "../../lib/knobs.js";
import { t, tn, w } from "../../lib/i18n.js";

export const newId = () => Math.random().toString(36).slice(2, 10);

export function pictureUrl(item, thumb = 0) {
  const { kind, ref } = item.source;
  if (kind === "library") return thumb ? api.library.thumbUrl(ref, thumb) : `/library/image/${encodeURIComponent(ref)}`;
  return api.board.pictureUrl(ref);
}

// A new note's or page's size, [w, h], from settings › behaviour.
const sizeOf = (page) => knob("board", page ? "page_size" : "note_size", page ? [520, 420] : [220, 140]);
// A note made a page grows to a page's size; made a note again it keeps its size.
const asPage = (item, on) => {
  const [w, h] = sizeOf(true);
  return { page: on || undefined, ...(on && item.w < w * 0.8 ? { w, h } : {}) };
};

// A sticky is written in place; a page is a card here and is written in its drawer (page.js).
function Note({ item, editing, zoom, onText, onDone, mdOpts }) {
  const ref = useRef(null);
  useEffect(() => { if (editing && ref.current) ref.current.focus(); }, [editing]);
  if (item.page) return html`<${PageCard} item=${item} zoom=${zoom} mdOpts=${mdOpts} />`;
  if (!editing) return html`<div class="bd-note-read" onWheel=${(e) => e.stopPropagation()}><${Markdown} text=${item.text} opts=${mdOpts} /></div>`;
  return html`<textarea ref=${ref} class="bd-note-text" value=${item.text} spellcheck="false"
    aria-label=${t("the note, in markdown")} onInput=${(e) => onText(e.currentTarget.value)}
    onPointerDown=${(e) => e.stopPropagation()} onWheel=${(e) => e.stopPropagation()}
    onKeyDown=${(e) => { e.stopPropagation(); if (e.key === "Escape") onDone(); }} onBlur=${onDone}></textarea>`;
}

function Swatch({ item }) {
  return html`<div class="bd-swatch">
    ${item.colours.length === 0 && html`<span class="hint">${t("no colours yet")}</span>`}
    ${item.colours.map((c, i) => html`<span key=${i} class="bd-colour" style=${`background:${c}`}
      title=${item.names?.[i] ? `${item.names[i]} ${c}` : c}></span>`)}
  </div>`;
}

function Picture({ item, zoom }) {
  return html`<img src=${pictureUrl(item, item.w * zoom > 300 ? 0 : 400)} alt=${item.name || "picture"} draggable="false" />
    ${item.name && html`<span class="bd-caption">${item.name}</span>`}`;
}

// A drawing's colour and width are changed for all its strokes at once; the changes one picker
// drag makes are one step of undo.
let recolouring = { id: null, at: 0 };
const quietly = (id) => {
  const now = Date.now();
  const quiet = recolouring.id === id && now - recolouring.at < 1500;
  recolouring = { id, at: now };
  return { history: !quiet };
};
const widthOf = (it) => {
  const s = it.strokes[0];
  const at = SIZES[s.pen].indexOf(s.size);
  return at >= 0 && it.strokes.every((x) => x.size === SIZES[x.pen][at]) ? at : null;
};

export const KINDS = {
  note: {
    label: w("note"),
    writes: true,
    reads: "notes",
    create: (at, { page = false, text = "", w, h } = {}) => ({ id: newId(), kind: "note", x: Math.round(at.x), y: Math.round(at.y),
      w: w ?? sizeOf(page)[0], h: h ?? sizeOf(page)[1], text, ...(page ? { page: true } : {}) }),
    nameOf: (it) => titleOf(it.text) || (it.page ? t("untitled page") : t("note")),
    icon: (it) => (it.page ? IconPage : IconNote),
    line: (it) => {
      const n = countsOf(it.text || "");
      if (it.page && n.todos > 0) return `${t("page")} · ${t("{done} / {all} to-dos", { done: n.done, all: n.todos })}`;
      return `${it.page ? t("page") : t("note")} · ${tn(n.words, "{n} word", "{n} words")}`;
    },
    Body: Note,
    bar: (it, ctx) => html`
      <${Segmented} label=${t("note or page")} value=${it.page ? "page" : "note"} options=${[["note", t("note")], ["page", t("page")]]}
        onChange=${(v) => ctx.patch(asPage(it, v === "page"))} />
      <button type="button" class="btn tonal small" onClick=${ctx.edit}>${it.page ? t("open") : t("write")} <kbd>${keyOf("board", "write")}</kbd></button>`,
    menu: (it) => [{ id: "page", label: it.page ? t("make it a note") : t("make it a page") }],
    act: (id, it, ctx) => {
      if (id !== "page") return false;
      ctx.patch(asPage(it, !it.page));
      return true;
    },
    adds: [
      { id: "note", label: w("note"), here: w("note here"), icon: IconNote, key: "dbl-click", desc: w("markdown; double-click the board"),
        put: (p, ctx) => ctx.add(KINDS.note.create(p), { write: true }) },
      { id: "page", label: w("page"), here: w("page here"), icon: IconPage, desc: w("a long note: the design doc"),
        put: (p, ctx) => ctx.add(KINDS.note.create(p, { page: true }), { write: true }) },
    ],
  },
  picture: {
    label: w("picture"),
    named: true,
    keepsShape: true,
    reads: "pictures",
    // `at` is its centre; `w` and `h` its frame, already fitted.
    // `file` is the name it came with (fox girl.PNG), kept for the board file whatever it is renamed.
    create: (at, { source, name = "", file, w, h }) => ({ id: newId(), kind: "picture", x: Math.round(at.x - w / 2), y: Math.round(at.y - h / 2),
      w, h, source, name, ...(file ? { file } : {}) }),
    nameOf: (it) => it.name || t("picture"),
    icon: () => IconImage,
    line: () => t("picture"),
    thumb: (it) => html`<img class="layer-thumb fill" src=${pictureUrl(it, 200)} alt="" draggable="false" />`,
    Body: Picture,
    bar: (it, ctx) => html`<span class="hint">${t("picture")}</span>${ctx.nameField}
      <button type="button" class="btn tonal small" onClick=${ctx.coloursFrom}>${t("its colours")}</button>`,
    menu: () => [{ id: "colours", label: t("its colours, as a swatch") }],
    act: (id, it, ctx) => {
      if (id !== "colours") return false;
      ctx.coloursFrom();
      return true;
    },
    adds: [
      { id: "pictures", label: w("pictures…"), here: w("pictures here…"), icon: IconImage, desc: w("renders, assets or a file; or drop or paste them"),
        put: (p, ctx) => ctx.pick(p) },
    ],
  },
  swatch: {
    label: w("colours"),
    reads: "colours",
    create: (at, { colours = [] } = {}) => ({ id: newId(), kind: "swatch", x: Math.round(at.x), y: Math.round(at.y),
      w: swatchWidth(colours.length), h: 46, colours }),
    nameOf: (it) => tn(it.colours?.length || 0, "{n} colour", "{n} colours"),
    icon: () => IconPalette,
    // Its colours' names, else its first hexes.
    line: (it) => (it.names || []).filter(Boolean).join(", ") || (it.colours || []).slice(0, 3).join(" "),
    // Its colours side by side, as on the board: colours that are data.
    thumb: (it) => html`<span class="layer-thumb bd-list-swatch">${(it.colours || []).slice(0, 6).map((c) => html`<i style=${`background:${c}`}></i>`)}</span>`,
    Body: Swatch,
    opens: true,
    bar: (it, ctx) => html`<span class="hint">${tn(it.colours.length, "{n} colour", "{n} colours")}</span>
      <button type="button" class="btn tonal small" onClick=${ctx.edit}>${t("colours…")} <kbd>${keyOf("board", "write")}</kbd></button>
      <${MenuButton} label=${t("add a colour")} title=${t("add a colour")} icon=${html`<${IconPlus} size="md" />`}
        disabled=${it.colours.length >= MAX_COLOURS} items=${addItems(it, ctx.pictures)}
        onPick=${(id) => addTo(id, it, { pictures: ctx.pictures, coloursOf: ctx.colours, patch: ctx.patch })
          .then((at) => { if (at >= 0) ctx.edit(); })} />`,
    adds: [
      { id: "swatch", label: w("colours"), here: w("colours here"), icon: IconPalette, desc: w("a swatch of colours"),
        put: (p, ctx) => ctx.add(KINDS.swatch.create(p, { colours: [FIRST_COLOUR] })) },
    ],
  },
  ink: {
    label: w("drawing"),
    draws: true,
    keepsShape: true,
    nameOf: () => t("drawing"),
    icon: () => IconPencil,
    line: (it) => `${t("drawing")} · ${tn(it.strokes?.length || 0, "{n} stroke", "{n} strokes")}`,
    Body: Ink,
    bar: (it, ctx) => html`<span class="hint">${t("drawing")} · ${tn(it.strokes.length, "{n} stroke", "{n} strokes")}</span>
      <button type="button" class="btn tonal small" onClick=${ctx.draw}>${t("draw into")} <kbd>${keyOf("board", "write")}</kbd></button>
      <${ColorBox} label=${t("the colour of all its strokes")} value=${it.strokes.find((s) => s.pen !== "highlighter")?.colour || it.strokes[0].colour}
        palette=${() => ctx.boardColours} paletteLabel=${t("on this board")}
        onInput=${(e) => { const colour = e.currentTarget.value.toLowerCase();
          ctx.patch({ strokes: it.strokes.map((s) => ({ ...s, colour })) }, quietly(it.id)); }} />
      <${Segmented} label=${t("width")} value=${widthOf(it)}
        options=${[[0, t("thin")], [1, t("medium")], [2, t("thick")]].map(([value, title], i) => ({ value, title,
          label: html`<span class="bd-pen-dot" style=${`width:${4 + i * 4}px;height:${4 + i * 4}px`}></span>` }))}
        onChange=${(at) => ctx.patch({ strokes: it.strokes.map((s) => ({ ...s, size: SIZES[s.pen][at] })) })} />
      <button type="button" class="btn text small danger" onClick=${ctx.remove}>${t("remove")}</button>`,
    menu: () => [{ id: "draw", label: t("draw into") }],
    act: (id, it, ctx) => {
      if (id !== "draw") return false;
      ctx.draw();
      return true;
    },
    adds: [
      { id: "draw", label: w("draw"), here: w("draw here"), icon: IconPencil, desc: w("a pen, a marker or a highlighter, with the mouse or a touchpad"),
        put: (p, ctx) => ctx.draw() },
    ],
  },
  group: {
    label: w("group"),
    container: true,
    named: true,
    namePlaceholder: w("name the group"),
    // `at` is the frame of what it holds; the title sits above it.
    create: (at) => ({ id: newId(), kind: "group", x: at.x - 24, y: at.y - 44, w: at.w + 48, h: at.h + 68, name: "" }),
    nameOf: (it) => it.name || t("group"),
    icon: () => IconRectDashed,
    line: () => t("group"),
    bar: (it, ctx) => html`<span class="hint">${t("group")} · ${tn(ctx.count(it.id), "{n} thing", "{n} things")}</span>${ctx.nameField}`,
  },
};

// A thing's entry; a kind the page does not know (a newer server's) is drawn as a bare frame.
const UNKNOWN = { label: w("thing"), nameOf: (it) => it.kind, icon: () => IconRectDashed, line: (it) => it.kind };
export const kindFor = (item) => KINDS[item?.kind] || UNKNOWN;

export const isContainer = (item) => !!kindFor(item).container;

// What an item is called in a list or a relation.
export const nameOf = (item) => (item ? kindFor(item).nameOf(item) : "?");

// What make… reads of each, by what it is: "pictures", "notes" or "colours".
export const reading = (items, what) => items.filter((it) => kindFor(it).reads === what);

// Every kind's add entries, in the order of KINDS.
export const ADDS = Object.values(KINDS).flatMap((k) => k.adds || []);
