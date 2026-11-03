"use strict";

// Compose's source drawer: where a layer's pictures come from. Four tabs -- the animations of
// the project's saved sheets (played at their own timing), the host's gallery (a component the
// host passes in, since the gallery is not this library's), the project's frame sets with their
// first frame shown, and files from disk -- and one button that adds the layer. It only
// collects the choice; the stage turns it into a layer (and uploads pictures first).

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { dragsFiles } from "../../lib/hooks.js";
import { EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import * as api from "./api.js";
import { FrameStrip } from "./compose_strip.js";
import { sourceLabel } from "./compose_model.js";
import { plural } from "../../lib/format.js";
import { Select } from "../../ui/select.js";
import { Tabs } from "../../ui/tabs.js";

const TABS = [["sheets", "sheets"], ["gallery", "assets"], ["sets", "frame sets"], ["file", "file"]];

// The image files in a drop or a file input, as picks the drawer lists.
export const filesOf = (list) =>
  [...list].filter((f) => f.type.startsWith("image/")).map((f) => ({ key: `f:${f.name}:${f.size}`, label: f.name, src: f }));

// "6 · 10 fps", "1 · still": a sheet animation's frames and pace, as its row says them.
export function pace({ count, ms }) {
  if (count < 2 || !ms) return `${count} · still`;
  return `${count} · ${Math.round((count * 10000) / ms) / 10} fps`;
}

export function SourceDrawer({ data, sheet, Gallery, replacing, onAdd, onClose }) {
  const animations = data.sets.filter((s) => s.kind === "animation");
  const sets = data.sets.filter((s) => s.kind !== "animation");
  const [tab, setTab] = useState(animations.length ? "sheets" : Gallery ? "gallery" : "sets");
  const [pictures, setPictures] = useState([]);
  const [chosen, setChosen] = useState(null);
  const [range, setRange] = useState(null);
  const [point, setPoint] = useState(data.base.points.includes("hand") ? "hand" : data.base.points[0] || "");
  const [over, setOver] = useState(false);

  const toggle = (pick) =>
    setPictures((now) => (now.some((p) => p.key === pick.key) ? now.filter((p) => p.key !== pick.key) : [...now, pick]));
  const addFiles = (list) =>
    setPictures((now) => [...now, ...filesOf(list).filter((f) => !now.some((p) => p.key === f.key))]);
  const set = sets.find((s) => s.name === chosen) || null;
  const animation = animations.find((s) => s.name === chosen) || null;
  const owners = [...new Set(animations.map((s) => s.sheet))];

  // Pictures win over a set when both were picked on the way; the footer says which it will use.
  const ready = tab === "sheets" ? !!animation : tab === "sets" ? !!set : pictures.length > 0;
  const summary = tab === "sheets"
    ? animation ? `${sourceLabel(animation.name, sheet)}: its own frames and timing, over the base` : "pick a sheet animation"
    : tab === "sets"
    ? set ? `${set.name}${range ? `, frames ${range[0] + 1}–${range[1] + 1} of ${set.count}` : `, all ${set.count} frames`}` : "pick a frame set"
    : pictures.length ? `${plural(pictures.length, "picture")}: one layer, frames in this order` : "pick one or more pictures";
  const add = () => {
    if (!ready) return;
    onAdd(tab === "sheets" ? { kind: "animation", name: animation.name, point }
      : tab === "sets" ? { kind: "set", name: set.name, use: range, point }
      : { kind: "images", pictures, point });
  };

  return html`<div class="cs-drawer" role="region" aria-label=${replacing ? "replace the source" : "add a layer"}
      onDragOver=${(e) => { if (dragsFiles(e)) { e.preventDefault(); setOver(true); } }}
      onDragLeave=${() => setOver(false)}
      onDrop=${(e) => { e.preventDefault(); setOver(false); setTab("file"); addFiles(e.dataTransfer.files); }}>
    <div class="cs-head"><b>${replacing ? "replace the source" : "add a layer"}</b>
      <button class="btn text small" onClick=${onClose}>close</button></div>
    <${Tabs} label="where the pictures come from" className="cs-tabs" value=${tab} tabs=${TABS.filter(([key]) => key !== "gallery" || Gallery)} onChange=${setTab} />

    ${tab === "sheets" && html`<div class="cs-anims" role="listbox" aria-label="sheet animations">
      ${animations.length === 0 ? html`<${EmptyState} inline icon=${IconFilm} title="no sheet animations yet">Make one on a set's sheet, and it
        will be here.<//>` : null}
      ${owners.map((owner) => html`<div key=${owner} class="cs-group" role="group" aria-label=${owner || sheet}>
        <span class="cs-owner">${owner || sheet}</span>
        ${animations.filter((s) => s.sheet === owner).map((s) => html`<button key=${s.name} type="button" role="option"
            aria-selected=${s.name === chosen} class=${"cs-anim" + (s.name === chosen ? " on" : "")} onClick=${() => setChosen(s.name)}>
          <img src=${api.compose.layerUrl(s.name, 0)} alt="" loading="lazy" draggable="false" />
          <span class="cs-name">${s.animation}</span>
          <span class="count">${pace(s)}</span>
        </button>`)}
      </div>`)}
    </div>`}

    ${tab === "gallery" && Gallery && html`<${Gallery} picked=${new Set(pictures.map((p) => p.key))} onToggle=${toggle} />`}

    ${tab === "sets" && html`<div class="cs-sets">
      ${sets.length === 0 ? html`<${EmptyState} inline icon=${IconFilm} title="no other frame set">Make or import one, and it will be
        here.<//>` : null}
      ${sets.map((s) => html`<button key=${s.name} type="button" class=${"cs-tile" + (s.name === chosen ? " on" : "")}
          aria-pressed=${s.name === chosen} onClick=${() => { setChosen(s.name); setRange(null); }}>
        <img src=${api.compose.layerUrl(s.name, 0)} alt="" loading="lazy" draggable="false" />
        <span class="cs-name">${sourceLabel(s.name)}</span>
        <span class="count">${plural(s.count, "frame")}${s.points.length ? ` · ${s.points.join(", ")}` : ""}</span>
      </button>`)}
    </div>
    ${set && set.count > 1 && html`<${FrameStrip} set=${set.name} count=${set.count}
        range=${range || [0, set.count - 1]} onRange=${(first, last) => setRange(first === 0 && last === set.count - 1 ? null : [first, last])} />`}`}

    ${tab === "file" && html`<div class=${"cs-drop" + (over ? " over" : "")}>
      <label class="btn tonal small">choose files…
        <input type="file" accept="image/*" multiple hidden onChange=${(e) => { addFiles(e.currentTarget.files); e.currentTarget.value = ""; }} />
      </label>
      <span class="note">or drop them anywhere on this panel</span>
    </div>`}

    ${(tab === "gallery" || tab === "file") && pictures.length > 0 && html`<div class="cs-picked" aria-label="picked pictures">
      ${pictures.map((p, i) => html`<button key=${p.key} type="button" class="cs-pic" title=${`${p.label} — click to leave it out`}
          onClick=${() => toggle(p)}><span class="tl-num">${i + 1}</span><span class="cs-name">${p.label}</span></button>`)}
    </div>`}

    <div class="cs-foot">
      <span class="note">${summary}</span>
      ${!replacing && html`<${Select} label="ride" title="the point of the base it rides" value=${point}
        options=${data.base.points.length ? data.base.points : [point || "hand"]} onChange=${(e) => setPoint(e.currentTarget.value)} />`}
      <button class="btn filled" disabled=${!ready} onClick=${add}>${replacing ? "replace" : "add layer"}</button>
    </div>
  </div>`;
}
