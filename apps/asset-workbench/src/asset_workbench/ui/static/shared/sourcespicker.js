"use strict";

// Choose several of the project's renders for a picture-to-video pipeline to start from,
// one clip prompt each. The order they are clicked in is the order the prompts are
// written in, so each tile wears its number. A clip or a track cannot be a first frame,
// and says so on its tile rather than being left out. It only picks: the caller holds
// the list (onUse) and decides what happens next.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { isPicture } from "./pipeline_kind.js";
import { PickerBody, PickerDialog } from "./picker.js";
import { plural } from "../lib/format.js";

const keyOfRender = (id) => "render:" + id;
const idOfKey = (key) => key.slice("render:".length);

export function SourcesPicker({ images, initial = [], onUse, onClose }) {
  const [chosen, setChosen] = useState(initial.filter((id) => images.some((i) => i.id === id)).map(keyOfRender));
  const [last, setLast] = useState(null);

  // Shift-click takes every picture between the last one clicked and this one, in view order.
  const click = (img, event, view) => {
    if (event.shiftKey && last) {
      const from = view.findIndex((i) => i.key === last);
      const to = view.findIndex((i) => i.key === img.key);
      if (from >= 0 && to >= 0) {
        const range = view.slice(Math.min(from, to), Math.max(from, to) + 1).filter(isPicture).map((i) => i.key);
        setChosen((now) => [...now, ...range.filter((key) => !now.includes(key))]);
        setLast(img.key);
        return;
      }
    }
    setChosen((now) => (now.includes(img.key) ? now.filter((key) => key !== img.key) : [...now, img.key]));
    setLast(img.key);
  };
  const n = chosen.length;

  return html`<${PickerDialog} title="choose source pictures" hint="this project's renders · the order you click is the prompt order"
      className="sources-picker" onClose=${onClose}
      footer=${html`<span><b>${n} chosen</b> <span class="hint">· click again to drop · shift-click a range</span></span>
        <span class="grow"></span>
        <button class="btn tonal" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${n === 0} onClick=${() => onUse(chosen.map(idOfKey))}>
          ${n === 0 ? "choose pictures" : `use ${plural(n, "picture")}`}</button>`}>
    <${PickerBody} places=${["renders"]} given=${{ renders: [...images].reverse() }} multi=${true} chosen=${chosen} onClick=${click}
      refuse=${(img) => (isPicture(img) ? null : "a clip cannot start a clip; pictures only")}
      empty=${{ renders: "the gallery is empty; render some pictures with an image pipeline first" }} />
  </${PickerDialog}>`;
}
