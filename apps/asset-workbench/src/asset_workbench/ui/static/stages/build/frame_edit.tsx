// "Edit with a pipeline…" on a frame set (feature ideas canvas, 4A·1 and 4A·2; named for no one
// model since canvas G2): frames of a set through a pipeline that takes a picture, with an
// instruction ("seen from behind", "recolour the scarf red"). The picture the workflow edits is
// the frame; a reference beside it gets nothing, the frame again or another picture, as a
// picture's edit asks (PictureSlotRows). It runs on the project's render line (kind "edit");
// what comes back is held in the gallery as edits of the set. One frame: pick one of its seeds.
// Several: one seed for all, and the results in order. Either way the pick becomes a new set
// linked to this one; this one is never touched.
//
// A session dialog (gaps canvas 2026-11-15, rows 7 and 8): any place opens it with
// `openFrameEdit` on any set of the game (the set bar, a set's tile), it closes when its renders
// are on the line, and the jobs pill opens it again on the results, where the new set is made.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { forgetSession, sessionId, useSessionState } from "../../state/dialog_sessions.js";
import { FRAME_EDIT } from "../../shared/set_make.js";
import type { FrameEditOpen } from "../../shared/set_make.js";
import { useLaunch } from "../../state/dialog_watch.js";
import { EmptyState, GoTo } from "../../ui/empty.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useAction } from "../../ui/action.js";
import { Segmented, Switch } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { Captioned, TextArea, TextField } from "../../ui/fields.js";
import { Chip } from "../../ui/chip.js";
import type { EditPreset } from "../../shared/edit_render.js";
import { EditTiles, RunCompare } from "../../shared/edit_tiles.js";
import { PictureSlotRows, slotsBody, usePictureSlots } from "../../shared/edit_slots.js";
import type { PictureSlots } from "../../shared/edit_slots.js";
import { FrameStrip } from "../../shared/viewer_shell.js";
import { EDIT_PRESETS, presetText, SNAP_COLOURS, canEdit, pipelineLabel, startEdit, useEditRun } from "../../shared/edit_render.js";
import type { EditRunState } from "../../shared/edit_render.js";
import { useProgress } from "../../state/progress.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import type { Toaster } from "../../ui/banner.js";
import { RenderOptions } from "../../shared/render_options.js";
import { t, tn, tw } from "../../lib/i18n.js";

type Pipeline = Answer<"listWorkflows">["workflows"][number];
type Slot = Answer<"getSourceFields">["sources"][number];
// The render once asked: what it was asked with, whether one frame, the name suggested, how many.
type Asked = { body: { instruction: string } & Record<string, unknown>; one: boolean; name: string; total: number };
type Made = Answer<"buildFrameSet">;

// A frame of the set, whichever set is open in compose.
const frameUrl = (set: string, index: number, width: number): string => api.framesets.thumbUrl(null, set, width, index);

type FrameEditSession = { asked: Asked | null };

type FrameEditSheetProps = FrameEditOpen & { onClose: () => void; onMade: (built: Made) => void; onBanner: Toaster };

