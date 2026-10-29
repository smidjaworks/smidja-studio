// @ts-check
"use strict";

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconPipette } from "./icons.js";
import { t } from "../lib/i18n.js";
import { changed, nextId, useAnchoredList } from "./anchored_list.js";
import { NumberField, TextField, number } from "./fields.js";
import { Segmented } from "./toggles.js";

// ---- ColorBox ---------------------------------------------------------------
//
// A colour, as a swatch that opens a picker under it: a saturation x value square, a slider
// with a number for each of H, S and V (or R, G and B), the hex, the colours of what is being
// edited and the last ones picked anywhere. `value` is "#rrggbb"; `onInput` hears every move,
// in the event shape the other controls send. `palette` is called as the picker opens and
// returns the "#rrggbb" colours it offers under `paletteLabel` (none: the row is left out).
// `onSample`, from a page with pixels to pick from (edit), puts a pipette beside the hex. Pressed,
// it hands the page `{ preview(hex), take(hex), cancel() }` for the pointer moving over a pixel,
// clicking one or giving up; the picker stays open and shows the colour under the pointer. When
// the picker ends it itself (Esc, a press elsewhere, the pipette again, closing) the page hears
// `onSample(null)`.

const RECENTS_KEY = "colour-recents";
const RECENTS_MAX = 10;
const HUES = "#f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00";

const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
const hex2 = (n) => Math.round(n).toString(16).padStart(2, "0");
const toHex = ({ r, g, b }) => `#${hex2(r)}${hex2(g)}${hex2(b)}`;

function parseHex(text) {
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(text ?? "").trim());
  if (!m) return null;
  const h = m[1].length === 3 ? [...m[1]].map((c) => c + c).join("") : m[1];
  return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16) };
}

// h in degrees, s and v from 0 to 100.
function rgbToHsv({ r, g, b }) {
  const [R, G, B] = [r / 255, g / 255, b / 255];
  const max = Math.max(R, G, B);
  const d = max - Math.min(R, G, B);
  let h = 0;
  if (d) h = max === R ? ((G - B) / d) % 6 : max === G ? (B - R) / d + 2 : (R - G) / d + 4;
  return { h: (h * 60 + 360) % 360, s: max ? (d / max) * 100 : 0, v: max * 100 };
}

function hsvToRgb({ h, s, v }) {
  const S = s / 100;
  const V = v / 100;
  const f = (n) => {
    const k = (n + h / 60) % 6;
    return 255 * (V - V * S * Math.max(0, Math.min(k, 4 - k, 1)));
  };
  return { r: f(5), g: f(3), b: f(1) };
}

// A grey has no hue and black no saturation either, so those are kept from where the picker was.
function hsvToward(rgb, was) {
  const next = rgbToHsv(rgb);
  if (next.v === 0) return { ...was, v: 0 };
  return next.s === 0 ? { ...next, h: was.h } : next;
}

function loadRecents() {
  try {
    const list = JSON.parse(localStorage.getItem(RECENTS_KEY) ?? "null");
    return Array.isArray(list) ? list.filter((c) => parseHex(c)) : [];
  } catch {
    return [];
  }
}

function keepRecent(hex) {
  const list = [hex, ...loadRecents().filter((c) => c !== hex)].slice(0, RECENTS_MAX);
  try { localStorage.setItem(RECENTS_KEY, JSON.stringify(list)); } catch { /* storage off: this session only */ }
  return list;
}

// Follows a press on `e.currentTarget` until release, as fractions of its width and height.
function dragOn(e, onMove) {
  e.preventDefault();
  const el = e.currentTarget;
  el.focus();
  const at = (ev) => {
    const r = el.getBoundingClientRect();
    onMove(clamp((ev.clientX - r.left) / r.width, 0, 1), clamp((ev.clientY - r.top) / r.height, 0, 1));
  };
  el.setPointerCapture(e.pointerId);
  at(e);
  el.onpointermove = at;
  el.onpointerup = el.onpointercancel = () => { el.onpointermove = null; };
}

// Arrow keys as a step on two axes: [x, y], y up; shift steps ten. Handled keys go no further,
// so the page under the picker does not move its frame as well.
function arrowStep(e) {
  const step = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
  if (!step) return null;
  e.preventDefault();
  e.stopPropagation();
  return step.map((n) => n * (e.shiftKey ? 10 : 1));
}

function ColorTrack({ label, value, max, background, onChange }) {
  return html`<div class="color-track" style=${{ background }} role="slider" tabindex="0" aria-label=${label}
      aria-valuemin="0" aria-valuemax=${max} aria-valuenow=${Math.round(value)}
      onPointerDown=${(e) => dragOn(e, (x) => onChange(x * max))}
      onKeyDown=${(e) => { const s = arrowStep(e); if (s) onChange(clamp(value + s[0] + s[1], 0, max)); }}>
    <span class="color-knob" style=${{ left: `${(value / max) * 100}%` }}></span>
  </div>`;
}

