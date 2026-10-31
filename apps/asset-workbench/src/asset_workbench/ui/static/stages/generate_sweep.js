"use strict";

// "Sweep", a fold of the render step (canvas D3 A2): renders the same prompts with the same seeds
// over a few values of one or two numeric settings (CFG 3, 5, 7), so the gallery can lay them out
// side by side. Each combination is an ordinary render in the line; the page only builds the axes.
// Seed is not an axis: every cell draws the same seeds, which is what makes the cells comparable.
// The axes are the page's (`axes`, `onAxes`), so the folded line can say what varies.

import { html } from "../lib/html.js";
import { SelectBox } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { paramKind, sweepable } from "../shared/param_kinds.js";
import { useAnswer } from "../lib/hooks.js";

export const MAX_AXES = 2;
export const MAX_VALUES = 8;
export const MAX_CELLS = 48;
export const NO_SWEEP = [{ key: "", label: "", text: "" }];
const SEEDS = new Set(["seed", "noise_seed"]);

// "3, 5, 7" -> [3, 5, 7]; anything that is not a number is dropped, repeats are kept once.
function parseValues(text, kind) {
  const out = [];
  for (const part of String(text || "").split(/[,\s]+/)) {
    if (part === "" || Number.isNaN(Number(part))) continue;
    const n = (paramKind(kind).number || Number)(Number(part));
    if (!out.includes(n)) out.push(n);
  }
  return out.slice(0, MAX_VALUES);
}

const keyOf = (f) => `${f.node}::${f.widget}`;

// The sweep fold's one line: "off", or what varies ("cfg 3, 5, 7 × steps 20, 30").
export function sweepSummary(axes) {
  const set = axes.filter((a) => a.key && a.label);
  if (set.length === 0) return { summary: "off", changed: false };
  const said = set.map((a) => `${a.label} ${parseValues(a.text).join(", ") || "…"}`).join(" × ");
  return { summary: said, changed: true };
}

// `onSweep(axes)` runs it; `renders` is what one cell makes, for the cost line. The pipeline's
// settings are read only while the fold is open (`open`).
export function SweepPanel({ pipeline, open, axes, onAxes, renders, unit = "images", disabled, onSweep }) {
  const showBanner = useBanner();
  const [fields] = useAnswer(() => (open && pipeline
    ? api.generate.params(pipeline).then((d) => d.fields.filter((f) => sweepable(f) && !SEEDS.has(f.widget)))
    : null), [open, pipeline], { initial: [], onError: (e) => showBanner.error(e) });

  const byKey = Object.fromEntries(fields.map((f) => [keyOf(f), f]));
  const built = axes.map((a) => {
    const f = byKey[a.key];
    return f && { node: f.node, widget: f.widget, label: f.label, values: parseValues(a.text, f.kind) };
  });
  const complete = built.filter((a) => a && a.values.length >= 2);
  const cells = complete.reduce((n, a) => n * a.values.length, 1);
  const problem = complete.length === 0 ? "pick a setting and two or more values"
    : complete.length < axes.length ? "give every setting two or more values"
    : cells > MAX_CELLS ? `at most ${MAX_CELLS} combinations` : "";
  const setAxis = (i, change) => onAxes(axes.map((a, j) => (j === i ? { ...a, ...change } : a)));
  const chooseSetting = (i, key) => setAxis(i, { key, label: byKey[key] ? byKey[key].label : "" });

  return html`<div class="sweep-bar">
    <span class="hint">the same seeds over a few values of CFG, steps…</span>
    ${axes.map((a, i) => html`<div class="char-line" key=${i}>
      <span class="knob-label">${i === 0 ? "vary" : "and"}</span>
      <div class="char-pick"><${SelectBox} label=${`sweep setting ${i + 1}`} value=${a.key}
        onChange=${(e) => chooseSetting(i, e.currentTarget.value)}
        options=${[["", "choose…"], ...fields.filter((f) => keyOf(f) === a.key || !axes.some((o) => o.key === keyOf(f)))
          .map((f) => [keyOf(f), f.label])]} /></div>
      <${TextField} label=${`sweep values ${i + 1}`} value=${a.text} placeholder="3, 5, 7"
        onInput=${(e) => setAxis(i, { text: e.currentTarget.value })} />
      ${i === 1 && html`<button type="button" class="btn text small"
        onClick=${() => onAxes(axes.slice(0, 1))}>remove</button>`}
    </div>`)}
    <div class="char-line">
      ${axes.length < MAX_AXES && html`<button type="button" class="btn text small"
        onClick=${() => onAxes([...axes, { key: "", label: "", text: "" }])}>+ second setting</button>`}
      ${(axes.length > 1 || axes[0].key || axes[0].text) && html`<button type="button" class="btn text small"
        onClick=${() => onAxes(NO_SWEEP)}>clear</button>`}
      <span class="grow"></span>
      <span class="hint">${problem || `${cells} combinations × ${renders} ${unit} = ${cells * renders} renders, same seeds in each`}</span>
      <button type="button" class="btn filled" disabled=${disabled || !!problem}
        onClick=${() => onSweep(complete)}>sweep ${problem ? "" : cells}</button>
    </div>
  </div>`;
}
