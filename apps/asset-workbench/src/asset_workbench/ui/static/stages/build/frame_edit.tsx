// "Edit with a pipeline…" in the set bar (feature ideas canvas, 4A·1 and 4A·2; named for no one
// model since canvas G2): frames of the open set through a pipeline that takes a picture, with an instruction ("seen from behind", "recolour the scarf red").
// Every picture the workflow takes is the frame. It runs on the project's render line (kind
// "edit"), so it can be paused and stopped and shows in the jobs pill; what comes back is held
// in the gallery as edits of the set. One frame: pick one of its seeds. Several: one seed for
// all, and the results in order. Either way the pick becomes a new set linked to this one;
// this one is never touched.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { Check, Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { NumberField, TextArea, TextField } from "../../ui/fields.js";
import { Chip } from "../../ui/chip.js";
import type { EditPreset } from "../../shared/edit_render.js";
import { EDIT_PRESETS, EditTiles, presetText, SNAP_COLOURS, canEdit, forgetEdit, pipelineLabel, startEdit, useEditRun } from "../../shared/edit_render.js";
import type { EditRunState } from "../../shared/edit_render.js";
import { useProgress } from "../../state/progress.js";
import { usePref } from "../../lib/prefs.js";
import { clamp, plural } from "../../lib/format.js";
import * as api from "../../lib/api.js";
import type { Toaster } from "../../ui/banner.js";

type Pipeline = Answer<"listWorkflows">["workflows"][number];
type Slot = Answer<"getSourceFields">["sources"][number];
// The render once asked: what it was asked with, whether one frame, the name suggested, how many.
type Asked = { body: { instruction: string } & Record<string, unknown>; one: boolean; name: string; total: number };
type Made = Answer<"buildFrameSet">;

type FrameEditSheetProps = {
  set: string; count: number; taken: Set<string>; onClose: () => void; onMade: (built: Made) => void; onBanner: Toaster;
};

// `set` is the open set, `count` its frames, `taken` the set names in use; `onMade(built)` hears
// the new set once it is made (and open).
export function FrameEditSheet({ set, count, taken, onClose, onMade, onBanner }: FrameEditSheetProps): JSX.Element {
  const [asked, setAsked] = useState<Asked | null>(null);
  if (asked) return <EditResults set={set} asked={asked} taken={taken} onClose={onClose} onMade={onMade} onBanner={onBanner} />;
  return <EditAsk set={set} count={count} onClose={onClose} onBanner={onBanner} onAsk={setAsked} />;
}

// The pipelines that take a picture (null while read), the one chosen, and the pictures it takes.
function useEditPipelines(onBanner: Toaster) {
  const [workflows, setWorkflows] = useState<Pipeline[] | null>(null);
  const [workflow, setWorkflow] = usePref("frame_edit.workflow", "");
  const [slots, setSlots] = useState<Slot[]>([]);
  useEffect(() => {
    api.generate.workflows()
      .then((answer) => {
        const usable = answer.workflows.filter(canEdit);
        setWorkflows(usable);
        if (!usable.some((pipeline) => pipeline.ref === workflow) && usable.length) setWorkflow(usable[0].ref);
      })
      .catch((error) => { setWorkflows([]); onBanner.error(error); });
  }, []);
  useEffect(() => {
    if (!workflow) return;
    api.generate.sources(workflow).then((answer) => setSlots(answer.sources)).catch(() => setSlots([]));
  }, [workflow]);
  return { workflows, workflow, setWorkflow, slots };
}

// What is asked: the instruction, the new set's suffix, one frame or all, the seeds, the options.
function useEditAsk() {
  const [instruction, setInstruction] = useState("");
  const [suffix, setSuffix] = useState("edit");
  const [mode, setMode] = useState("one");
  const [frame, setFrame] = useState(0);
  const [seeds, setSeeds] = useState("4");
  const [snap, setSnap] = usePref("frame_edit.snap", true);
  // The instruction straight to the model, past a prompt enhancer: the slow part of a Qwen edit.
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  // A preset's name suggests the new set's.
  const choose = (preset: EditPreset) => { setInstruction(presetText(preset)); setSuffix(preset.name); };
  return { instruction, setInstruction, suffix, mode, setMode, frame, setFrame, seeds, setSeeds, snap, setSnap, skipEnhancer, setSkipEnhancer, choose };
}

type Ask = ReturnType<typeof useEditAsk>;
type Pipelines = ReturnType<typeof useEditPipelines>;

type EditAskProps = { set: string; count: number; onClose: () => void; onBanner: Toaster; onAsk: (asked: Asked) => void };

