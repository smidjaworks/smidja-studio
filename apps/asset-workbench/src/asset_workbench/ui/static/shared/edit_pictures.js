"use strict";

// "Edit with a pipeline…" on renders (canvas G2): one or more pictures of the gallery through a
// pipeline that takes a picture, with an instruction ("seen from behind", "recolour the scarf
// red"). Every picture the workflow takes is the render. It is an `edit` render on the project's
// render line, as a frame set's edit is (`stages/build/frame_edit.js`); what it makes lands in the
// gallery as `<label> · edited`, linked in the history to the render it was made from, and the
// render itself is never touched.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { Check } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { NumberField } from "../ui/fields.js";
import { Chip } from "../ui/chip.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { EDIT_PRESETS, EditTiles, SEED_LIMIT, SNAP_COLOURS, canEdit, forgetEdit, pipelineLabel, startEdit, useEditRun } from "./edit_render.js";
import { Thumb } from "./thumb.js";
import { usePref } from "../lib/prefs.js";
import { clamp } from "../lib/format.js";
import * as api from "../lib/api.js";
import { t, tn, tw } from "../lib/i18n.js";

// Pictures shown in the "what goes in" strip; the rest are counted.
const SHOWN = 8;

// `pictures` are held renders: [{id, label, seed}]. They go in the order given.
export function EditPicturesDialog({ pictures, onClose }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState(null);
  // The pipeline a frame set's edit uses too: one choice for "edit with a pipeline" everywhere.
  const [workflow, setWorkflow] = usePref("frame_edit.workflow", "");
  const [slots, setSlots] = useState([]);
  const [instruction, setInstruction] = useState("");
  const [seeds, setSeeds] = usePref("picture_edit.seeds", 4);
  const [sameSeed, setSameSeed] = usePref("picture_edit.same_seed", true);
  const [snap, setSnap] = usePref("picture_edit.snap", false);
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  // What was asked, once it is on the line.
  const [asked, setAsked] = useState(null);

  useEffect(() => {
    api.generate.workflows()
      .then((d) => {
        const usable = d.workflows.filter(canEdit);
        setWorkflows(usable);
        if (!usable.some((w) => w.ref === workflow) && usable.length) setWorkflow(usable[0].ref);
      })
      .catch((e) => { setWorkflows([]); showBanner.error(e); });
  }, []);
  useEffect(() => {
    if (!workflow) return;
    api.generate.sources(workflow).then((d) => setSlots(d.sources)).catch(() => setSlots([]));
  }, [workflow]);

  if (asked) return html`<${EditPicturesResults} pictures=${pictures} asked=${asked} onClose=${onClose} />`;

  const each = clamp(Number(seeds) || 1, 1, 8);
  const total = pictures.length * each;
  const one = pictures.length === 1 ? pictures[0] : null;
  // One picture's own seed is the likeliest to keep it as it is; the seeds after it follow on.
  const hasSeed = one && one.seed != null;
  const seedFits = hasSeed && one.seed + each <= SEED_LIMIT;
  const fromSeed = sameSeed && seedFits;
  const chosen = (workflows || []).find((w) => w.ref === workflow);
  const enhanced = !!chosen?.enhancer;
  const ready = chosen && instruction.trim();
  const ask = () => setAsked({
    body: {
      workflow, images: pictures.map((p) => p.id), instruction: instruction.trim(), seeds: each,
      tags: ["edited"],
      ...(fromSeed ? { seed: one.seed } : {}),
      ...(snap ? { snap: SNAP_COLOURS } : {}),
      ...(enhanced && skipEnhancer ? { skip_enhancer: true } : {}),
    },
    total,
  });
  const title = tn(pictures.length, "edit {n} render with a pipeline", "edit {n} renders with a pipeline");

  return html`<${Dialog} label=${title} size="medium" className="fedit" onClose=${onClose}>
    <${DialogHeader} title=${title} step=${one ? one.label || t("seed {seed}", { seed: one.seed ?? "" }) : ""} onClose=${onClose} />
    <div class="dialog-body fedit-body">
      <div class="fedit-in">
        <span class="fedit-cap">${t("what goes in")}</span>
        ${one
          ? html`<${Thumb} className="fedit-big" src=${api.generate.thumbUrl(one.id, 320)} alt=${one.label || t("the render")} lazy=${false} />`
          : html`<div class="fedit-strip">
              ${pictures.slice(0, SHOWN).map((p) => html`<span class="fedit-frame" key=${p.id} title=${p.label || ""}>
                <${Thumb} src=${api.generate.thumbUrl(p.id, 96)} alt=${p.label || ""} /></span>`)}
              ${pictures.length > SHOWN && html`<span class="hint">${t("and {n} more", { n: pictures.length - SHOWN })}</span>`}
            </div>`}
        <span class="hint">${t("the renders stay as they are; what comes back is new")}</span>
      </div>
      <div class="fedit-form">
        ${workflows && !workflows.length
          ? html`<${EmptyState} inline needs title=${t("needs a pipeline that takes a picture")}
              action=${html`<${GoTo} href="#/game?tab=pipelines">${t("pipelines")}<//>`}>${t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}<//>`
          : html`<${SelectBox} label=${t("pipeline")} value=${workflow}
              options=${(workflows || []).map((w) => ({ value: w.ref, label: pipelineLabel(w), detail: tn(w.needs.length, "takes {n} picture", "takes {n} pictures") }))}
              onChange=${(e) => setWorkflow(e.currentTarget.value)} />`}
        ${slots.length > 0 && html`<div class="fedit-slots">
          <span class="fedit-cap">${t("pictures")}</span>
          ${slots.map((s) => html`<div class="fedit-slot" key=${s.node}>
            <span>${s.label} · ${s.node}</span><span class="fedit-gets">${t("← the render")}</span></div>`)}
        </div>`}
        <label class="field"><span>${t("instruction")}</span>
          <textarea rows="3" value=${instruction} maxLength=${4000}
            placeholder=${t("the same character holding a staff, same outfit and colours…")}
            onInput=${(e) => setInstruction(e.currentTarget.value)}></textarea></label>
        <div class="fedit-presets" role="group" aria-label=${t("presets")}>
          ${EDIT_PRESETS.map((p) => html`<${Chip} key=${p.label} title=${p.text} onClick=${() => setInstruction(p.text)}>${tw(p.label)}<//>`)}
        </div>
        <div class="fedit-row">
          <${NumberField} label=${pictures.length > 1 ? t("seeds per render") : t("seeds")} value=${seeds} min=${1} max=${8}
            onInput=${(e) => setSeeds(e.currentTarget.value)} />
        </div>
        ${hasSeed && html`<div><${Check} label=${t("start from its seed ({seed})", { seed: one.seed })} checked=${fromSeed}
            disabled=${!seedFits} title=${seedFits ? "" : t("too high to count on from")}
            onChange=${(e) => setSameSeed(e.currentTarget.checked)} />
          ${!seedFits && html`<span class="hint">${t("too high to count on from")}</span>`}</div>`}
        <${Check} label=${t("snap to its colours ({n}, from the first picture)", { n: SNAP_COLOURS })} checked=${snap}
          onChange=${(e) => setSnap(e.currentTarget.checked)} />
        ${enhanced && html`<${Check} label=${t("skip the prompt enhancer (faster)")} checked=${skipEnhancer}
          title=${t("the instruction goes to the model as written")} onChange=${(e) => setSkipEnhancer(e.currentTarget.checked)} />`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${tn(total, "{n} render on the render line", "{n} renders on the render line")} · ${t("kept in the gallery as edits, linked to what they were made from")}</span>
      <button type="button" class="btn text" onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${!ready}
        title=${!ready ? t("choose a pipeline and write an instruction") : ""} onClick=${ask}>${tn(total, "render {n}", "render {n}")}</button>
    </div>
  <//>`;
}

