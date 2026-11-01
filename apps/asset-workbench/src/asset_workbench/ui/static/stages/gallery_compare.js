"use strict";

// Compare: two to four selected renders side by side, opened from the gallery's bulk bar.
// "side by side" gives each its own column with keep and star, its seed, and its
// prompt with the words the others do not share marked. "overlaid" lays two pictures over
// each other -- a slider, a flicker, or their difference -- for variants too close to tell
// apart side by side; B steps through the rest of the selection.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Segmented } from "../ui/toggles.js";
import { KeyHints } from "../ui/key_hints.js";
import { IconCheck } from "../ui/icons.js";
import { isPicture } from "../shared/pipeline_kind.js";
import { Media } from "../shared/media.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { isTyping } from "../lib/keys.js";
import { defineKeys, handle, useKeymap } from "../lib/keymap.js";

// The compare view's keys (lib/keymap.js): the columns' first, the flicker's pause, and Escape.
defineKeys("compare", {
  focus: { keys: ["arrowleft", "arrowright"], label: "focus a column", fixed: true },
  keep: { keys: ["k"], label: "keep" },
  star: { keys: ["s"], label: "star" },
  drop: { keys: ["x"], label: "drop it from the comparison" },
  pause: { keys: ["space"], label: "pause the flicker" },
  close: { keys: ["escape"], label: "back to assets, selection kept", fixed: true },
});
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { clamp } from "../lib/format.js";
import { indexById } from "../lib/collections.js";
import { StarButton } from "../shared/star_button.js";

const COMPARE_MIN = 2;
const COMPARE_MAX = 4;

// A prompt cut into words and what lies between them, each word marked when some other
// prompt in the comparison lacks it. Case and punctuation do not count as a difference.
const norm = (word) => word.toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");
function promptParts(prompt, others) {
  const sets = others.map((text) => new Set((text || "").split(/\s+/).map(norm).filter(Boolean)));
  return (prompt || "").split(/(\s+)/).filter((part) => part !== "").map((part) => {
    const word = norm(part);
    return { text: part, differs: !!word && sets.some((set) => !set.has(word)) };
  });
}

function Prompt({ item, items }) {
  const others = items.filter((other) => other.id !== item.id).map((other) => other.prompt);
  return html`<p class="cmp-prompt">${promptParts(item.prompt, others).map((part, i) =>
    part.differs ? html`<mark key=${i}>${part.text}</mark>` : part.text)}</p>`;
}

function KeepButton({ kept, onClick, label }) {
  return html`<button type="button" class=${"btn small " + (kept ? "tonal on" : "filled")} aria-pressed=${kept}
    onClick=${onClick}>${kept ? html`<${IconCheck} size="sm" /> kept` : label || "keep"}</button>`;
}

function Columns({ items, focus, setFocus, kept, onKeep, onStar, onDrop }) {
  return html`<div class="cmp-cols" style=${`grid-template-columns: repeat(${items.length}, minmax(0, 1fr))`}>
    ${items.map((item, i) => html`<section key=${item.id} class=${"cmp-col" + (i === focus ? " focus" : "")}
        aria-label=${`render ${i + 1}, seed ${item.seed}`} onClick=${() => setFocus(i)}>
      <div class="cmp-media"><${Media} item=${item} src=${item.src || api.generate.imageUrl(item.id)} className="cmp-img" /></div>
      <${Prompt} item=${item} items=${items} />
      <div class="cmp-actions">
        <span class="mono hint">seed ${item.seed}</span>
        <span class="grow"></span>
        <${StarButton} inline on=${!!item.starred} label=${"render " + (i + 1)} onClick=${() => onStar(item)} />
        ${items.length > COMPARE_MIN && html`<button type="button" class="btn text small"
          onClick=${(e) => { e.stopPropagation(); onDrop(item); }}>remove</button>`}
        <${KeepButton} kept=${kept.has(item.id)} onClick=${() => onKeep(item, !kept.has(item.id))} />
      </div>
    </section>`)}
  </div>`;
}

const VIEWS = [
  ["slider", "drag the line: A on the left, B on the right"],
  ["flicker", "A and B swap twice a second; space pauses"],
  ["difference", "where A and B differ is lit, the rest is dark"],
];

