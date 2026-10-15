"use strict";

// "Mirrored copy…" in the set bar: the open frame set flipped into a set of its own, so a
// walk facing right gets its left-facing twin without rendering it again. The copy opens,
// with picks, cutouts and sheets of its own (POST /build/frames/mirror).

import { useLayoutEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { Switch, TextField } from "../../ui/components.js";
import { IconX } from "../../ui/icons.js";
import * as api from "../../lib/api.js";
import { usePref } from "../../lib/prefs.js";

const FLIPS = [
  ["horizontal", "left ↔ right", "-left"],
  ["vertical", "upside down", "-flipped"],
];

// `set` is the open set's name, `taken` the names already used, `onDone(result)` the opened copy.
export function MirrorSheet({ set, taken, onClose, onDone }) {
  const showBanner = useBanner();
  const [flip, setFlip] = usePref("mirror.flip", "horizontal", { valid: (f) => FLIPS.some(([id]) => id === f) });
  const [name, setName] = useState(() => set + FLIPS.find(([id]) => id === flip)[2]);
  const [edited, setEdited] = useState(false);
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);

  // Listening from the first paint, so an Escape pressed the moment the sheet opens closes it.
  useLayoutEffect(() => {
    const onKey = (event) => { if (event.key === "Escape" && !busy) onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  const choose = (id, suffix) => {
    setFlip(id);
    // A name typed by hand stays; the suggested one follows the flip.
    if (!edited) setName(`${set}${suffix}`);
  };
  const clash = taken.has(name.trim());
  const make = () => {
    setBusy(true);
    api.build.mirror({ name: name.trim(), flip, mode: clash && replace ? "replace" : "new" })
      .then(onDone)
      .catch((e) => showBanner(e, true))
      .finally(() => setBusy(false));
  };

  return html`<div class="dialog-scrim" onClick=${(e) => { if (e.target === e.currentTarget && !busy) onClose(); }}>
    <div class="dialog" role="dialog" aria-label="mirrored copy">
      <div class="dialog-header">
        <span>a mirrored copy of ${set}</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body mirror-body">
        <div class="fseg" role="group" aria-label="flip">
          ${FLIPS.map(([id, label, suffix]) => html`<button type="button" key=${id} class=${flip === id ? "on" : ""}
            aria-pressed=${flip === id} onClick=${() => choose(id, suffix)}>${label}</button>`)}
        </div>
        <${TextField} label="new frame set" title="the mirrored copy's name" value=${name}
          onInput=${(e) => { setName(e.currentTarget.value); setEdited(true); }} />
        ${clash && html`<${Switch} label=${`replace the set called ${name.trim()}`}
          title="the old set stays until the new one is complete"
          checked=${replace} onChange=${(e) => setReplace(e.currentTarget.checked)} />`}
        <p class="hint">Every frame is flipped and keeps its render, seed, prompt and marks. The copy
          opens with picks, cutouts and sheets of its own; ${set} is left as it is.</p>
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn tonal" onClick=${onClose}>cancel</button>
        <button type="button" class="btn filled" disabled=${busy || !name.trim() || (clash && !replace)}
          title=${clash && !replace ? "that name is taken; pick another or replace it" : ""}
          onClick=${make}>${busy ? "mirroring…" : `make ${name.trim() || "it"}`}</button>
      </div>
    </div>
  </div>`;
}