// `onMade(built)` hears the new set once it is made.
export function FrameEditSheet({ set, count, taken, frame = 0, onClose, onMade, onBanner }: FrameEditSheetProps): JSX.Element {
  const id = sessionId(FRAME_EDIT, set);
  const { state, update } = useSessionState<FrameEditSession>(id, () => ({ asked: null }));
  const track = useProgress();
  const launch = useLaunch(id);
  const ask = (asked: Asked): void => {
    startEdit(track, `${id}:run`, asked.body, t("editing {set}", { set }), asked.total);
    update({ asked });
    launch(tn(asked.total, "rendering {n} edit of {set}. Carry on; it is followed in the title bar.",
      "rendering {n} edits of {set}. Carry on; it is followed in the title bar.", { set }));
  };
  const made = (built: Made): void => { forgetSession(id); onMade(built); };
  if (state.asked) {
    return <EditResults id={id} set={set} asked={state.asked} taken={new Set(taken)} onClose={onClose} onMade={made} />;
  }
  return <EditAsk set={set} count={count} first={frame} onClose={onClose} onBanner={onBanner} onAsk={ask} />;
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
function useEditAsk(first: number) {
  const [instruction, setInstruction] = useState("");
  const [suffix, setSuffix] = useState("edit");
  const [mode, setMode] = useState("one");
  const [frame, setFrame] = useState(first);
  const [seeds, setSeeds] = useState(4);
  const [snap, setSnap] = usePref("frame_edit.snap", true);
  // The instruction straight to the model, past a prompt enhancer: the slow part of a Qwen edit.
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  // A preset's name suggests the new set's.
  const choose = (preset: EditPreset) => { setInstruction(presetText(preset)); setSuffix(preset.name); };
  return { instruction, setInstruction, suffix, mode, setMode, frame, setFrame, seeds, setSeeds, snap, setSnap, skipEnhancer, setSkipEnhancer, choose };
}

type Ask = ReturnType<typeof useEditAsk>;
type Pipelines = ReturnType<typeof useEditPipelines>;

type EditAskProps = { set: string; count: number; first: number; onClose: () => void; onBanner: Toaster; onAsk: (asked: Asked) => void };

function EditAsk({ set, count, first, onClose, onBanner, onAsk }: EditAskProps): JSX.Element {
  const pipelines = useEditPipelines(onBanner);
  const pictureSlots = usePictureSlots(pipelines.slots, pipelines.workflow);
  const ask = useEditAsk(first);
  const { workflows, workflow } = pipelines;
  const { mode, frame, instruction } = ask;
  const frames = mode === "one" ? [frame] : [...Array(count).keys()];
  const perFrame = mode === "one" ? ask.seeds : 1;
  const total = frames.length * perFrame;
  const isReady = !!workflow && !!instruction.trim() && (workflows || []).some((pipeline) => pipeline.ref === workflow);
  const isEnhanced = !!(workflows || []).find((pipeline) => pipeline.ref === workflow)?.enhancer;
  const send = () => onAsk({
    body: { workflow, set, frames, instruction: instruction.trim(), seeds: perFrame,
      ...(pictureSlots.slots.length ? { slots: slotsBody(pictureSlots.slots, pictureSlots.chosen) } : {}),
      ...(ask.snap ? { snap: SNAP_COLOURS } : {}), ...(isEnhanced && ask.skipEnhancer ? { skip_enhancer: true } : {}) },
    one: mode === "one", name: `${set}-${ask.suffix}`, total,
  });
  return (
    <Dialog label={t("edit with a pipeline")} size="large" className="fedit" onClose={onClose}>
      <DialogHeader title={t("edit with a pipeline")} step={set} onClose={onClose} />
      <div class="dialog-body fedit-body">
        <FrameIn set={set} count={count} ask={ask} />
        <div class="fedit-form">
          <PipelineFields pipelines={pipelines} pictureSlots={pictureSlots} />
          <AskFields ask={ask} count={count} isEnhanced={isEnhanced} />
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{mode === "one"
          ? tn(total, "{n} render on the render line · you pick one · a new set", "{n} renders on the render line · you pick one · a new set")
          : tn(total, "{n} render on the render line · a new set", "{n} renders on the render line · a new set")}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!isReady}
          title={!isReady ? t("choose a pipeline and write an instruction") : ""}
          onClick={send}>{tn(total, "render {n} edit", "render {n} edits")}</button>
      </div>
    </Dialog>
  );
}

// What goes in: the frame sent, and with one frame, the strip to choose it from.
function FrameIn({ set, count, ask }: { set: string; count: number; ask: Ask }): JSX.Element {
  const { frame, setFrame, mode } = ask;
  return (
    <div class="fedit-in">
      <span class="field-cap">{t("what goes in")}</span>
      <img class="fedit-big" src={frameUrl(set, frame, 320)} alt={t("frame {n} of {set}", { n: frame + 1, set })} />
      <span class="hint">{t("frame {n} of {set}", { n: frame + 1, set })}</span>
      {mode === "one" && <FrameStrip className="fedit-frames" label={t("the frame to send")} count={count} index={frame}
        onPick={setFrame} cell={(at) => <img src={frameUrl(set, at, 96)} alt="" loading="lazy" />} />}
    </div>
  );
}

// The pipeline to run (or where to get one), and what each picture it takes gets.
function PipelineFields({ pipelines, pictureSlots }: { pipelines: Pipelines; pictureSlots: PictureSlots }): JSX.Element {
  const { workflows, workflow, setWorkflow } = pipelines;
  return (
    <>
      {workflows && !workflows.length
        ? <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
            action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}</EmptyState>
        : <Captioned label={t("pipeline")}><SelectBox label={t("pipeline")} value={workflow}
            options={(workflows || []).map((pipeline) => ({ value: pipeline.ref, label: pipelineLabel(pipeline), detail: tn(pipeline.needs.length, "image · {n} picture", "image · {n} pictures") }))}
            onChange={(e) => setWorkflow(e.currentTarget.value)} /></Captioned>}
      <PictureSlotRows state={pictureSlots} subject="frame" />
    </>
  );
}

