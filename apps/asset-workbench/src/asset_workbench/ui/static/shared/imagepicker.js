"use strict";

// Choose one image from the project's gallery, for a workflow that starts from a
// picture. It only picks: the caller holds the choice and says what happens next. A click
// picks and closes. The grid, the filters and the prompt pane are the shared picker (picker.js).

import { html } from "../lib/html.js";
import { PickerBody, PickerDialog } from "./picker.js";

export function ImagePicker({ images, title, current, onPick, onClose }) {
  return html`<${PickerDialog} title=${title} onClose=${onClose}>
    <${PickerBody} places=${["renders"]} given=${{ renders: images }} chosen=${current ? ["render:" + current] : []}
      onClick=${(img) => onPick(img.id)}
      empty=${{ renders: "the gallery is empty; render something first, then come back" }} />
  </${PickerDialog}>`;
}
