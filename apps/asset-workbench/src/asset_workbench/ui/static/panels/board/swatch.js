"use strict";

// A swatch's colours (board palette canvas 2026-10-27: C as a sheet + D3). A double-click, Enter or
// the bar's "colours…" opens them in a sheet over the board's foot, as a page opens: a row per
// colour (a grip to drag it by, its colour and picker, its hex, a name such as coat or outline, ×).
// The names stand at the colours' places in `names` and go with them; the writer reads them with
// the colours (make.js). + adds a colour (D3): a new one with its picker open, the colours
// of a picture on the board, or shades of the chosen one. The sheet is one step of undo, as a
// page is; Escape closes it.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { MenuButton } from "../../ui/menus.js";
import { TextField } from "../../ui/fields.js";
import { ColorBox } from "../../ui/color_box.js";
import { Drawer } from "../../ui/drawer.js";
import { IconGrip, IconPalette, IconPlus, IconX } from "../../ui/icons.js";
import { t, tn } from "../../lib/i18n.js";

export const MAX_COLOURS = 16;
export const FIRST_COLOUR = "#f08a4b";
const HEX6 = /^#?([0-9a-f]{6})$/i;
// A swatch is as wide as its colours.
export const swatchWidth = (n) => Math.max(120, n * 30 + 16);

// `hex` moved toward white (by > 0) or black (by < 0), by that share of the way.
export function shade(hex, by) {
  const n = parseInt(hex.slice(1), 16);
  const to = by > 0 ? 255 : 0;
  const ch = (v) => Math.round(v + (to - v) * Math.abs(by)).toString(16).padStart(2, "0");
  return "#" + ch(n >> 16) + ch((n >> 8) & 255) + ch(n & 255);
}

// The patch that gives a swatch these colours and names (a name per colour, "" for none).
export function withColours(item, colours, names) {
  const n = colours.slice(0, MAX_COLOURS);
  const named = names.slice(0, n.length).map((s) => s || "");
  return { colours: n, names: named.some(Boolean) ? named : undefined, w: Math.max(item.w, swatchWidth(n.length)) };
}

const namesOf = (item) => item.colours.map((_, i) => item.names?.[i] || "");

// Every swatch's colours on the board, each once, with the first name it was given: [{hex, name}].
export function boardColours(items) {
  const seen = new Map();
  for (const it of items) {
    if (it.kind !== "swatch") continue;
    it.colours.forEach((hex, i) => {
      const name = it.names?.[i] || "";
      if (!seen.has(hex)) seen.set(hex, name);
      else if (name && !seen.get(hex)) seen.set(hex, name);
    });
  }
  return [...seen].map(([hex, name]) => ({ hex, name }));
}

// + on a swatch (D3): its entries, and what each does. `pictures` are the board's; `chosen` the
// colour shades are made from. `coloursOf(picture)` answers a picture's colours.
export function addItems(item, pictures, chosen = item.colours.length - 1) {
  const full = item.colours.length >= MAX_COLOURS;
  return [
    { id: "new", label: t("a new colour…"), disabled: full },
    ...(pictures.length
      ? pictures.slice(0, 8).map((p) => ({ id: "picture:" + p.id, label: t("the colours of {name}", { name: p.name || t("a picture") }), disabled: full }))
      : [{ id: "", label: t("no picture on the board to take colours from"), disabled: true }]),
    { id: "shades", label: chosen >= 0 ? t("shades of colour {n}", { n: chosen + 1 }) : t("shades of the chosen"),
      desc: t("a darker and a lighter beside it"), disabled: full || chosen < 0 },
  ];
}

// Does `id` (an addItems entry) to the swatch; answers the index of a new colour to open, or -1.
export async function addTo(id, item, { pictures, coloursOf, patch, chosen = item.colours.length - 1 }) {
  const colours = item.colours;
  const names = namesOf(item);
  if (id === "new") {
    const last = colours[colours.length - 1];
    patch(withColours(item, [...colours, last ? shade(last, 0.25) : FIRST_COLOUR], [...names, ""]));
    return colours.length;
  }
  if (id === "shades" && chosen >= 0) {
    const c = colours[chosen];
    const next = [...colours.slice(0, chosen), shade(c, -0.3), c, shade(c, 0.3), ...colours.slice(chosen + 1)];
    patch(withColours(item, next, [...names.slice(0, chosen), "", names[chosen], "", ...names.slice(chosen + 1)]));
    return -1;
  }
  if (id.startsWith("picture:")) {
    const picture = pictures.find((p) => "picture:" + p.id === id);
    if (!picture) return -1;
    const got = (await coloursOf(picture)).filter((c) => !colours.includes(c));
    patch(withColours(item, [...colours, ...got], [...names, ...got.map(() => "")]));
  }
  return -1;
}

// A hex typed in: kept as typed until it is a colour, then handed on.
function HexField({ value, label, onHex }) {
  const [text, setText] = useState(value);
  useEffect(() => { setText(value); }, [value]);
  return html`<${TextField} bare className="select text bd-sw-hex" ariaLabel=${label} value=${text} maxLength=${7}
    onInput=${(e) => {
      const v = e.currentTarget.value.trim();
      setText(v);
      const m = HEX6.exec(v);
      if (m) onHex("#" + m[1].toLowerCase());
    }}
    onBlur=${() => setText(value)} onEnter=${(e) => e.currentTarget.blur()} />`;
}

