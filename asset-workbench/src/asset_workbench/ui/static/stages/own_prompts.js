"use strict";

// Prompts you write yourself, with no model involved: one at a time in a composer
// at the end of the list, or many at once by pasting a list. They go into the same
// batch as the writer's prompts, marked `yours` so a mixed batch stays readable.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "../ui/icons.js";

// A list number or bullet at the start of a line: "1. ", "2) ", "- ", "* ".
const LEAD = /^\s*(?:\d+[.)]|[-*•])\s+/;
const SHORT_WORDS = 3;

export const MODES = [["blank", "blank line"], ["lines", "one per line"], ["numbered", "numbered list"]];

// What a pasted block most likely is, so the common cases need no choosing.
export function detectMode(text) {
  const lines = text.split(/\r?\n/).filter((line) => line.trim());
  if (lines.filter((line) => LEAD.test(line)).length >= 2) return "numbered";
  if (/\n\s*\n/.test(text.trim())) return "blank";
  return "lines";
}

// The prompts in a pasted text. In "blank" mode a prompt may run over several lines,
// and in "numbered" mode a line without a number continues the one above it.
export function splitPasted(text, mode, strip = true) {
  const raw = text.replace(/\r\n/g, "\n");
  let items;
  if (mode === "blank") {
    items = raw.split(/\n\s*\n/).map((block) => block.split("\n").map((l) => l.trim()).filter(Boolean).join(" "));
  } else if (mode === "numbered") {
    items = [];
    for (const line of raw.split("\n")) {
      if (!line.trim()) continue;
      if (LEAD.test(line) || items.length === 0) items.push(line.trim());
      else items[items.length - 1] += " " + line.trim();
    }
  } else {
    items = raw.split("\n");
  }
  items = items.map((item) => item.trim()).filter(Boolean);
  return (strip ? items.map((item) => item.replace(LEAD, "").trim()) : items).filter(Boolean);
}

const same = (text) => text.toLowerCase().replace(/\s+/g, " ").trim();
export const wordCount = (text) => (text.trim() ? text.trim().split(/\s+/).length : 0);

// Each pasted prompt with what is wrong with it, if anything: `skip` ones are left
// out (already in the batch, or repeated above); `short` ones are kept with a warning.
export function review(items, rows) {
  const seen = new Map(rows.map((row) => [same(row.prompt), row.label]));
  return items.map((text) => {
    const key = same(text);
    const twin = seen.get(key);
    if (twin !== undefined) return { text, skip: true, note: `already in the batch (${twin}), skipped` };
    seen.set(key, "above");
    return { text, skip: false, note: wordCount(text) < SHORT_WORDS ? "very short; kept, but check it" : "" };
  });
}

// One prompt at a time. Enter adds it and opens the next, so a run of them can be
// typed without leaving the keyboard; Shift+Enter is a new line inside one.
export function Composer({ nextLabel, onAdd, onPaste, onClose }) {
  const [label, setLabel] = useState("");
  const [text, setText] = useState("");
  const [added, setAdded] = useState(0);
  const box = useRef(null);
  const top = useRef(null);
  useEffect(() => {
    top.current && top.current.scrollIntoView({ block: "nearest" });
    box.current && box.current.focus();
  }, []);

  const add = () => {
    if (!text.trim()) return;
    onAdd({ label: label.trim(), prompt: text.trim() });
    setLabel("");
    setText("");
    setAdded((n) => n + 1);
    box.current && box.current.focus();
  };
  // The button adds this one and is done; only Enter chains into the next.
  const addAndClose = () => { if (text.trim()) { add(); onClose(); } };
  const keys = (event) => {
    if (event.key === "Escape") { event.stopPropagation(); onClose(); }
    else if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); add(); }
  };

  return html`<div class="own-comp" ref=${top} role="group" aria-label="write your own prompt">
    <div class="own-fields">
      <label class="field own-label"><span>label (optional)</span>
        <input type="text" class="select text" value=${label} placeholder=${nextLabel}
          onInput=${(e) => setLabel(e.currentTarget.value)} onKeyDown=${keys} /></label>
      <label class="field own-text"><span>your prompt</span>
        <textarea ref=${box} rows="3" value=${text} onInput=${(e) => setText(e.currentTarget.value)} onKeyDown=${keys}
          placeholder="A 2D pixel art sprite of a deer, side view, carrying a lantern"></textarea></label>
    </div>
    <div class="own-foot">
      <span class="hint">${wordCount(text)} words · <kbd>Enter</kbd> adds and opens the next · <kbd>Shift+Enter</kbd> new line · <kbd>Esc</kbd> closes</span>
      ${added > 0 && html`<span class="hint own-count" role="status">${added} added</span>`}
      <span class="grow"></span>
      <button type="button" class="btn text small" onClick=${onPaste}>paste several at once →</button>
      <button type="button" class="btn tonal small" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled small" disabled=${!text.trim()} onClick=${addAndClose}>add prompt</button>
    </div>
  </div>`;
}

export function PasteDialog({ rows, onAdd, onClose }) {
  const [text, setText] = useState("");
  const [mode, setMode] = useState("lines");
  const [chosen, setChosen] = useState(false);
  const [strip, setStrip] = useState(true);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Until you pick one yourself, the way the text is split follows what was pasted.
  const used = chosen ? mode : detectMode(text);
  const found = review(splitPasted(text, used, strip), rows);
  const adding = found.filter((item) => !item.skip);
  const skipped = found.length - adding.length;

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide own-paste" role="dialog" aria-label="paste prompts">
      <div class="dialog-header"><span>Paste prompts<span class="dsc-step">added as they are, no model involved</span></span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button></div>
      <div class="dialog-body own-paste-body">
        <div class="own-paste-in">
          <label class="field"><span>paste or type them</span>
            <textarea rows="12" aria-label="prompts to paste" value=${text} autofocus
              onInput=${(e) => setText(e.currentTarget.value)}></textarea></label>
          <div class="dsc-lbl">how are they separated?</div>
          <div class="fseg" role="group" aria-label="how the prompts are separated">
            ${MODES.map(([id, name]) => html`<button type="button" key=${id} aria-pressed=${used === id}
              class=${used === id ? "on" : ""} onClick=${() => { setMode(id); setChosen(true); }}>${name}</button>`)}
          </div>
          <label class="own-strip"><input type="checkbox" checked=${strip} onChange=${(e) => setStrip(e.currentTarget.checked)} />
            remove leading numbers and bullets</label>
          ${!chosen && text.trim() && html`<span class="hint">detected: ${MODES.find(([id]) => id === used)[1]}</span>`}
        </div>
        <div class="own-paste-out" aria-label="what will be added">
          <div class="own-paste-head"><span class="dsc-lbl">what will be added</span>
            <span class="pcount">${adding.length} of ${found.length}</span></div>
          ${found.length === 0 && html`<p class="hint">nothing yet; paste a list on the left</p>`}
          ${found.map((item, i) => html`<div class=${"own-item" + (item.skip ? " skipped" : "")} key=${i}>
            <span class="mono">${i + 1}</span>
            <div><div class="own-item-text">${item.text}</div>
              ${item.note && html`<div class="hint own-note">${item.note}</div>`}</div></div>`)}
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">Added after your current ${rows.length}, marked <span class="yourtag">yours</span>. Nothing is sent to the writer.</span>
        <button class="btn tonal" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${adding.length === 0}
          onClick=${() => onAdd(adding.map((item) => ({ label: "", prompt: item.text })), skipped)}>
          add ${adding.length} prompt${adding.length === 1 ? "" : "s"}</button>
      </div>
    </div>
  </div>`;
}
