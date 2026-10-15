"use strict";

// "New set…" in the set bar: the four ways to a frame set, behind one button, so the bar
// over every build page holds the set and not a row of doors. Each door opens the sheet it
// always did (import, the gallery, the mirrored copy); this only chooses.

import { useLayoutEffect } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { IconX } from "../../ui/icons.js";

// `set` is the open set's name, or null; `onChoose(door)` is "folder", "video", "renders"
// or "mirror".
export function NewSetSheet({ set, onChoose, onClose }) {
  // Listening from the first paint, so an Escape pressed the moment the sheet opens closes it.
  useLayoutEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const doors = [
    ["folder", "from a folder of images", "every image in it, in natural order"],
    ["video", "from a video", "decoded into frames"],
    ["renders", "from your renders", "choose kept renders in the gallery"],
    ["mirror", set ? `mirrored copy of ${set}` : "mirrored copy", "the open set flipped, as a set of its own"],
  ];
  return html`<div class="dialog-scrim" onClick=${(e) => { if (e.target === e.currentTarget) onClose(); }}>
    <div class="dialog" role="dialog" aria-label="new frame set">
      <div class="dialog-header">
        <span>a new frame set</span>
        <button class="icon-btn" title="close" aria-label="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body newset-doors">
        ${doors.map(([id, label, hint]) => html`<button type="button" key=${id} class="newset-door"
          disabled=${id === "mirror" && !set} onClick=${() => onChoose(id)}>
          <b>${label}</b><span>${hint}</span>
        </button>`)}
      </div>
    </div>
  </div>`;
}
