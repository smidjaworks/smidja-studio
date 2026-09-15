"use strict";

// The pieces every stage is built from: switches, sliders, selects, number
// and text fields, the banner, and the lightbox. Material Design 3 shapes,
// as preact components.

import { useEffect, useRef, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";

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

// One line of news at the bottom of the screen: what was written, or what
// went wrong. Errors stay longer, because they ask for something.
export function useBanner() {
  const [banner, setBanner] = useState(null);

  useEffect(() => {
    if (!banner) return undefined;
    const timer = setTimeout(
      () => setBanner(null),
      banner.error ? 10000 : 6000
    );
    return () => clearTimeout(timer);
  }, [banner]);

  const show = (text, error = false) => setBanner({ text, error });
  const node = banner
    ? html`<div class=${"snackbar" + (banner.error ? " error" : "")}>
        ${banner.text}
      </div>`
    : null;
  return [show, node];
}

// A call the page wants soon but not on every keystroke: retuning a layout,
// re-timing an animation.
export function useDebounced(callback, ms) {
  const timer = useRef(null);
  const latest = useRef(callback);
  latest.current = callback;
  return (...args) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => latest.current(...args), ms);
  };
}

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
