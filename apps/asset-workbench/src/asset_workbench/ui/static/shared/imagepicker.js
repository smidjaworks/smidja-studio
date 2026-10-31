"use strict";

// Choose one image from the project's gallery, for a workflow that starts from a
// picture. It only picks: the caller holds the choice and says what happens next. A click
// picks and closes. The grid, the filters and the prompt pane are the shared picker (picker.js).
// A caller that can keep a picture which is not a render (generate's source image) passes
// `onLibrary(item)` and `onTake(file)`, and the library and from-disk tabs are offered too.

import { html } from "../lib/html.js";
import { PickerBody, PickerDialog } from "./picker.js";
import { isPicture } from "./pipeline_kind.js";

// A library picture to start from: not a clip, a track or an animation.
export const isStartPicture = (item) => isPicture(item) && item.kind !== "animation";

export function ImagePicker({ images, title, current, onPick, onLibrary = null, onTake = null, onClose }) {
  const wide = !!(onLibrary && onTake);
  return html`<${PickerDialog} title=${title} onClose=${onClose}>
    <${PickerBody} places=${wide ? ["renders", "library", "disk"] : ["renders"]} given=${{ renders: images }}
      keep=${wide ? (img) => img.from !== "library" || isStartPicture(img) : null}
      chosen=${current && !String(current).startsWith("ref:") ? ["render:" + current] : []}
      onClick=${(img) => (img.from === "library" ? onLibrary(img) : onPick(img.id))} onTake=${wide ? onTake : null}
      empty=${{ renders: "no renders yet; render something first, then come back", library: "nothing kept in assets yet" }} />
  </${PickerDialog}>`;
}
