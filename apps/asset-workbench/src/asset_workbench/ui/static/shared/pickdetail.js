"use strict";

// What a picture was made from, where one is chosen: two lines of its prompt under a tile,
// and a pane beside the grid with the whole prompt of the one pointed at. For a clip, the
// picture's prompt is what its clip prompt is written from, so it is worth reading first.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { copyText } from "../lib/download.js";
import { IconCopy } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { Thumb, renderRef } from "./thumb.js";

export function PickCaption({ img }) {
  return html`<span class="pk-cap">${img.prompt || "no prompt"}</span>`;
}

// `img` is the picture pointed at (hovered or focused), else the last one clicked.
export function PickDetail({ img, hint = "point at a picture to read the prompt it was made from" }) {
  const [copied, setCopied] = useState(null);
  if (!img) return html`<aside class="pick-detail empty" aria-label="the picture's prompt"><p class="hint">${hint}</p></aside>`;
  const copy = async () => {
    if (await copyText(img.prompt || "")) setCopied(img.id);
  };
  return html`<aside class="pick-detail" aria-label="the picture's prompt">
    <${Thumb} item=${renderRef(img.id)} w=${320} lazy=${false} />
    <div class="pick-detail-head">
      ${img.prompt_index != null && html`<span class="mono">prompt ${String(img.prompt_index + 1).padStart(2, "0")}</span>`}
      ${img.seed != null && html`<span class="mono">seed ${img.seed}</span>`}
      <span class="grow"></span>
      ${img.prompt && html`<button type="button" class="btn text small" onClick=${copy}>
        <${IconCopy} size=${12} /> ${copied === img.id ? "copied" : "copy"}</button>`}
    </div>
    <p class="pick-detail-prompt">${img.prompt || "This picture has no prompt; it is described before its clip prompt is written."}</p>
  </aside>`;
}

// The picture a pane follows: the one pointed at, else the last one clicked.
export function usePointed(images) {
  const [pointed, setPointed] = useState(null);
  const [clicked, setClicked] = useState(null);
  const shown = images.find((i) => i.id === (pointed || clicked)) || null;
  const handlers = (id) => ({
    onMouseEnter: () => setPointed(id), onMouseLeave: () => setPointed(null),
    onFocus: () => setPointed(id), onBlur: () => setPointed(null),
  });
  return { shown, handlers, clicked: setClicked };
}