function ColorChips({ colours, onPick }) {
  return html`<div class="color-chips">
    ${colours.map((c) => html`<button type="button" key=${c} class="color-chip" style=${{ background: c }}
      title=${c} aria-label=${c} onClick=${() => onPick(c)}></button>`)}
  </div>`;
}

/**
 * @param {{
 *   value: string | null | undefined,
 *   onInput: InputHandler,
 *   label?: string,
 *   palette?: (() => string[]) | null,
 *   paletteLabel?: string,
 *   disabled?: boolean,
 *   onSample?: ((sampler: { preview: (colour: string) => void, take: (colour: string) => void, cancel: () => void } | null) => void) | null,
 * }} props
 */
export function ColorBox({ value, onInput, label = t("colour"), palette = null, paletteLabel = t("in this frame"), disabled, onSample = null }) {
  const [open, setOpen] = useState(false);
  const [hsv, setHsv] = useState(() => rgbToHsv(parseHex(value) || { r: 0, g: 0, b: 0 }));
  const [hexText, setHexText] = useState(String(value ?? ""));
  const [mode, setMode] = useState("hsv");
  const [recents, setRecents] = useState([]);
  const [colours, setColours] = useState([]);
  const [id] = useState(() => nextId("color-pop"));
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const popRef = useRef(null);
  const opened = useRef(value);
  const style = useAnchoredList(boxRef, popRef, open);
  const rgb = hsvToRgb(hsv);
  const hex = toHex(rgb);
  const current = String(value ?? "").toLowerCase();
  const [sampling, setSampling] = useState(false);
  // The sampler's calls come later, from the page: they read these rather than a render's values.
  const latest = useRef(/** @type {{ current: string, onInput: InputHandler, onSample: any, sampling: boolean }} */ ({}));
  latest.current = { current, onInput, onSample, sampling };

  // A colour set from outside (the picker tool, undo) moves the picker.
  useEffect(() => {
    const c = parseHex(value);
    if (!c || current === hex) return;
    setHsv((was) => hsvToward(c, was));
    setHexText(String(value));
  }, [value]);

  const set = (next) => {
    const h = { ...hsv, ...next };
    const out = toHex(hsvToRgb(h));
    setHsv(h);
    setHexText(out);
    if (out !== current) onInput(changed(out));
  };
  const take = (c) => set(hsvToward(parseHex(c), hsv));
  const typedHex = (text) => {
    setHexText(text);
    const c = parseHex(text);
    if (!c) return;
    setHsv(hsvToward(c, hsv));
    if (toHex(c) !== current) onInput(changed(toHex(c)));
  };

  // The pipette: the colour as it was when armed, put back if the pick is given up.
  const before = useRef(null);
  const stopSampling = (back, tell) => {
    setSampling(false);
    latest.current.sampling = false;
    if (back) { setHsv(back); setHexText(toHex(hsvToRgb(back))); }
    if (tell && latest.current.onSample) latest.current.onSample(null);
  };
  const arm = () => {
    if (sampling) { stopSampling(before.current, true); return; }
    if (!onSample) return;
    const back = hsv;
    before.current = hsv;
    const live = () => latest.current.sampling;
    setSampling(true);
    latest.current.sampling = true;
    onSample({
      preview: (c) => {
        const p = live() && parseHex(c);
        if (p) { setHsv((was) => hsvToward(p, was)); setHexText(toHex(p)); }
      },
      take: (c) => {
        const p = live() && parseHex(c);
        if (!p) return;
        stopSampling(null, false);
        setHsv((was) => hsvToward(p, was));
        setHexText(toHex(p));
        if (toHex(p) !== latest.current.current) latest.current.onInput(changed(toHex(p)));
        if (popRef.current) popRef.current.focus();
      },
      cancel: () => { if (live()) stopSampling(back, false); },
    });
  };
  // A press anywhere the page did not take as the pick gives it up. On the way back up, so the
  // page's own handler (which takes the pixel) has run first.
  useEffect(() => {
    if (!sampling) return undefined;
    const away = (e) => {
      if (latest.current.sampling && !(wrapRef.current && wrapRef.current.contains(e.target))) stopSampling(before.current, true);
    };
    window.addEventListener("pointerdown", away);
    return () => window.removeEventListener("pointerdown", away);
  }, [sampling]);
  useEffect(() => () => { if (latest.current.sampling && latest.current.onSample) latest.current.onSample(null); }, []);

  const show = () => {
    opened.current = current;
    setRecents(loadRecents());
    setColours(palette ? palette() : []);
    setOpen(true);
  };
  const close = (refocus) => {
    if (latest.current.sampling) stopSampling(before.current, true);
    setOpen(false);
    setHexText(hex);
    if (hex !== opened.current) keepRecent(hex);
    if (refocus && boxRef.current) boxRef.current.focus();
  };

  const grad = (from, to) => `linear-gradient(to right, ${toHex(from)}, ${toHex(to)})`;
  const rows = mode === "hsv"
    ? [
      ["H", "hue", hsv.h, 360, `linear-gradient(to right, ${HUES})`, (h) => set({ h })],
      ["S", "saturation", hsv.s, 100, grad(hsvToRgb({ ...hsv, s: 0 }), hsvToRgb({ ...hsv, s: 100 })), (s) => set({ s })],
      ["V", "value", hsv.v, 100, grad(hsvToRgb({ ...hsv, v: 0 }), hsvToRgb({ ...hsv, v: 100 })), (v) => set({ v })],
    ]
    : ["r", "g", "b"].map((k) => [
      k.toUpperCase(), { r: "red", g: "green", b: "blue" }[k], rgb[k], 255,
      grad({ ...rgb, [k]: 0 }, { ...rgb, [k]: 255 }), (n) => set(hsvToward({ ...rgb, [k]: n }, hsv)),
    ]);

  return html`<span class="color-field" ref=${wrapRef}
      onKeyDown=${(e) => {
        if (e.key !== "Escape" || !open) return;
        e.preventDefault();
        e.stopPropagation();
        if (sampling) stopSampling(before.current, true);
        else close(true);
      }}
      onFocusOut=${(e) => {
        if (open && !sampling && !(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) close(false);
      }}>
    <button type="button" ref=${boxRef} class=${"color-box" + (open ? " open" : "")} style=${{ background: value }}
      disabled=${disabled} title=${value} aria-label=${`${label} ${value}`}
      aria-haspopup="dialog" aria-expanded=${open} aria-controls=${id}
      onClick=${() => (open ? close(false) : show())}></button>
    ${open && html`<div class="dd-list color-pop" ref=${popRef} id=${id} style=${style} tabindex="-1"
        role="dialog" aria-label=${label}>
      <div class="color-top">
        <div class="color-square" role="slider" tabindex="0" aria-label=${t("saturation and value")}
          aria-valuemin="0" aria-valuemax="100" aria-valuenow=${Math.round(hsv.s)}
          aria-valuetext=${t("saturation {s}, value {v}", { s: Math.round(hsv.s), v: Math.round(hsv.v) })}
          style=${{ background: `linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, ${toHex(hsvToRgb({ h: hsv.h, s: 100, v: 100 }))})` }}
          onPointerDown=${(e) => dragOn(e, (x, y) => set({ s: x * 100, v: (1 - y) * 100 }))}
          onKeyDown=${(e) => { const s = arrowStep(e); if (s) set({ s: clamp(hsv.s + s[0], 0, 100), v: clamp(hsv.v + s[1], 0, 100) }); }}>
          <span class="color-knob" style=${{ left: `${hsv.s}%`, top: `${100 - hsv.v}%` }}></span>
        </div>
        ${colours.length > 0 && html`<div class="color-side">
          <span class="color-caption">${paletteLabel}</span>
          <${ColorChips} colours=${colours} onPick=${take} />
        </div>`}
      </div>
      ${rows.map(([short, name, n, max, background, onChange]) => html`<div class="color-row" key=${short}>
        <${ColorTrack} label=${name} value=${n} max=${max} background=${background} onChange=${onChange} />
        <${NumberField} label=${short} title=${name} value=${String(Math.round(n))} min="0" max=${max} stepper=${false}
          onInput=${(e) => { const t = number(e.currentTarget.value); if (t !== null) onChange(clamp(t, 0, max)); }} />
      </div>`)}
      <div class="color-hex">
        <${TextField} label="hex" value=${hexText} onInput=${(e) => typedHex(e.currentTarget.value)} />
        ${onSample && html`<button type="button" class=${"icon-btn color-sample" + (sampling ? " on" : "")} aria-pressed=${sampling}
          title=${sampling ? t("click a pixel to take its colour · esc puts the colour back") : t("pick the colour from the frame")}
          aria-label=${t("pick from the frame")} onClick=${arm}><${IconPipette} size="md" /></button>`}
        <${Segmented} label=${t("sliders")} value=${mode} options=${[["hsv", "HSV"], ["rgb", "RGB"]]} onChange=${setMode} />
      </div>
      ${sampling && html`<span class="color-caption color-sampling">${t("picking: click a pixel · esc puts it back")}</span>`}
      ${recents.length > 0 && html`<span class="color-caption">${t("recent")}</span>
        <${ColorChips} colours=${recents} onPick=${take} />`}
    </div>`}
  </span>`;
}