function EditAsk({ set, count, onClose, onBanner, onAsk }: EditAskProps): JSX.Element {
  const pipelines = useEditPipelines(onBanner);
  const ask = useEditAsk();
  const { workflows, workflow } = pipelines;
  const { mode, frame, instruction } = ask;
  const frames = mode === "one" ? [frame] : [...Array(count).keys()];
  const perFrame = mode === "one" ? clamp(Number(ask.seeds) || 1, 1, 8) : 1;
  const total = frames.length * perFrame;
  const isReady = !!workflow && !!instruction.trim() && (workflows || []).some((pipeline) => pipeline.ref === workflow);
  const isEnhanced = !!(workflows || []).find((pipeline) => pipeline.ref === workflow)?.enhancer;
  const send = () => onAsk({
    body: { workflow, set, frames, instruction: instruction.trim(), seeds: perFrame,
      ...(ask.snap ? { snap: SNAP_COLOURS } : {}), ...(isEnhanced && ask.skipEnhancer ? { skip_enhancer: true } : {}) },
    one: mode === "one", name: `${set}-${ask.suffix}`, total,
  });
  return (
    <Dialog label="edit with a pipeline" size="medium" className="fedit" onClose={onClose}>
      <DialogHeader title="edit with a pipeline" step={set} onClose={onClose} />
      <div class="dialog-body fedit-body">
        <FrameIn set={set} count={count} ask={ask} />
        <div class="fedit-form">
          <PipelineFields pipelines={pipelines} />
          <AskFields ask={ask} count={count} isEnhanced={isEnhanced} />
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{plural(total, "render")} on the render line · {mode === "one" ? "you pick one · " : ""}a new set</span>
        <button type="button" class="btn text" onClick={onClose}>cancel</button>
        <button type="button" class="btn filled" disabled={!isReady}
          title={!isReady ? "choose a pipeline and write an instruction" : ""}
          onClick={send}>render {total}</button>
      </div>
    </Dialog>
  );
}

// What goes in: the frame sent, and with one frame, the strip to choose it from.
function FrameIn({ set, count, ask }: { set: string; count: number; ask: Ask }): JSX.Element {
  const { frame, setFrame, mode } = ask;
  return (
    <div class="fedit-in">
      <span class="fedit-cap">what goes in</span>
      <img class="fedit-big" src={api.build.pickThumbUrl(frame, 320)} alt={`frame ${frame + 1} of ${set}`} />
      <span class="hint">frame {frame + 1} of {set}</span>
      {mode === "one" && <div class="fedit-strip" role="listbox" aria-label="the frame to send">
        {[...Array(count).keys()].map((i) => <button type="button" key={i} role="option" aria-selected={i === frame}
          class={"fedit-frame" + (i === frame ? " on" : "")} title={`frame ${i + 1}`} onClick={() => setFrame(i)}>
          <img src={api.build.pickThumbUrl(i, 96)} alt={`frame ${i + 1}`} loading="lazy" /></button>)}
      </div>}
    </div>
  );
}

// The pipeline to run (or where to get one), and the pictures it takes, each given the frame.
function PipelineFields({ pipelines }: { pipelines: Pipelines }): JSX.Element {
  const { workflows, workflow, setWorkflow, slots } = pipelines;
  return (
    <>
      {workflows && !workflows.length
        ? <EmptyState inline needs title="needs a pipeline that takes a picture"
            action={<GoTo href="#/game?tab=pipelines">pipelines</GoTo>}>Import an edit workflow, one with a Load Image
            node, like Qwen-Image edit.</EmptyState>
        : <SelectBox label="pipeline" value={workflow}
            options={(workflows || []).map((pipeline) => ({ value: pipeline.ref, label: pipelineLabel(pipeline), detail: `image · ${plural(pipeline.needs.length, "picture")}` }))}
            onChange={(e) => setWorkflow(e.currentTarget.value)} />}
      {slots.length > 0 && <div class="fedit-slots">
        <span class="fedit-cap">pictures</span>
        {slots.map((slot) => <div class="fedit-slot" key={slot.node}>
          <span>{slot.label} · {slot.node}</span><span class="fedit-gets">← the frame</span></div>)}
        {slots.length > 1 && <span class="hint">every picture the workflow takes gets the frame; take a slot
          you do not want out of the workflow</span>}
      </div>}
    </>
  );
}

