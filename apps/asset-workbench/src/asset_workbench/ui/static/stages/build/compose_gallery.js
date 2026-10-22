"use strict";

// The gallery tab of compose's source drawer: the project's renders and the library's pictures,
// several to pick, in the order they are picked. Compose is sprite-workbench's page and knows
// nothing of the gallery, so the host passes this in; each pick is {key, label, src} and compose
// uploads src, which keeps the layer when the gallery is cleared. It is the shared picker, inline.

import { html } from "../../lib/html.js";
import { isPicture } from "../../shared/pipeline_kind.js";
import * as api from "../../lib/api.js";
import { PickerBody } from "../../shared/picker.js";

const labelOf = (item) => (item.prompt || item.name || item.id || "picture").slice(0, 24);
// Compose keeps its own keys ("renders:id", "library:id"); the picker's are by source kind.
const composeKey = (img) => `${img.from === "render" ? "renders" : "library"}:${img.id}`;
const pickerKey = (key) => key.replace(/^renders:/, "render:");

export function ComposeGallery({ picked, onToggle }) {
  const keep = (img) => isPicture(img) && img.kind !== "animation";
  return html`<${PickerBody} inline place="picker.inline" places=${["renders", "library"]} keep=${keep} detail=${false} multi=${true}
    chosen=${[...picked].map(pickerKey)} empty=${{ renders: "nothing here yet", library: "nothing here yet" }}
    onClick=${(img) => onToggle({ key: composeKey(img), label: labelOf(img),
      src: (img.from === "render" ? api.generate.imageUrl : api.library.imageUrl)(img.id) })} />`;
}
