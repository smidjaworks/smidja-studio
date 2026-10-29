"use strict";

// "Edit with Qwen…" in the set bar (feature ideas canvas, 4A·1 and 4A·2): frames of the open set
// through an edit pipeline, with an instruction ("seen from behind", "recolour the scarf red").
// Every picture the workflow takes is the frame. It runs on the project's render line (kind
// "edit"), so it can be paused and stopped and shows in the jobs pill; what comes back is held
// in the gallery as edits of the set. One frame: pick one of its seeds. Several: one seed for
// all, and the results in order. Either way the pick becomes a new set linked to this one;
// this one is never touched.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Check, Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextField } from "../../ui/fields.js";
import { Chip } from "../../ui/chip.js";
import { EditTiles, forgetEdit, startEdit, useEditRun } from "../../shared/edit_render.js";
import { useProgress } from "../../state/progress.js";
import { usePref } from "../../lib/prefs.js";
import { clamp, plural } from "../../lib/format.js";
import * as api from "../../lib/api.js";

// Instructions to start from, and the name each suggests for the new set.
const PRESETS = [
  ["seen from behind", "the same character seen from behind, same pose, same outfit, colours and pixel size, plain white background", "back"],
  ["seen from the front", "the same character seen from the front, same pose, same outfit, colours and pixel size, plain white background", "front"],
  ["3/4 view", "the same character in a three-quarter view, same pose, same outfit, colours and pixel size, plain white background", "3q"],
  ["recolour…", "recolour the ", "recolour"],
  ["remove…", "remove the ", "edit"],
  ["fix hands", "fix the hands so each has five fingers; change nothing else", "fixed"],
];
const SNAP_COLOURS = 16;

// An image pipeline that takes at least one picture can edit.
const canEdit = (w) => w.type === "image" && (w.needs || []).length > 0;
const pipelineLabel = (w) => `${w.name.replace(/\.json$/, "")} · ${w.scope}`;

// `set` is the open set, `count` its frames, `taken` the set names in use; `onMade(built)` hears
// the new set once it is made (and open).
export function FrameEditSheet({ set, count, taken, onClose, onMade, onBanner }) {
  const [workflows, setWorkflows] = useState(null);
  const [workflow, setWorkflow] = usePref("frame_edit.workflow", "");
  const [slots, setSlots] = useState([]);
  const [instruction, setInstruction] = useState("");
  const [suffix, setSuffix] = useState("edit");
  const [mode, setMode] = useState("one");
  const [frame, setFrame] = useState(0);
  const [seeds, setSeeds] = useState("4");
  const [snap, setSnap] = usePref("frame_edit.snap", true);
  // The instruction straight to the model, past a prompt enhancer: the slow part of a Qwen edit.
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  // The render once asked: its id, what it was asked with, and its answer when it ends.
  const [asked, setAsked] = useState(null);

  useEffect(() => {
    api.generate.workflows()
      .then((d) => {
        const usable = d.workflows.filter(canEdit);
        setWorkflows(usable);
        if (!usable.some((w) => w.ref === workflow) && usable.length) setWorkflow(usable[0].ref);
      })
      .catch((e) => { setWorkflows([]); onBanner.error(e); });
  }, []);
  useEffect(() => {
    if (!workflow) return;
    api.generate.sources(workflow).then((d) => setSlots(d.sources)).catch(() => setSlots([]));
  }, [workflow]);

  if (asked) {
    return html`<${EditResults} set=${set} asked=${asked} taken=${taken} onClose=${onClose} onMade=${onMade}
      onBanner=${onBanner} />`;
  }

  const frames = mode === "one" ? [frame] : [...Array(count).keys()];
  const perFrame = mode === "one" ? clamp(Number(seeds) || 1, 1, 8) : 1;
  const total = frames.length * perFrame;
  const ready = workflow && instruction.trim() && (workflows || []).some((w) => w.ref === workflow);
  const enhanced = !!(workflows || []).find((w) => w.ref === workflow)?.enhancer;
  const choose = ([, text, name]) => { setInstruction(text); setSuffix(name); };

  return html`<${Dialog} label="edit with Qwen" size="medium" className="fedit" onClose=${onClose}>
    <${DialogHeader} title="edit with Qwen" step=${set} onClose=${onClose} />
    <div class="dialog-body fedit-body">
      <div class="fedit-in">
        <span class="fedit-cap">what goes in</span>
        <img class="fedit-big" src=${api.build.pickThumbUrl(frame, 320)} alt=${`frame ${frame + 1} of ${set}`} />
        <span class="hint">frame ${frame + 1} of ${set}</span>
        ${mode === "one" && html`<div class="fedit-strip" role="listbox" aria-label="the frame to send">
          ${[...Array(count).keys()].map((i) => html`<button type="button" key=${i} role="option" aria-selected=${i === frame}
            class=${"fedit-frame" + (i === frame ? " on" : "")} title=${`frame ${i + 1}`} onClick=${() => setFrame(i)}>
            <img src=${api.build.pickThumbUrl(i, 96)} alt=${`frame ${i + 1}`} loading="lazy" /></button>`)}
        </div>`}
      </div>
      <div class="fedit-form">
        ${workflows && !workflows.length
          ? html`<${EmptyState} inline needs title="needs a pipeline that takes a picture"
              action=${html`<${GoTo} href="#/game?tab=pipelines">pipelines<//>`}>Import an edit workflow, one with a Load Image
              node, like Qwen-Image edit.<//>`
          : html`<${SelectBox} label="pipeline" value=${workflow}
              options=${(workflows || []).map((w) => ({ value: w.ref, label: pipelineLabel(w), detail: `image · ${plural(w.needs.length, "picture")}` }))}
              onChange=${(e) => setWorkflow(e.currentTarget.value)} />`}
        ${slots.length > 0 && html`<div class="fedit-slots">
          <span class="fedit-cap">pictures</span>
          ${slots.map((s) => html`<div class="fedit-slot" key=${s.node}>
            <span>${s.label} · ${s.node}</span><span class="fedit-gets">← the frame</span></div>`)}
          ${slots.length > 1 && html`<span class="hint">every picture the workflow takes gets the frame; take a slot
            you do not want out of the workflow</span>`}
        </div>`}
        <${TextField} label="instruction" value=${instruction} maxLength=${4000}
          placeholder="the same character seen from behind, same pose…"
          onInput=${(e) => setInstruction(e.currentTarget.value)} />
        <div class="fedit-presets" role="group" aria-label="presets">
          ${PRESETS.map((p) => html`<${Chip} key=${p[0]} title=${p[1]} onClick=${() => choose(p)}>${p[0]}<//>`)}
        </div>
        <div class="fedit-row">
          <${Segmented} label="frames" value=${mode} onChange=${setMode}
            options=${[["one", "this frame"], ["all", `every frame (${count})`]]} />
          ${mode === "one" && html`<${NumberField} label="seeds" value=${seeds} min=${1} max=${8}
            onInput=${(e) => setSeeds(e.currentTarget.value)} />`}
        </div>
        <span class="hint">${mode === "one"
          ? "one frame: you pick from the seeds"
          : "every frame: one seed for all, so they stay alike; the set is made from them in order"}</span>
        <${Check} label=${`snap to the set's colours (${SNAP_COLOURS}, from the frame sent first)`} checked=${snap}
          onChange=${(e) => setSnap(e.currentTarget.checked)} />
        ${enhanced && html`<${Check} label="skip the prompt enhancer (faster)" checked=${skipEnhancer}
          title="the instruction goes to the model as written" onChange=${(e) => setSkipEnhancer(e.currentTarget.checked)} />`}
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${plural(total, "render")} on the render line · ${mode === "one" ? "you pick one · " : ""}a new set</span>
      <button type="button" class="btn text" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${!ready}
        title=${!ready ? "choose a pipeline and write an instruction" : ""}
        onClick=${() => setAsked({
          body: { workflow, set, frames, instruction: instruction.trim(), seeds: perFrame,
            ...(snap ? { snap: SNAP_COLOURS } : {}), ...(enhanced && skipEnhancer ? { skip_enhancer: true } : {}) },
          one: mode === "one", name: `${set}-${suffix}`, total,
        })}>render ${total}</button>
    </div>
  <//>`;
}