// The instruction and its presets, one frame or all, the seeds, and the options.
function AskFields({ ask, count, isEnhanced }: { ask: Ask; count: number; isEnhanced: boolean }): JSX.Element {
  const { instruction, setInstruction, mode, setMode, seeds, setSeeds, snap, setSnap, skipEnhancer, setSkipEnhancer, choose } = ask;
  return (
    <>
      <TextArea label={t("instruction")} rows="3" value={instruction} maxLength={4000}
        placeholder={t("the same character seen from behind, same pose…")}
        onInput={(e) => setInstruction(e.currentTarget.value)} />
      <div class="fedit-presets" role="group" aria-label={t("presets")}>
        {EDIT_PRESETS.map((preset) => <Chip key={preset.label} title={presetText(preset)} onClick={() => choose(preset)}>{tw(preset.label)}</Chip>)}
      </div>
      <Captioned label={t("frames")}>
        <Segmented label={t("frames")} value={mode} onChange={setMode}
          options={[["one", t("this frame")], ["all", t("every frame ({n})", { n: count })]]} />
      </Captioned>
      <span class="hint">{mode === "one"
        ? t("one frame: you pick from the seeds")
        : t("every frame: one seed for all, so they stay alike; the set is made from them in order")}</span>
      <RenderOptions seeds={seeds} onSeeds={setSeeds} oneSeed={mode === "all"}
        snap={{ checked: snap, onChange: setSnap, label: t("snap to the set's colours ({n}, from the frame sent first)", { n: SNAP_COLOURS }) }}
        enhancer={isEnhanced ? { checked: skipEnhancer, onChange: setSkipEnhancer } : null} />
    </>
  );
}

// The edit on the render line, its results as they land, and the new set made from them.
type EditResultsProps = {
  id: string; set: string; asked: Asked; taken: Set<string>; onClose: () => void; onMade: (built: Made) => void;
};

// The session's run, as far as it is; one the line no longer holds made nothing to pick from.
function useEditResults(id: string, asked: Asked): EditRunState {
  return useEditRun(`${id}:run`) || { id: null, items: [], total: asked.total, ids: [], done: true, failed: null, lost: asked.total, made: [] };
}

function EditResults({ id, set, asked, taken, onClose, onMade }: EditResultsProps): JSX.Element {
  const run = useEditResults(id, asked);
  const [chosen, setChosen] = useState<string | null>(null);
  const [name, setName] = useState(asked.name);
  const [replace, setReplace] = useState(false);
  const { busy, problem, run: act } = useAction({ inline: true });
  const { done, ids } = run;
  const pick = asked.one ? chosen : null;
  const use = asked.one ? (pick ? [pick] : []) : ids;
  const isClash = taken.has(name.trim());
  // The order has the server's default; the schema marks it required, so the body is named as one.
  const make = () => act(() => api.build.make({ render_ids: use, name: name.trim(), from_set: set,
    mode: isClash && replace ? "replace" : "new" } as BodyOf<"buildFrameSet">), { onDone: onMade });
  return (
    <Dialog label={t("edit with a pipeline")} size="large" className="fedit" locked={busy} onClose={onClose}>
      <DialogHeader title={asked.one ? t("edit with a pipeline · pick one") : t("edit with a pipeline")} step={set} onClose={onClose} />
      <div class="dialog-body fedit-picking">
        <ResultsLine set={set} asked={asked} run={run} />
        <EditTiles run={run} chosen={chosen} onChoose={asked.one ? setChosen : undefined} />
        {/* a done run has its list of what it made */}
        {asked.one && done && run.made!.length > 0 && !chosen && <p class="hint">{t("tick the one to keep; a click enlarges it")}</p>}
        <RunCompare run={run} />
        <div class="fedit-make">
          <Captioned label={t("new frame set")}>
            <TextField bare label={t("new frame set")} value={name} onInput={(e) => setName(e.currentTarget.value)} /></Captioned>
          {/* the Switch's change event comes from its checkbox input */}
          {isClash && <Switch label={t("replace the set called {name}", { name: name.trim() })} checked={replace}
            onChange={(e) => setReplace((e.currentTarget as HTMLInputElement).checked)} />}
          <span class="hint">{tn(use.length, "{n} frame, linked: edited from {set}. The rest stay in assets.",
            "{n} frames, linked: edited from {set}. The rest stay in assets.", { set })}</span>
        </div>
        <DialogError error={problem} />
      </div>
      <div class="dialog-footer">
        {done && <button type="button" class="btn text" disabled={busy} title={t("the results stay in assets; no set is made")}
          onClick={() => { forgetSession(id); onClose(); }}>{t("let it go")}</button>}
        <button type="button" class="btn text" onClick={onClose}>{t("close")}</button>
        <button type="button" class="btn filled"
          disabled={busy || !done || !use.length || !name.trim() || (isClash && !replace)}
          title={!done ? t("wait for the edit to finish") : !use.length ? t("choose a result first") : isClash && !replace ? t("that name is taken") : ""}
          onClick={make}>{busy ? t("making…") : name.trim() ? t("make {name}", { name: name.trim() }) : t("make it")}</button>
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
      <p class="hint">{failed ? t("the edit failed: {why}", { why: failed })
        // a done run has its list of what it made
        : done ? (lost
          ? tn(made!.length, "{n} result, {lost} not made · kept in assets as edits of {set}", "{n} results, {lost} not made · kept in assets as edits of {set}", { lost, set })
          : tn(made!.length, "{n} result · kept in assets as edits of {set}", "{n} results · kept in assets as edits of {set}", { set }))
        : t("{n} of {total} · on the render line; closing this leaves it running", { n: ids.length, total: asked.total })}</p>
    </>
  );
}
