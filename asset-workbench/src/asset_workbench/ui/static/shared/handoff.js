"use strict";

// "Build sprites": the hand-off from the make half to the build half. The
// renders chosen in the gallery are copied into a frame set (the renders
// themselves are never touched), and the build page opens on it. This sheet
// names the set, orders its frames, says what will arrive, and chooses where
// to land.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { IconStar, IconX } from "../ui/icons.js";
import * as api from "../lib/api.js";

const ORDERS = [
  { id: "prompt", label: "prompt order", hint: "the order the prompts were written in" },
  { id: "seed", label: "seed", hint: "lowest seed first" },
  { id: "given", label: "as selected", hint: "the order they are in the gallery" },
];
const THEN = [
  { id: "pick", title: "Pick frames", body: "Every frame, ready to thin out near-duplicates. For a walk cycle." },
  { id: "edit", title: "Cut out", body: "Straight to edit, to key out the background. For a single character or item." },
  { id: "pack", title: "Pack as a set", body: "Skips pick and edit. For tiles and icons already on a flat background." },
];
const MODES = [
  { id: "new", label: "new set" },
  { id: "add", label: "add to it" },
  { id: "replace", label: "replace it" },
];

// The frames in the order the set will hold them, as the server will order them.
export function ordered(images, order) {
  const big = Number.MAX_SAFE_INTEGER;
  const copy = [...images];
  if (order === "prompt") {
    copy.sort((a, b) => (a.prompt_index ?? big) - (b.prompt_index ?? big) || (a.seed ?? big) - (b.seed ?? big));
  } else if (order === "seed") {
    copy.sort((a, b) => (a.seed ?? big) - (b.seed ?? big));
  }
  return copy;
}

// "2 of 6 are 768 x 1024 ..." when the renders were not all the same size, else "".
export function sizeNote(images) {
  const sizes = new Map();
  for (const image of images) {
    const { width, height } = image.params || {};
    if (!width || !height) continue;
    const key = `${width}x${height}`;
    sizes.set(key, (sizes.get(key) || 0) + 1);
  }
  if (sizes.size < 2) return "";
  const parts = [...sizes.entries()].sort((a, b) => b[1] - a[1]).map(([size, n]) => `${n} are ${size.replace("x", "×")}`);
  return `${parts.join(" and ")}. They are copied as they are; pack and animate will place them as they can.`;
}

// A name that is free: "frames", or "frames-2", ... when those are taken.
function suggestion(taken) {
  if (!taken.has("frames")) return "frames";
  for (let n = 2; ; n += 1) if (!taken.has(`frames-${n}`)) return `frames-${n}`;
}

export function BuildSheet({ images, onClose, onBuilt }) {
  const showBanner = useBanner();
  const [sets, setSets] = useState(null);
  const [name, setName] = useState("");
  const [order, setOrder] = useState("prompt");
  const [mode, setMode] = useState("new");
  const [then, setThen] = useState("pick");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    api.build
      .sets()
      .then((d) => {
        const names = new Set(d.sets.map((s) => s.name));
        setSets(names);
        setName((current) => current || suggestion(names));
      })
      .catch((e) => { setSets(new Set()); setName("frames"); showBanner(e, true); });
  }, []);

  const frames = ordered(images, order);
  const clean = name.trim();
  const taken = sets !== null && sets.has(clean);
  const note = sizeNote(images);
  const blocked = busy || !clean || (taken && mode === "new");

  const submit = () => {
    setBusy(true);
    setProblem("");
    api.build
      .make({ render_ids: frames.map((f) => f.id), name: clean, order, mode })
      .then((result) => onBuilt(result, then))
      .catch((e) => { setProblem(e.message); setBusy(false); });
  };

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog wide" role="dialog" aria-label="build sprites">
      <div class="dialog-header">
        <span>build sprites from ${images.length} image${images.length === 1 ? "" : "s"}</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body handoff">
        <div class="handoff-main">
          <label class="handoff-field"><span class="cap">frame set name</span>
            <input class="select text" aria-label="frame set name" value=${name} maxlength="64"
              onInput=${(e) => setName(e.currentTarget.value)} />
            <span class=${"handoff-free" + (taken ? " taken" : "")}>${sets === null ? "" : taken ? "taken" : "free"}</span>
          </label>

          <div class="handoff-field"><span class="cap">order</span>
            <div class="handoff-choices" role="group" aria-label="order">
              ${ORDERS.map((o) => html`<button type="button" key=${o.id} title=${o.hint}
                class=${"fchip" + (order === o.id ? " on" : "")} aria-pressed=${order === o.id}
                onClick=${() => setOrder(o.id)}>${o.label}</button>`)}
            </div>
          </div>

          <div class="handoff-field"><span class="cap">arrives as frames</span>
            <ol class="handoff-frames">
              ${frames.map((image, i) => html`<li key=${image.id}>
                <img loading="lazy" alt="" src=${api.generate.thumbUrl(image.id, 96)} />
                <div class="handoff-frame-text">
                  <span class="mono">frame_${String(i).padStart(3, "0")}</span>
                  <span class="hint" title=${image.prompt}>${image.prompt}</span>
                </div>
                <span class="mono hint">seed ${image.seed}</span>
                ${image.starred ? html`<${IconStar} size=${12} filled=${true} />` : html`<span class="handoff-nostar"></span>`}
              </li>`)}
            </ol>
          </div>

          ${note && html`<div class="handoff-note"><b>note</b> ${note}</div>`}
          ${problem && html`<div class="handoff-note error" role="alert">${problem}</div>`}
        </div>

        <div class="handoff-side">
          <span class="cap">then open</span>
          ${THEN.map((t) => html`<button type="button" key=${t.id}
            class=${"handoff-opt" + (then === t.id ? " on" : "")} aria-pressed=${then === t.id}
            onClick=${() => setThen(t.id)}>
            <b>${t.title}</b><span>${t.body}</span></button>`)}
          <span class="cap">if the name is used</span>
          <div class="handoff-choices" role="group" aria-label="if the name is used">
            ${MODES.map((m) => html`<button type="button" key=${m.id}
              class=${"fchip" + (mode === m.id ? " on" : "")} aria-pressed=${mode === m.id}
              onClick=${() => setMode(m.id)}>${m.label}</button>`)}
          </div>
          <span class="hint">Copies go to <span class="mono">frames/${clean || "…"}/</span> in this project. The renders stay where they are.${
            mode === "replace" && taken ? " The old set is kept until the new one is complete." : ""}</span>
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">${taken && mode === "new" ? "that name is taken: pick add or replace, or another name" : ""}</span>
        <button class="btn text" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${blocked} onClick=${submit}>
          ${busy ? "building…" : `build and open ${then}`}</button>
      </div>
    </div>
  </div>`;
}
