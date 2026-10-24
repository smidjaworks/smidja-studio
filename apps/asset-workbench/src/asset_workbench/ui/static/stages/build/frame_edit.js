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
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Check, NumberField, Segmented, SelectBox, Switch, TextField } from "../../ui/components.js";
import { Chip } from "../../ui/chip.js";
import { ImageTile } from "../../shared/imagetile.js";
import { useJobs, useProgress } from "../../state/progress.js";
import { usePref } from "../../lib/prefs.js";
import { plural } from "../../lib/format.js";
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
  // The render once asked: its id, what it was asked with, and its answer when it ends.
  const [asked, setAsked] = useState(null);

  useEffect(() => {
    api.generate.workflows()
      .then((d) => {
        const usable = d.workflows.filter(canEdit);
        setWorkflows(usable);
        if (!usable.some((w) => w.ref === workflow) && usable.length) setWorkflow(usable[0].ref);
      })
      .catch((e) => { setWorkflows([]); onBanner(e, true); });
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
  const perFrame = mode === "one" ? Math.min(8, Math.max(1, Number(seeds) || 1)) : 1;
  const total = frames.length * perFrame;
  const ready = workflow && instruction.trim() && (workflows || []).some((w) => w.ref === workflow);
  const choose = ([, text, name]) => { setInstruction(text); setSuffix(name); };

  return html`<${Dialog} label="edit with Qwen" size="medium" className="fedit" onClose=${onClose}>
    <${DialogHeader} title="edit with Qwen" step=${set} onClose=${onClose} />
    <div class="dialog-body fedit-body">
      <div class="fedit-in">
        <span class="fedit-cap">what goes in</span>
        <img class="fedit-big" src=${`/build/pick/thumb/${frame}?w=320`} alt=${`frame ${frame + 1} of ${set}`} />
        <span class="hint">frame ${frame + 1} of ${set}</span>
        ${mode === "one" && html`<div class="fedit-strip" role="listbox" aria-label="the frame to send">
          ${[...Array(count).keys()].map((i) => html`<button type="button" key=${i} role="option" aria-selected=${i === frame}
            class=${"fedit-frame" + (i === frame ? " on" : "")} title=${`frame ${i + 1}`} onClick=${() => setFrame(i)}>
            <img src=${`/build/pick/thumb/${i}?w=96`} alt=${`frame ${i + 1}`} loading="lazy" /></button>`)}
        </div>`}
      </div>
      <div class="fedit-form">
        ${workflows && !workflows.length
          ? html`<p class="hint">No image pipeline here takes a picture. Import an edit workflow (one with a
              Load Image node, like Qwen-Image edit) on the generate step first.</p>`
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
      </div>
    </div>
    <div class="dialog-footer">
      <span class="hint grow">${plural(total, "render")} on the render line · ${mode === "one" ? "you pick one · " : ""}a new set</span>
      <button type="button" class="btn text" onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${!ready}
        title=${!ready ? "choose a pipeline and write an instruction" : ""}
        onClick=${() => setAsked({
          body: { workflow, set, frames, instruction: instruction.trim(), seeds: perFrame, ...(snap ? { snap: SNAP_COLOURS } : {}) },
          one: mode === "one", name: `${set}-${suffix}`, total,
        })}>render ${total}</button>
    </div>
  <//>`;
}

// The edit on the render line, its results as they land, and the new set made from them.
function EditResults({ set, asked, taken, onClose, onMade, onBanner }) {
  const track = useProgress();
  const { jobs } = useJobs();
  const [id, setId] = useState(null);
  const [made, setMade] = useState(null);
  const [failed, setFailed] = useState(null);
  // How many of the images failed or were stopped, once it has ended.
  const [lost, setLost] = useState(0);
  const [items, setItems] = useState([]);
  const [chosen, setChosen] = useState(null);
  const [name, setName] = useState(asked.name);
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    track(`editing ${set}`, null, { render: { kind: "edit", body: asked.body }, stage: "frame-edit", onId: setId })
      .then((result) => {
        // What it made, as tiles: the line may have ended before its items were ever seen.
        const ids = result.run_image_ids || [];
        const held = new Map((result.images || []).map((image) => [image.id, image]));
        setItems((seen) => ids.map((imageId, index) => ({
          ...(seen.find((i) => i.image_id === imageId) || {}),
          index, status: "done", image_id: imageId, seed: (held.get(imageId) || {}).seed,
        })));
        setLost(asked.total - ids.length);
        setMade(ids);
      })
      .catch((e) => setFailed(e.message || String(e)));
  }, []);
  const job = jobs.find((j) => j.id === id);
  // The live items, kept once the job has gone from the list.
  useEffect(() => { if (made === null && job && job.items && job.items.length) setItems(job.items); }, [job && job.items]);

  const done = made !== null;
  const ids = done ? made : items.filter((i) => i.status === "done" && i.image_id).map((i) => i.image_id);
  const pick = asked.one ? chosen : null;
  const use = asked.one ? (pick ? [pick] : []) : ids;
  const clash = taken.has(name.trim());
  const make = () => {
    setBusy(true);
    api.build.make({ render_ids: use, name: name.trim(), from_set: set, mode: clash && replace ? "replace" : "new" })
      .then(onMade)
      .catch((e) => { setBusy(false); onBanner(e, true); });
  };
  const shown = items.length ? items : [...Array(asked.total).keys()].map((i) => ({ index: i, status: "queued" }));

  return html`<${Dialog} label="edit with Qwen" size="medium" className="fedit" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${asked.one ? "edit with Qwen · pick one" : "edit with Qwen"} step=${set} onClose=${onClose} />
    <div class="dialog-body fedit-picking">
      <p class="fedit-asked">“${asked.body.instruction}”</p>
      <p class="hint">${failed ? `the edit did not run: ${failed}`
        : done ? `${plural(made.length, "result")}${lost ? `, ${lost} not made` : ""} · kept in the gallery as edits of ${set}`
        : `${ids.length} of ${asked.total} · on the render line; closing this leaves it running`}</p>
      <div class="fedit-results">
        ${shown.map((item) => {
          const ready = item.status === "done" && item.image_id;
          return html`<div key=${item.index} class=${"fedit-result" + (asked.one && ready && chosen === item.image_id ? " on" : "")}>
            <${ImageTile} compact status=${item.status} item=${item}
              src=${ready ? api.generate.thumbUrl(item.image_id, 260) : undefined} error=${item.error}
              caption=${item.seed != null ? `seed ${item.seed}` : `image ${item.index + 1}`}
              onOpen=${asked.one && ready ? () => setChosen(item.image_id) : undefined} /></div>`;
        })}
      </div>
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
