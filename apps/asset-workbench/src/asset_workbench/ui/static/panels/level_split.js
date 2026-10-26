"use strict";

// Split a picture into layers: a picture (a render, the library's, or a file from disk) goes through
// a ComfyUI workflow that answers several pictures (Qwen-Image-Layered), and the server keeps each
// as a library picture (services/level_layers.py). Then each is placed, back to front, on a layer of
// the area: a background it has (whose picture it becomes; the old one stays in the library), a new
// parallax layer, or nowhere. Nothing is placed until *place* is pressed.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { plural } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { SelectBox } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useProgress } from "../state/progress.js";
import { PicturePicker, rememberPicture } from "../shared/picturepicker.js";
import { ComfyOffline } from "../shared/comfy_status.js";
import { isSendable, sourceOf } from "../shared/sources.js";
import { Thumb } from "../shared/thumb.js";

const NEW = "+new";
const SKIP = "out";
// A result with less than this share drawn is empty, and left out to start with.
const EMPTY = 0.01;

// Where each result goes to start with: the results back to front onto the drawn layers back to front,
// any left over onto new layers; an empty one nowhere.
export function placements(results, drawn) {
  let next = 0;
  return results.map((r) => (r.cover < EMPTY ? SKIP : next < drawn.length ? drawn[next++].id : NEW));
}

export function LevelSplitDialog({ areaId, layers, onPlaced, onClose }) {
  const showBanner = useBanner();
  const track = useProgress();
  const [state] = useAnswer(() => api.levels.splitState(), [], { onError: (e) => showBanner.error(e) });
  const [picked, setPicked] = useState(null);
  const [choosing, setChoosing] = useState(true);
  const [workflow, setWorkflow] = useState("");
  const [running, setRunning] = useState(false);
  const [results, setResults] = useState(null);
  const [goes, setGoes] = useState([]);
  const drawn = layers.filter((l) => l.drawn);
  const workflows = state ? state.workflows : [];
  const chosen = workflow || workflows[0]?.ref || "";

  const split = () => {
    const body = {
      area_id: areaId, workflow: chosen,
      ...(isSendable(picked.kind) ? { [sourceOf(picked).field]: picked.id } : { upload: { name: picked.name, data: picked.data } }),
    };
    setRunning(true);
    track("splitting into layers", (id) => api.levels.split(body, id), { stage: "levels" })
      .then((answer) => {
        rememberPicture(picked);
        setResults(answer.layers);
        setGoes(placements(answer.layers, drawn));
      })
      .catch((e) => showBanner.error(e))
      .finally(() => setRunning(false));
  };

  const placed = goes.filter((g) => g !== SKIP).length;
  const place = async () => {
    setRunning(true);
    try {
      let made = 0;
      for (const [i, goal] of goes.entries()) {
        if (goal === SKIP) continue;
        const source = { kind: "library", ref: results[i].entry_id };
        if (goal === NEW) {
          made += 1;
          await api.catalog.backgrounds.save({ area_id: areaId, name: `split layer ${i + 1}`, type: "parallax", source });
        } else {
          await api.catalog.backgrounds.save({ id: goal, source });
        }
      }
      showBanner.done(`placed ${plural(placed, "layer")}${made ? `, ${made} of them new` : ""}`);
      onPlaced();
    } catch (e) {
      showBanner.error(e);
      setRunning(false);
    }
  };

  const options = [...[...drawn].map((l) => ({ value: l.id, label: l.name, detail: `scroll ${(l.scroll ?? l.suggested).toFixed(2)}` })),
    { value: NEW, label: "a new layer" }, { value: SKIP, label: "leave out" }];
  return html`<${Dialog} size="large" className="lv-split" label="split a picture into layers" locked=${running} onClose=${onClose}>
    <${DialogHeader} title=${results ? "place the layers" : "split a picture into layers"} disabled=${running} onClose=${onClose}
      step=${!results && (choosing ? "1 of 2 · choose a picture" : "2 of 2 · split")} />
    ${!results && choosing && html`<div class="dialog-body">
      <${PicturePicker} picked=${picked} onPick=${setPicked} onUse=${(p) => { setPicked(p); setChoosing(false); }} /></div>`}
    ${!results && !choosing && picked && html`<div class="dialog-body lv-split-form">
      <${ComfyOffline} what="splitting" />
      <div class="dsc-picked">
        <${Thumb} src=${picked.preview} lazy=${false} />
        <span class="hint grow"><b>${picked.name}</b><br />${picked.detail}</span>
        <button type="button" class="btn tonal small" disabled=${running} onClick=${() => setChoosing(true)}>change picture</button>
      </div>
      <div class="knob"><span class="knob-label">workflow</span>
        <${SelectBox} label="workflow" value=${chosen} placeholder="no workflow takes a picture"
          options=${workflows.map((w) => ({ value: w.ref, label: w.name, detail: w.scope }))}
          onChange=${(e) => setWorkflow(e.currentTarget.value)} /></div>
      ${state && workflows.length === 0
        ? html`<${EmptyState} inline needs title="needs Qwen-Image-Layered" action=${html`<${GoTo} href="#/game?tab=pipelines">pipelines<//>`}>Import
          its workflow; it has a Load Image node.<//>`
        : html`<p class="hint">Every picture the workflow saves comes back as a layer, back to front, kept in the library. Qwen-Image-Layered answers
          the picture's layers with see-through edges.</p>`}
    </div>`}
    ${results && html`<div class="dialog-body">
      <p class="hint">${plural(results.length, "picture")} came back, each now in the library. Say where each goes; a layer it
        goes to takes it as its picture, and the old one stays in the library.</p>
      <ul class="lv-split-list" aria-label="split layers">
        ${results.map((r, i) => html`<li key=${r.entry_id}>
          <span class="lv-split-thumb"><${Thumb} src=${api.library.thumbUrl(r.entry_id, 160)} lazy=${false} /></span>
          <span class="grow"><b>layer ${i + 1}</b><br /><span class="hint mono">${r.w} × ${r.h} · ${Math.round(r.cover * 100)}% drawn</span></span>
          <${SelectBox} label=${`layer ${i + 1} goes to`} value=${goes[i]} options=${options}
            onChange=${(e) => { const v = e.currentTarget.value; setGoes((now) => now.map((g, k) => (k === i ? v : g))); }} />
        </li>`)}
      </ul>
    </div>`}
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${running} onClick=${onClose}>${results ? "close" : "cancel"}</button>
      ${!results && choosing && html`<button type="button" class="btn filled" disabled=${!picked} onClick=${() => setChoosing(false)}>
        use this picture</button>`}
      ${!results && !choosing && html`<button type="button" class="btn filled" disabled=${running || !chosen || !picked} onClick=${split}>
        ${running ? "splitting…" : "split"}</button>`}
      ${results && html`<button type="button" class="btn filled" disabled=${running || placed === 0} onClick=${place}>
        place ${plural(placed, "layer")}</button>`}
    </div>
  <//>`;
}