// The edit on the render line and its results as they land. They are in the gallery already; this
// only shows them, so closing it leaves the edit running.
let asks = 0;
function EditPicturesResults({ pictures, asked, onClose }) {
  const track = useProgress();
  const [key] = useState(() => `picture-edit:${++asks}`);
  const run = useEditRun(key) || { items: [], total: asked.total, ids: [], done: false, failed: null, lost: 0, made: null };
  useEffect(() => {
    startEdit(track, key, asked.body, t("editing {what}", { what: tn(pictures.length, "{n} render", "{n} renders") }), asked.total);
    return () => forgetEdit(key);
  }, []);
  const { done, failed, lost, ids, made } = run;
  const title = tn(pictures.length, "edit {n} render with a pipeline", "edit {n} renders with a pipeline");
  return html`<${Dialog} label=${title} size="medium" className="fedit" onClose=${onClose}>
    <${DialogHeader} title=${title} onClose=${onClose} />
    <div class="dialog-body fedit-picking">
      <p class="fedit-asked">“${asked.body.instruction}”</p>
      <p class="hint">${failed ? t("the edit did not run: {why}", { why: failed })
        : done ? (lost ? t("{made}, {lost} not made · in the gallery as edits", { made: tn(made.length, "{n} result", "{n} results"), lost })
          : t("{made} · in the gallery as edits", { made: tn(made.length, "{n} result", "{n} results") }))
        : t("{done} of {total} · on the render line; closing this leaves it running", { done: ids.length, total: asked.total })}</p>
      <${EditTiles} run=${run} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn filled" onClick=${onClose}>${done ? t("done") : t("close")}</button>
    </div>
  <//>`;
}