// The instruction and its presets, one frame or all, the seeds, and the options.
function AskFields({ ask, count, isEnhanced }: { ask: Ask; count: number; isEnhanced: boolean }): JSX.Element {
  const { instruction, setInstruction, mode, setMode, seeds, setSeeds, snap, setSnap, skipEnhancer, setSkipEnhancer, choose } = ask;
  // A Check or Switch change event comes from its checkbox input.
  const isChecked = (event: Event) => (event.currentTarget as HTMLInputElement).checked;
  return (
    <>
      <TextArea label="instruction" rows="3" value={instruction} maxLength={4000}
        placeholder="the same character seen from behind, same pose…"
        onInput={(e) => setInstruction(e.currentTarget.value)} />
      <div class="fedit-presets" role="group" aria-label="presets">
        {EDIT_PRESETS.map((preset) => <Chip key={preset.label} title={presetText(preset)} onClick={() => choose(preset)}>{preset.label}</Chip>)}
      </div>
      <div class="fedit-row">
        <Segmented label="frames" value={mode} onChange={setMode}
          options={[["one", "this frame"], ["all", `every frame (${count})`]]} />
        {mode === "one" && <NumberField label="seeds" value={seeds} min={1} max={8}
          onInput={(e) => setSeeds(e.currentTarget.value)} />}
      </div>
      <span class="hint">{mode === "one"
        ? "one frame: you pick from the seeds"
        : "every frame: one seed for all, so they stay alike; the set is made from them in order"}</span>
      <Check label={`snap to the set's colours (${SNAP_COLOURS}, from the frame sent first)`} checked={snap}
        onChange={(e) => setSnap(isChecked(e))} />
      {isEnhanced && <Check label="skip the prompt enhancer (faster)" checked={skipEnhancer}
        title="the instruction goes to the model as written" onChange={(e) => setSkipEnhancer(isChecked(e))} />}
    </>
  );
}

// The edit on the render line, its results as they land, and the new set made from them.
let asks = 0;

type EditResultsProps = {
  set: string; asked: Asked; taken: Set<string>; onClose: () => void; onMade: (built: Made) => void; onBanner: Toaster;
};

// The run asked once, with a key of its own per ask: this dialog's results, not an earlier one's.
function useEditResults(set: string, asked: Asked): EditRunState {
  const track = useProgress();
  const [key] = useState(() => `frame-edit:${set}:${++asks}`);
  // Until the effect below has asked, it is all still to come.
  const run = useEditRun(key) || { id: null, items: [], total: asked.total, ids: [], done: false, failed: null, lost: 0, made: null };
  useEffect(() => {
    startEdit(track, key, asked.body, `editing ${set}`, asked.total);
    return () => forgetEdit(key);
  }, []);
  return run;
}

function EditResults({ set, asked, taken, onClose, onMade, onBanner }: EditResultsProps): JSX.Element {
  const run = useEditResults(set, asked);
  const [chosen, setChosen] = useState<string | null>(null);
  const [name, setName] = useState(asked.name);
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);
  const { done, ids } = run;
  const pick = asked.one ? chosen : null;
  const use = asked.one ? (pick ? [pick] : []) : ids;
  const isClash = taken.has(name.trim());
  const make = () => {
    setBusy(true);
    // The order has the server's default; the schema marks it required, so the body is named as one.
    api.build.make({ render_ids: use, name: name.trim(), from_set: set, mode: isClash && replace ? "replace" : "new" } as BodyOf<"buildFrameSet">)
      .then(onMade)
      .catch((error) => { setBusy(false); onBanner.error(error); });
  };
  return (
    <Dialog label="edit with a pipeline" size="medium" className="fedit" locked={busy} onClose={onClose}>
      <DialogHeader title={asked.one ? "edit with a pipeline · pick one" : "edit with a pipeline"} step={set} onClose={onClose} />
      <div class="dialog-body fedit-picking">
        <ResultsLine set={set} asked={asked} run={run} />
        <EditTiles run={run} chosen={chosen} onChoose={asked.one ? setChosen : undefined} />
        {/* a done run has its list of what it made */}
        {asked.one && done && run.made!.length > 0 && !chosen && <p class="hint">click the one to keep</p>}
        <div class="fedit-make">
          <TextField label="new frame set" value={name} onInput={(e) => setName(e.currentTarget.value)} />
          {/* the Switch's change event comes from its checkbox input */}
          {isClash && <Switch label={`replace the set called ${name.trim()}`} checked={replace}
            onChange={(e) => setReplace((e.currentTarget as HTMLInputElement).checked)} />}
          <span class="hint">{plural(use.length, "frame")}, linked: edited from {set}. The rest stay in assets.</span>
        </div>
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn text" onClick={onClose}>close</button>
        <button type="button" class="btn filled"
          disabled={busy || !done || !use.length || !name.trim() || (isClash && !replace)}
          title={!done ? "wait for the edit to finish" : !use.length ? "choose a result first" : isClash && !replace ? "that name is taken" : ""}
          onClick={make}>{busy ? "making…" : `make ${name.trim() || "it"}`}</button>
      </div>
    </Dialog>
  );
}

// What was asked, and how far the run is: failed, done (with what it made), or still going.
function ResultsLine({ set, asked, run }: { set: string; asked: Asked; run: EditRunState }): JSX.Element {
  const { done, failed, lost, ids, made } = run;
  return (
    <>
      <p class="fedit-asked">“{asked.body.instruction}”</p>
      <p class="hint">{failed ? `the edit did not run: ${failed}`
        // a done run has its list of what it made
        : done ? `${plural(made!.length, "result")}${lost ? `, ${lost} not made` : ""} · kept in assets as edits of ${set}`
        : `${ids.length} of ${asked.total} · on the render line; closing this leaves it running`}</p>
    </>
  );
}
