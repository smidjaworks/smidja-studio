"use strict";

// The frame of every full-size viewer over the page: a picture with its details (the lightbox),
// a frame set's frames, an animation's frames. A scrim, the stage column the caller fills, and a
// panel beside it: a head with the title, the caller's tools and close, a body, and a foot.
// The pieces the stage column repeats are here too: the previous / next arrows over the stage,
// the strip of frames under it, and the one key layer that steps, plays and closes.

import { useEffect, useRef } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useKeys } from "../lib/keys.js";
import { defineKeys } from "../lib/keymap.js";
import { IconChevronLeft, IconChevronRight, IconX } from "../ui/icons.js";

// A click on the element itself, not on what it holds, closes: the scrim, the stage's margin.
export const closeOnSelf = (onClose) => (e) => { if (e.target === e.currentTarget) onClose(); };

// label: the viewer's accessible name. main: the stage column (a `.lbx-stage`, or an `.fsv-main`
// holding one with its bar and strip). The panel: `title` (with `titleTip`), `tools` before the
// close button, `tabs` under the head, children as the body, `foot` (with `footClass`) at the foot.
export function ViewerShell({ label, className = "", main, panelLabel, title, titleTip, tools = null, tabs = null, foot = null, footClass = "", onClose, children }) {
  return html`<div class=${"lbx-scrim" + (className ? " " + className : "")} role="dialog" aria-modal="true" aria-label=${label}
    onClick=${closeOnSelf(onClose)}>
    ${main}
    <aside class="lbx-panel" aria-label=${panelLabel || label}>
      <div class="lbx-head">
        <span class="lbx-title" title=${titleTip}>${title}</span>
        <span class="grow"></span>
        ${tools}
        <button type="button" class="icon-btn" aria-label="close" title="close (esc)" onClick=${onClose}><${IconX} size="md" /></button>
      </div>
      ${tabs}
      <div class="lbx-body">${children}</div>
      ${foot && html`<div class=${"lbx-foot" + (footClass ? " " + footClass : "")}>${foot}</div>`}
    </aside>
  </div>`;
}

// The previous and next arrows over a stage, for `index` of `last + 1`; `noun` names what they step.
export function StageNav({ index, last, onGo, noun = "image" }) {
  return html`
    <button type="button" class="btn tonal small lbx-nav prev" aria-label=${"previous " + noun}
      disabled=${index <= 0} onClick=${() => onGo(index - 1)}><${IconChevronLeft} size="lg" /></button>
    <button type="button" class="btn tonal small lbx-nav next" aria-label=${"next " + noun}
      disabled=${index >= last} onClick=${() => onGo(index + 1)}><${IconChevronRight} size="lg" /></button>`;
}

// What every viewer answers (the `viewer` scope of lib/keymap.js, listed in settings but fixed);
// each viewer declares its own keys in the same scope and answers them through `handle`.
defineKeys("viewer", {
  close: { keys: ["escape"], label: "close", fixed: true },
  step: { keys: ["arrowleft", "arrowright"], label: "previous, next", fixed: true },
  ends: { keys: ["home", "end"], label: "first, last", fixed: true, hint: false },
  play: { keys: ["space"], label: "play, pause", fixed: true },
});

// A viewer's keys, as one modal layer (nothing under it hears a key; Escape closes even from a
// field): left / right `step(-1 | 1)`, home and end, space `toggle()` (not on a focused button,
// which space presses), then `keys(event, key)` for the viewer's own, true when it took one.
export function useViewerKeys({ onClose, step = null, home = null, end = null, toggle = null, keys = null, active = true }) {
  useKeys((event, key) => {
    if (key === "escape") { onClose(); return true; }
    if (event.ctrlKey || event.metaKey || event.altKey) return false;
    const onControl = !!event.target && /^(BUTTON|A)$/.test(event.target.tagName);
    if (step && key === "arrowleft") step(-1);
    else if (step && key === "arrowright") step(1);
    else if (home && key === "home") home();
    else if (end && key === "end") end();
    else if (toggle && key === " " && !onControl) { event.preventDefault(); toggle(); }
    else return !!(keys && keys(event, key));
    return true;
  }, { modal: true, typing: "escape", active });
}

// Every frame as a small cell under the stage, the one shown marked; it scrolls to keep that one
// in view. `cell(at)` draws a cell's inside, `cellLabel(at)` names it, `cellClass` adds to `.fsv-cell`.
export function FrameStrip({ count, index, onPick, cell, cellLabel = (at) => `frame ${at + 1}`, cellClass = "", className = "", label = "frames" }) {
  const strip = useRef(null);
  useEffect(() => {
    const shown = strip.current && strip.current.children[index];
    if (shown) shown.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [index]);
  return html`<div class=${"fsv-strip" + (className ? " " + className : "")} ref=${strip} role="listbox" aria-label=${label}>
    ${Array.from({ length: count }, (_, at) => html`<button type="button" key=${at} role="option"
      aria-selected=${at === index} aria-label=${cellLabel(at)}
      class=${"fsv-cell" + (cellClass ? " " + cellClass : "") + (at === index ? " on" : "")} onClick=${() => onPick(at)}>
      ${cell(at)}</button>`)}
  </div>`;
}