// The edit on the render line, its results as they land, and the new set made from them.
let asks = 0;
function EditResults({ set, asked, taken, onClose, onMade, onBanner }) {
  const track = useProgress();
  // A key of its own per ask: this dialog's results, not an earlier one's.
  const [key] = useState(() => `frame-edit:${set}:${++asks}`);
  // Until the effect below has asked, it is all still to come.
  const run = useEditRun(key) || { items: [], total: asked.total, ids: [], done: false, failed: null, lost: 0, made: null };
  const [chosen, setChosen] = useState(null);
  const [name, setName] = useState(asked.name);
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    startEdit(track, key, asked.body, `editing ${set}`, asked.total);
    return () => forgetEdit(key);
  }, []);
  const { done, failed, lost, ids, made } = run;
  const pick = asked.one ? chosen : null;
  const use = asked.one ? (pick ? [pick] : []) : ids;
  const clash = taken.has(name.trim());
  const make = () => {
    setBusy(true);
    api.build.make({ render_ids: use, name: name.trim(), from_set: set, mode: clash && replace ? "replace" : "new" })
      .then(onMade)
      .catch((e) => { setBusy(false); onBanner.error(e); });
  };

  return html`<${Dialog} label="edit with Qwen" size="medium" className="fedit" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${asked.one ? "edit with Qwen · pick one" : "edit with Qwen"} step=${set} onClose=${onClose} />
    <div class="dialog-body fedit-picking">
      <p class="fedit-asked">“${asked.body.instruction}”</p>
      <p class="hint">${failed ? `the edit did not run: ${failed}`
        : done ? `${plural(made.length, "result")}${lost ? `, ${lost} not made` : ""} · kept in the gallery as edits of ${set}`
        : `${ids.length} of ${asked.total} · on the render line; closing this leaves it running`}</p>
      <${EditTiles} run=${run} chosen=${chosen} onChoose=${asked.one ? setChosen : undefined} />
      ${asked.one && done && made.length > 0 && !chosen && html`<p class="hint">click the one to keep</p>`}
      <div class="fedit-make">
        <${TextField} label="new frame set" value=${name} onInput=${(e) => setName(e.currentTarget.value)} />
        ${clash && html`<${Switch} label=${`replace the set called ${name.trim()}`} checked=${replace}
          onChange=${(e) => setReplace(e.currentTarget.checked)} />`}
        <span class="hint">${plural(use.length, "frame")}, linked: edited from ${set}. The rest stay in the gallery.</span>
      </div>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" onClick=${onClose}>close</button>
      <button type="button" class="btn filled"
        disabled=${busy || !done || !use.length || !name.trim() || (clash && !replace)}
        title=${!done ? "wait for the edit to finish" : !use.length ? "choose a result first" : clash && !replace ? "that name is taken" : ""}
        onClick=${make}>${busy ? "making…" : `make ${name.trim() || "it"}`}</button>
    </div>
  <//>`;
}
