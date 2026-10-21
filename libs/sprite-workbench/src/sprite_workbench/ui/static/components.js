"use strict";

// The pieces every stage is built from, as preact components. Two
// vocabularies, both from the mockup: the inline "knob" row that pick, pack
// and animate use (Switch, Slider, Select, NumberField, TextField), and the
// compact "option" strip of the edit workspace (OptionSlider, Check,
// ValueChip). The lightbox is here too.

import { useEffect } from "./vendor/hooks.module.js";
import { html } from "./html.js";

// ---- the knob row ----------------------------------------------------------

export function Switch({ label, title, checked, onChange }) {
  return html`<label class="switch" title=${title}>
    <input type="checkbox" checked=${checked} onChange=${onChange} />
    <span class="track"><span class="thumb"></span></span>
    <span class="switch-label">${label}</span>
  </label>`;
}

export function Slider({ label, title, min, max, value, onInput }) {
  return html`<label class="knob" title=${title}>${label}
    <input type="range" min=${min} max=${max} value=${value} onInput=${onInput} />
    <span class="value">${value}</span>
  </label>`;
}

export function Select({ label, title, value, options, onChange }) {
  return html`<label class="knob" title=${title}>${label}
    <select class="select" value=${value} onChange=${onChange}>
      ${options.map(
        (option) => html`<option value=${option}>${option}</option>`
      )}
    </select>
  </label>`;
}

export function NumberField({
  label,
  title,
  value,
  min,
  max,
  step,
  placeholder,
  onInput,
}) {
  return html`<label class="knob" title=${title}>${label}
    <input type="number" class="select number" value=${value} min=${min}
           max=${max} step=${step} placeholder=${placeholder} onInput=${onInput} />
  </label>`;
}

export function TextField({ label, title, value, placeholder, onInput }) {
  return html`<label class="knob" title=${title}>${label}
    <input type="text" class="select text" value=${value}
           placeholder=${placeholder} onInput=${onInput} />
  </label>`;
}

// ---- the option strip ------------------------------------------------------

export function ValueChip({ children }) {
  return html`<span class="value-chip">${children}</span>`;
}

export function OptionSlider({ label, min, max, value, unit, onInput }) {
  return html`<label class="option">
    ${label}
    <input type="range" min=${min} max=${max} value=${value} onInput=${onInput} />
    <${ValueChip}>${value}${unit || ""}<//>
  </label>`;
}

export function Check({ label, checked, onChange, title }) {
  return html`<label class="option check" title=${title}>
    <input type="checkbox" checked=${checked} onChange=${onChange} />
    <span class="box">${checked ? "✓" : ""}</span>
    ${label}
  </label>`;
}

// ---- sizes -----------------------------------------------------------------

// One bar per frame, as tall as the character in it, against the set's median
// (dashed) and the band a frame may drift in. A frame past the band is amber;
// `active` outlines one. `heights` is the survey's frames: [{height, off}].
export function HeightBars({ frames, median, flag, active, onPick, height = 64, label = "character height of each frame against the set median" }) {
  const W = 267;
  const H = height;
  const floor = H - 3.5;
  const top = 4;
  const most = Math.max(median, ...frames.map((f) => f.height), 1);
  const scale = (floor - top) / most;
  const slot = W / Math.max(frames.length, 1);
  const bar = Math.min(30, slot * 0.7);
  const y = (height) => floor - height * scale;
  const band = (median * flag) / 100;
  return html`<svg class="height-bars" width="100%" viewBox=${`0 0 ${W} ${H}`} role="img" aria-label=${label}>
    <rect x="0" y=${y(median + band)} width=${W} height=${2 * band * scale} class="hb-band" />
    <line x1="0" y1=${y(median)} x2=${W} y2=${y(median)} class="hb-median" />
    <line x1="0" y1=${floor} x2=${W} y2=${floor} class="hb-floor" />
    ${frames.map((f, i) => {
      const x = i * slot + (slot - bar) / 2;
      return html`<g key=${i} class=${"hb-bar" + (f.off ? " off" : "") + (onPick ? " pick" : "")}
                     onClick=${onPick ? () => onPick(i) : undefined}>
        <title>${`frame ${i + 1} · ${f.height} px`}</title>
        <rect x=${x} y=${y(f.height)} width=${bar} height=${Math.max(f.height * scale, 0)} />
        <rect x=${i * slot} y="0" width=${slot} height=${H} class="hb-hit" />
        ${i === active && html`<rect x=${x - 1.5} y=${y(f.height) - 1.5} width=${bar + 3} height=${f.height * scale + 3} class="hb-active" />`}
      </g>`;
    })}
  </svg>`;
}

// ---- overlays --------------------------------------------------------------

export function Lightbox({ src, caption, step, onToggle, onClose }) {
  useEffect(() => {
    const onKey = (event) => {
      if (event.key === "ArrowLeft") step(-1);
      else if (event.key === "ArrowRight") step(1);
      else if (event.key === "Escape") onClose();
      // Only the stages that own a selection pass onToggle; space picks
      // the frame being looked at without closing the lightbox.
      else if (onToggle && event.key === " ") {
        event.preventDefault();
        onToggle();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [step, onToggle, onClose]);

  if (src == null) return null;
  return html`<div
    class="lightbox"
    onClick=${(event) => {
      if (event.target === event.currentTarget) onClose();
    }}
  >
    <img src=${src} alt="" />
    <div class="cap">${caption}</div>
  </div>`;
}