// The sheet a swatch's colours are changed in. `onPatch(patch)` changes the swatch; `pictures` are
// the board's, for + › the colours of a picture; `saving` what the board's save says.
export function SwatchSheet({ item, pictures = [], coloursOf, saving = "", onPatch, onClose }) {
  const [chosen, setChosen] = useState(item.colours.length ? 0 : -1);
  const [drag, setDrag] = useState(null);
  const rows = useRef(null);
  const colours = item.colours;
  const names = namesOf(item);
  const set = (nextColours, nextNames) => onPatch(withColours(item, nextColours, nextNames));
  const move = (from, to) => {
    if (from === to || to < 0 || to >= colours.length) return;
    const c = [...colours];
    const n = [...names];
    c.splice(to, 0, c.splice(from, 1)[0]);
    n.splice(to, 0, n.splice(from, 1)[0]);
    set(c, n);
    setChosen(to);
  };
  const remove = (i) => {
    set(colours.filter((_, j) => j !== i), names.filter((_, j) => j !== i));
    setChosen((at) => Math.min(at, colours.length - 2));
  };
  // The picker of a colour just added opens on it.
  const openAt = (i) => requestAnimationFrame(() => {
    const box = rows.current?.querySelector(`[data-at="${i}"] .color-box`);
    if (box) { box.focus({ preventScroll: true }); box.click(); }
  });
  const add = (id) => addTo(id, item, { pictures, coloursOf, patch: onPatch, chosen }).then((at) => {
    if (at >= 0) { setChosen(at); openAt(at); }
  });
  // Dragging a grip: the row under the pointer is where it goes.
  const grab = (e, i) => {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    setChosen(i);
    setDrag({ from: i, over: i });
  };
  const over = (e) => {
    if (!drag) return;
    const row = document.elementFromPoint(e.clientX, e.clientY)?.closest(".bd-sw-row");
    if (row && rows.current?.contains(row)) setDrag({ ...drag, over: Number(row.dataset.at) });
  };
  const drop = () => { if (drag) move(drag.from, drag.over); setDrag(null); };

  return html`<${Drawer} side="bottom" scrim className="bd-swatch-drawer" label=${t("the swatch's colours")}
    lead=${html`<span class="bd-page-icon"><${IconPalette} size="lg" /></span>`} title=${t("colours")}
    hint=${[tn(colours.length, "{n} colour", "{n} colours"), saving].filter(Boolean).join(" · ")}
    actions=${html`<button type="button" class="btn text small" disabled=${!colours.length}
      onClick=${() => navigator.clipboard?.writeText(colours.join(" "))}>${t("copy hexes")}</button>`}
    onClose=${onClose}
    foot=${html`<${MenuButton} className="bd-sw-add" label=${html`<${IconPlus} size="sm" />${t("add a colour")}`} caret
        title=${t("add a colour")} disabled=${colours.length >= MAX_COLOURS} items=${addItems(item, pictures, chosen)} onPick=${add} />
      <span class="grow"></span>
      <span class="hint">${colours.length >= MAX_COLOURS ? t("a swatch holds {n} colours at most", { n: MAX_COLOURS })
        : t("drag a row by its grip to move it, or alt ↑ ↓ on it")}</span>`}>
    ${colours.length === 0 && html`<p class="hint">${t("no colours yet: add one below")}</p>`}
    <div class="bd-sw-rows" role="list" ref=${rows} onPointerMove=${over} onPointerUp=${drop} onPointerCancel=${() => setDrag(null)}>
      ${colours.map((c, i) => html`<div key=${i} role="listitem" data-at=${i}
          class=${"bd-sw-row" + (i === chosen ? " on" : "") + (drag && drag.from === i ? " dragging" : "") + (drag && drag.over === i && drag.from !== i ? " over" : "")}
          onFocusIn=${() => setChosen(i)}
          onKeyDown=${(e) => {
            if (!e.altKey || (e.key !== "ArrowUp" && e.key !== "ArrowDown")) return;
            e.preventDefault();
            const to = i + (e.key === "ArrowUp" ? -1 : 1);
            move(i, to);
            requestAnimationFrame(() => rows.current?.querySelector(`[data-at="${to}"] .bd-sw-grip`)?.focus());
          }}>
        <button type="button" class="icon-btn bd-sw-grip" title=${t("drag to move")} aria-label=${t("move colour {n}", { n: i + 1 })}
          onPointerDown=${(e) => grab(e, i)}><${IconGrip} size="sm" /></button>
        <${ColorBox} label=${t("colour {n}", { n: i + 1 })} value=${c}
          palette=${() => colours.filter((x, j) => j !== i)} paletteLabel=${t("in this swatch")}
          onInput=${(e) => set(colours.map((x, j) => (j === i ? e.currentTarget.value : x)), names)} />
        <${HexField} value=${c} label=${t("colour {n}'s hex", { n: i + 1 })}
          onHex=${(hex) => set(colours.map((x, j) => (j === i ? hex : x)), names)} />
        <${TextField} bare className="select text bd-sw-name" ariaLabel=${t("colour {n}'s name", { n: i + 1 })} value=${names[i]}
          placeholder=${t("name it: coat, outline…")} maxLength=${40}
          onInput=${(e) => set(colours, names.map((x, j) => (j === i ? e.currentTarget.value : x)))}
          onEnter=${(e) => e.currentTarget.blur()} />
        <button type="button" class="icon-btn" title=${t("take it off")} aria-label=${t("take colour {n} off", { n: i + 1 })}
          onClick=${() => remove(i)}><${IconX} size="sm" /></button>
      </div>`)}
    </div>
  <//>`;
}
