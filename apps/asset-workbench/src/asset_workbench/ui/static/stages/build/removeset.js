"use strict";

// "Remove set…" in the set bar's "this set" menu: says what would go before it goes. The
// counts come from GET /build/frames/footprint when the sheet opens; nothing is deleted
// until the red button (DELETE /build/frames/sets/<name>).

import { useEffect, useLayoutEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { useBanner } from "../../ui/banner.js";
import { IconX } from "../../ui/icons.js";
import * as api from "../../lib/api.js";

const ROWS = [
  ["frames", "frames"],
  ["picks", "picks"],
  ["cutouts", "cutouts"],
  ["sheets", "sprite sheet"],
  ["animations", "animation"],
];

// `set` is the set to remove, `onDone(result)` hears what was deleted.
export function RemoveSheet({ set, onClose, onDone }) {
  const showBanner = useBanner();
  const [found, setFound] = useState(null);
  const [busy, setBusy] = useState(false);

  // Listening from the first paint, so an Escape pressed the moment the sheet opens closes it.
  useLayoutEffect(() => {
    const onKey = (event) => { if (event.key === "Escape" && !busy) onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  useEffect(() => {
    let current = true;
    api.build.footprint(set)
      .then((data) => { if (current) setFound(data); })
      .catch((e) => { if (current) { showBanner(e, true); onClose(); } });
    return () => { current = false; };
  }, [set]);

  const remove = () => {
    setBusy(true);
    api.build.remove(set)
      .then(onDone)
      .catch((e) => { showBanner(e, true); setBusy(false); });
  };
  const children = found ? found.made_from : [];
  return html`<div class="dialog-scrim" onClick=${(e) => { if (e.target === e.currentTarget && !busy) onClose(); }}>
    <div class="dialog" role="dialog" aria-label="remove frame set">
      <div class="dialog-header">
        <span>Remove ${set}?</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body remove-body">
        <p>This deletes the set and everything built from it:</p>
        <table class="remove-counts" aria-label="what is deleted">
          <tbody>
            ${ROWS.map(([key, label]) => html`<tr key=${key}><td>${label}</td><td class="num">${found ? found[key] : "…"}</td></tr>`)}
          </tbody>
        </table>
        <p class="hint">Sheets and animations already saved to the library stay. ${children.length > 0
          ? `${children.join(", ")} ${children.length === 1 ? "was" : "were"} made from this set and keep${children.length === 1 ? "s" : ""} working; the “↩ from” button goes away. `
          : ""}The renders the frames came from are not touched.</p>
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn tonal" onClick=${onClose}>cancel</button>
        <button type="button" class="btn danger" autofocus disabled=${busy || !found} onClick=${remove}>${busy ? "removing…" : "remove set"}</button>
      </div>
    </div>
  </div>`;
}
