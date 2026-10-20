"use strict";

// "Sweep": under the prompts, a row that renders the same prompts with the same seeds over a few
// values of one or two numeric settings (CFG 3, 5, 7), so the gallery can lay them out side by side.
// Each combination is an ordinary render in the line; the page only builds the axes. Seed is not an
// axis: every cell draws the same seeds, which is what makes the cells comparable.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { SelectBox, TextField } from "../ui/components.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";

export const MAX_AXES = 2;
export const MAX_VALUES = 8;
export const MAX_CELLS = 48;
const SEEDS = new Set(["seed", "noise_seed"]);

// "3, 5, 7" -> [3, 5, 7]; anything that is not a number is dropped, repeats are kept once.
export function parseValues(text, kind) {
  const out = [];
  for (const part of String(text || "").split(/[,\s]+/)) {
    if (part === "" || Number.isNaN(Number(part))) continue;
    const n = kind === "int" ? Math.round(Number(part)) : Number(part);
    if (!out.includes(n)) out.push(n);
  }
  return out.slice(0, MAX_VALUES);
}

const keyOf = (f) => `${f.node}::${f.widget}`;

// `onSweep(axes)` runs it; `renders` is what one cell makes, for the cost line.
export function SweepPanel({ pipeline, renders, unit = "images", disabled, onSweep }) {
  const showBanner = useBanner();
  const [open, setOpen] = useState(false);
  const [fields, setFields] = useState([]);
  const [axes, setAxes] = useState([{ key: "", text: "" }]);
  useEffect(() => {
    if (!open || !pipeline) return;
    let alive = true;
    api.generate.params(pipeline)
      .then((d) => alive && setFields(d.fields.filter((f) => (f.kind === "int" || f.kind === "float") && !SEEDS.has(f.widget))))
      .catch((e) => alive && showBanner(e, true));
    return () => { alive = false; };
  }, [open, pipeline]);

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
  const setAxis = (i, change) => setAxes((all) => all.map((a, j) => (j === i ? { ...a, ...change } : a)));

  return html`<section class="sweep-bar" aria-label="sweep">
    <div class="char-line">
      <span class="knob-label">sweep</span>
      <button type="button" class=${"fchip" + (open ? " on" : "")} aria-pressed=${open}
        onClick=${() => setOpen(!open)}>vary a setting</button>
      ${!open && html`<span class="hint">render the same seeds over a few values of CFG, steps…</span>`}
    </div>
    ${open && html`
      ${axes.map((a, i) => html`<div class="char-line" key=${i}>
        <span class="knob-label">${i === 0 ? "vary" : "and"}</span>
        <div class="char-pick"><${SelectBox} label=${`sweep setting ${i + 1}`} value=${a.key}
          onChange=${(e) => setAxis(i, { key: e.currentTarget.value })}
          options=${[["", "choose…"], ...fields.filter((f) => keyOf(f) === a.key || !axes.some((o) => o.key === keyOf(f)))
            .map((f) => [keyOf(f), f.label])]} /></div>
        <${TextField} label=${`sweep values ${i + 1}`} value=${a.text} placeholder="3, 5, 7"
          onInput=${(e) => setAxis(i, { text: e.currentTarget.value })} />
        ${i === 1 && html`<button type="button" class="btn text small"
          onClick=${() => setAxes(axes.slice(0, 1))}>remove</button>`}
      </div>`)}
      <div class="char-line">
        ${axes.length < MAX_AXES && html`<button type="button" class="btn text small"
          onClick=${() => setAxes([...axes, { key: "", text: "" }])}>+ second setting</button>`}
        <span class="grow"></span>
        <span class="hint">${problem || `${cells} combinations × ${renders} ${unit} = ${cells * renders} renders, same seeds in each`}</span>
        <button type="button" class="btn filled" disabled=${disabled || !!problem}
          onClick=${() => onSweep(complete)}>sweep ${problem ? "" : cells}</button>
      </div>`}
  </section>`;
}
