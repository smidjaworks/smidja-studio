"use strict";

// Choose several pictures for a picture-to-video pipeline to start from, one clip prompt each.
// The order they are clicked in is the order the prompts are written in, so each tile wears its
// number. A clip or a track cannot be a first frame, and says so on its tile rather than being
// left out. Given `keep` (shared/kept_sources.js), library pictures and files from disk can be
// chosen too: they are kept in the project and chosen by their `ref:` id. It only picks: the
// caller holds the list (onUse, source ids in order) and decides what happens next.

import { useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { isPicture } from "./pipeline_kind.js";
import { isStartPicture } from "./imagepicker.js";
import { isKeptId } from "./kept_sources.js";
import { PickerBody, PickerDialog } from "./picker.js";
import { plural } from "../lib/format.js";

// A choice is {key, id}: the tile's key in the picker (a library picture's own key, so its tile
// wears its number) and the source id sent on (a render's id, or a kept picture's `ref:` id).
const ofRender = (id) => ({ key: "render:" + id, id });

export function SourcesPicker({ images, initial = [], keep = null, onUse, onClose, onError = () => {} }) {
  const [chosen, setChosen] = useState(initial
    .filter((id) => isKeptId(id) || images.some((i) => i.id === id))
    .map((id) => (isKeptId(id) ? { key: id, id } : ofRender(id))));
  const [last, setLast] = useState(null);
  const keys = chosen.map((c) => c.key);
  const toggle = (choice) => setChosen((now) => (now.some((c) => c.key === choice.key)
    ? now.filter((c) => c.key !== choice.key) : [...now, choice]));

  // Shift-click takes every picture between the last one clicked and this one, in view order.
  const click = (img, event, view) => {
    if (img.from === "library") {
      if (keys.includes(img.key)) toggle({ key: img.key });
      else keep.keepLibrary(img).then((pic) => toggle({ key: img.key, id: pic.id })).catch(onError);
      setLast(null);
      return;
    }
    if (event.shiftKey && last) {
      const from = view.findIndex((i) => i.key === last);
      const to = view.findIndex((i) => i.key === img.key);
      if (from >= 0 && to >= 0) {
        const range = view.slice(Math.min(from, to), Math.max(from, to) + 1).filter(isPicture).map((i) => ofRender(i.id));
        setChosen((now) => [...now, ...range.filter((c) => !now.some((n) => n.key === c.key))]);
        setLast(img.key);
        return;
      }
    }
    toggle(ofRender(img.id));
    setLast(img.key);
  };
  // Files are kept one after another, so several chosen at once stay in the order they were given.
  const line = useRef(Promise.resolve());
  const take = (file) => {
    if (!file) return;
    line.current = line.current.then(() => keep.keepFile(file)
      .then((pic) => setChosen((now) => (now.some((c) => c.key === pic.id) ? now : [...now, { key: pic.id, id: pic.id, label: pic.label }])))
      .catch(onError));
  };
  const fromDisk = chosen.filter((c) => c.key.startsWith("ref:"));
  const n = chosen.length;

  return html`<${PickerDialog} title="choose source pictures"
      hint=${(keep ? "renders, library or files from disk" : "this project's renders") + " · the order you click is the prompt order"}
      className="sources-picker" onClose=${onClose}
      footer=${html`<span><b>${n} chosen</b>${fromDisk.length > 0 && html` <span class="hint">· ${fromDisk.length} from disk</span>`}
          <span class="hint">· click again to take it out · shift-click a range</span></span>
        <span class="grow"></span>
        <button class="btn text" onClick=${onClose}>cancel</button>
        <button class="btn filled" disabled=${n === 0} onClick=${() => onUse(chosen.map((c) => c.id))}>
          ${n === 0 ? "choose pictures…" : `use ${plural(n, "picture")}`}</button>`}>
    <${PickerBody} places=${keep ? ["renders", "library", "disk"] : ["renders"]} given=${{ renders: [...images].reverse() }}
      multi=${true} chosen=${keys} onClick=${click} onTake=${keep ? take : null}
      keep=${keep ? (img) => img.from !== "library" || isStartPicture(img) : null}
      refuse=${(img) => (img.from === "library" || isPicture(img) ? null : "a clip cannot start a clip; pictures only")}
      empty=${{ renders: "the gallery is empty; render some pictures with an image pipeline first", library: "the library is empty" }} />
  </${PickerDialog}>`;
}
