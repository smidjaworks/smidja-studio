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

export function Check({ label, checked, onChange }) {
  return html`<label class="option check">
    <input type="checkbox" checked=${checked} onChange=${onChange} />
    <span class="box">${checked ? "✓" : ""}</span>
    ${label}
  </label>`;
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