function Overlay({ items, kept, onKeep }) {
  const [view, setView] = usePref("compare.view", "slider", { valid: (v) => VIEWS.some(([id]) => id === v) });
  const [split, setSplit] = useState(50);
  const [b, setB] = useState(1);
  const [showB, setShowB] = useState(false);
  const [paused, setPaused] = useState(false);
  const box = useRef(null);
  const a = items[0];
  const other = items[Math.min(b, items.length - 1)];

  useEffect(() => {
    if (view !== "flicker" || paused) return undefined;
    const timer = setInterval(() => setShowB((on) => !on), 500);
    return () => clearInterval(timer);
  }, [view, paused]);
  useKeymap("compare", {
    pause: (event) => {
      if (view !== "flicker") return false;
      event.preventDefault();
      setPaused((p) => !p);
    },
  });

  const drag = (event) => {
    if (!box.current || (event.type === "pointermove" && event.buttons !== 1)) return;
    const rect = box.current.getBoundingClientRect();
    setSplit(Math.round(clamp(((event.clientX - rect.left) / rect.width) * 100, 0, 100)));
  };
  const nextB = () => setB((at) => (at + 1 < items.length ? at + 1 : 1));
  const src = (item) => item.src || api.generate.imageUrl(item.id);

  return html`<div class="cmp-overlay">
    <div class=${"cmp-stack " + view} ref=${box} onPointerDown=${view === "slider" ? drag : undefined}
      onPointerMove=${view === "slider" ? drag : undefined}>
      <img class="cmp-layer" src=${src(a)} alt=${"A: " + (a.prompt || "")} />
      ${view === "slider" && html`<img class="cmp-layer" src=${src(other)} alt=${"B: " + (other.prompt || "")}
        style=${`clip-path: inset(0 0 0 ${split}%)`} />
        <div class="cmp-split" style=${`left: ${split}%`}></div>`}
      ${view === "flicker" && showB && html`<img class="cmp-layer" src=${src(other)} alt=${"B: " + (other.prompt || "")} />`}
      ${view === "difference" && html`<img class="cmp-layer diff" src=${src(other)} alt=${"B: " + (other.prompt || "")} />`}
      <span class="cmp-tag a">A · seed ${a.seed}</span>
      <span class="cmp-tag b">${view === "flicker" ? (showB ? "B" : "A") + " showing" : `B · seed ${other.seed}`}</span>
    </div>
    <div class="cmp-side">
      <${Segmented} label="overlay view" value=${view} onChange=${setView} options=${VIEWS.map(([id]) => [id, id])} />
      <p class="hint">${VIEWS.find(([id]) => id === view)[1]}${view === "flicker" && paused ? " (paused)" : ""}</p>
      ${view === "slider" && html`<label class="cmp-range">split
        <input type="range" min="0" max="100" value=${split} aria-label="split between A and B"
          onInput=${(e) => setSplit(Number(e.currentTarget.value))} /></label>`}
      ${[["A", a, items], ["B", other, items]].map(([name, item]) => html`<div class="cmp-card" key=${name}>
        <b>${name}</b> <span class="mono hint">seed ${item.seed}</span>
        <${Prompt} item=${item} items=${[a, other]} />
      </div>`)}
      <div class="cmp-actions">
        <${KeepButton} kept=${kept.has(a.id)} label="keep A" onClick=${() => onKeep(a, !kept.has(a.id))} />
        <${KeepButton} kept=${kept.has(other.id)} label="keep B" onClick=${() => onKeep(other, !kept.has(other.id))} />
        <span class="grow"></span>
        ${items.length > 2 && html`<button type="button" class="btn tonal small" onClick=${nextB}>next B</button>`}
      </div>
    </div>
  </div>`;
}

// items: the renders to compare (2 to 4); kept: the gallery's kept ids; onKeep(item, keep)
// and onStar(item) change them where the gallery would.
export function CompareView({ items: initial, kept, onKeep, onStar, onClose }) {
  const [ids, setIds] = useState(() => initial.slice(0, COMPARE_MAX).map((item) => item.id));
  const [chosenMode, setMode] = usePref("compare.mode", "columns", { valid: (m) => m === "columns" || m === "overlay" });
  const [focus, setFocus] = useState(0);
  // The latest marks come in through `initial`; the comparison keeps its own order and members.
  const byId = indexById(initial);
  const items = ids.map((id) => byId.get(id)).filter(Boolean);
  const pictures = items.every(isPicture);
  // Overlaid was remembered from pictures; clips are only ever side by side.
  const mode = pictures ? chosenMode : "columns";
  const drop = (item) => {
    setIds((now) => (now.length > COMPARE_MIN ? now.filter((id) => id !== item.id) : now));
    setFocus((at) => clamp(at, 0, items.length - 2));
  };

  // The Dialog is a modal layer: the gallery under it hears nothing; Escape closes even from a field.
  const own = handle("compare", {
    focus: (event, key) => setFocus((at) => (key === "arrowleft" ? Math.max(0, at - 1) : Math.min(items.length - 1, at + 1))),
    keep: () => (items[focus] ? onKeep(items[focus], !kept.has(items[focus].id)) : false),
    star: () => (items[focus] ? onStar(items[focus]) : false),
    drop: () => (items[focus] ? drop(items[focus]) : false),
  });
  const onKey = (event, key) => {
    if (key === "escape" || isTyping(event)) return false;
    if (event.ctrlKey || event.metaKey || event.altKey || mode !== "columns") return false;
    return own(event, key);
  };

  return html`<${Dialog} label=${`compare ${items.length} renders`} scrimClass="cmp-scrim" className="cmp-shell" onClose=${onClose} onKey=${onKey}>
      <${DialogHeader} title=${`compare ${items.length} renders`} onClose=${onClose}>
        <span class="grow"></span>
        <${Segmented} label="compare as" value=${mode} onChange=${setMode} options=${[["columns", "side by side"],
          { value: "overlay", label: "overlaid", disabled: !pictures, title: !pictures ? "only pictures can be laid over each other" : "" }]} />
      <//>
      ${mode === "columns"
        ? html`<${Columns} items=${items} focus=${focus} setFocus=${setFocus} kept=${kept}
            onKeep=${onKeep} onStar=${onStar} onDrop=${drop} />`
        : html`<${Overlay} items=${items} kept=${kept} onKeep=${onKeep} />`}
      <${KeyHints} className="cmp-keys" scope="compare" only=${mode === "columns" ? ["focus", "keep", "star", "drop", "close"] : ["pause", "close"]} />
  <//>`;
}
