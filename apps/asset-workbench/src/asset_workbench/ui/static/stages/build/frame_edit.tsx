// "Edit with a pipeline…" on a frame set (feature ideas canvas, 4A·1 and 4A·2; named for no one
// model since canvas G2): frames of a set through a pipeline that takes a picture, with an
// instruction ("seen from behind", "recolour the scarf red"). The picture the workflow edits is
// the frame; a reference beside it gets nothing, the frame again or another picture, as a
// picture's edit asks (SlotStage). It runs on the project's render line (kind "edit");
// what comes back is held in the gallery as edits of the set. One frame: pick one of its seeds.
// Several: one seed for all, and the results in order. Either way the pick becomes a new set
// linked to this one; this one is never touched.
//
// A session dialog (gaps canvas 2026-11-15, rows 7 and 8): any place opens it with
// `openFrameEdit` on any set of the game (the set bar, a set's tile), it closes when its renders
// are on the line, and the jobs pill opens it again on the results, where the new set is made.
// Closed before either, what was asked for (`askDrafts`) and what was picked (`pickDrafts`) stay
// with the set until it is sent, or the set made.
//
// Asked, it is a tool (approved 2026-12-19, D22): the pictures the pipeline takes stand on the
// stage with their node names, a reference a slot with its switch under it, the set's frames in a
// strip below; the pipeline, the instruction, the frames and the options in the column.

import type { JSX } from "preact";
import { forgetSession, sessionId, useSessionState } from "../../state/dialog_sessions.js";
import { FRAME_EDIT } from "../../shared/set_make.js";
import type { FrameEditOpen } from "../../shared/set_make.js";
import { useLaunch } from "../../state/dialog_watch.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { PaneBar, PaneScroll, TwoPane } from "../../ui/two_pane.js";
import { DialogError } from "../../ui/dialog_error.js";
import { useAction } from "../../ui/action.js";
import { Segmented } from "../../ui/toggles.js";
import { IfTaken, SetNameField, setCommitWords, useSetName } from "../../shared/replace_set.js";
import { Captioned, TextArea } from "../../ui/fields.js";
import { Chip } from "../../ui/chip.js";
import type { EditPreset } from "../../shared/edit_render.js";
import { EditTiles, RunCompare } from "../../shared/edit_tiles.js";
import { ResultPane, useResultLook } from "./frame_edit_compare.js";
import { SlotStage, slotsBody, usePictureSlots } from "../../shared/edit_slots.js";
import type { PictureSlots } from "../../shared/edit_slots.js";
import { FrameStrip } from "../../shared/viewer_shell.js";
import { EDIT_PRESETS, presetText, SNAP_COLOURS, canEdit, startEdit, useEditRun } from "../../shared/edit_render.js";
import type { EditRunState } from "../../shared/edit_render.js";
import { useProgress } from "../../state/progress.js";
import { usePref } from "../../lib/prefs.js";
import * as api from "../../lib/api.js";
import { useEditPipeline } from "../../shared/edit_workflows.js";
import { EditPipelineField } from "../../shared/pipeline_needs.js";
import { RenderOptions } from "../../shared/render_options.js";
import { useBackdrop } from "../../shared/backdrop.js";
import { sendBody, sendOption, useSendSide } from "../../shared/send_side.js";
import type { SendSide } from "../../shared/send_side.js";
import { t, tn, tw } from "../../lib/i18n.js";
import { createDrafts, onOwnerGone, useDraft } from "../../lib/unsaved.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { PROMPT_MAX } from "../../shared/edit_modes.js";
import { useComfyDown } from "../../state/comfy.js";

// The render once asked: what it was asked with, whether one frame, the name suggested, how many.
type Asked = { body: { instruction: string; frames: number[] } & Record<string, unknown>; one: boolean; name: string; total: number };
type Made = Answer<"buildFrameSet">;

// A frame of the set, whichever set is open in compose.
const frameUrl = (set: string, index: number, width: number): string => api.framesets.thumbUrl(null, set, width, index);

type FrameEditSession = { asked: Asked | null };

// By set: the edit being asked for, and the result picked and the name typed for the new set.
type AskDraft = { instruction: string; suffix: string; mode: string; frame: number; seeds: number };
const askDrafts = createDrafts<AskDraft>({ asks: (kept) => !!kept.instruction });
type PickDraft = { chosen: string | null; name: string | null };
const NOT_PICKED: PickDraft = { chosen: null, name: null };
const pickDrafts = createDrafts<PickDraft>({ asks: () => false });
// A set removed takes what was asked for it along; one renamed keeps it.
onOwnerGone((owner) => {
  if (owner.kind !== "set") return;
  for (const drafts of [askDrafts, pickDrafts]) { if (owner.now) drafts.move(owner.id, owner.now, owner.game); else drafts.forget(owner.id, owner.game); }
});

type FrameEditSheetProps = FrameEditOpen & { onClose: () => void; onMade: (built: Made) => void };

// `onMade(built)` hears the new set once it is made.
export function FrameEditSheet({ set, count, taken, frame = 0, onClose, onMade }: FrameEditSheetProps): JSX.Element {
  const id = sessionId(FRAME_EDIT, set);
  const { state, update } = useSessionState<FrameEditSession>(id, () => ({ asked: null }));
  const track = useProgress();
  const launch = useLaunch(id);
  const ask = (asked: Asked): void => {
    startEdit(track, `${id}:run`, asked.body, t("editing {set}", { set }), asked.total);
    askDrafts.forget(set);
    pickDrafts.forget(set); // the ones of an edit before
    update({ asked });
    launch(tn(asked.total, "rendering {n} edit of {set}. Carry on; it is followed in the title bar.",
      "rendering {n} edits of {set}. Carry on; it is followed in the title bar.", { set }));
  };
  const made = (built: Made): void => { pickDrafts.forget(set); forgetSession(id); onMade(built); };
  if (state.asked) {
    return <EditResults id={id} set={set} asked={state.asked} taken={new Set(taken)} onClose={onClose} onMade={made} />;
  }
  return <EditAsk set={set} count={count} first={frame} onClose={onClose} onAsk={ask} />;
}

// What is asked: the instruction, the new set's suffix, one frame or all, the seeds, the options.
function useEditAsk(set: string, count: number, first: number) {
  const { draft, set: change } = useDraft(askDrafts, set, { instruction: "", suffix: "edit", mode: "one", frame: first, seeds: 4 });
  const [snap, setSnap] = usePref("frame_edit.snap", true);
  // The instruction straight to the model, past a prompt enhancer: the slow part of a Qwen edit.
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  const backdrop = useBackdrop();
  // A preset's name suggests the new set's.
  const choose = (preset: EditPreset) => { change({ instruction: presetText(preset), suffix: preset.name }); backdrop.follow(preset.prompt); };
  return { ...draft, frame: Math.min(draft.frame, count - 1), snap, setSnap, skipEnhancer, setSkipEnhancer, backdrop, choose,
    setInstruction: (instruction: string) => change({ instruction }), setMode: (mode: string) => change({ mode }),
    setFrame: (frame: number) => change({ frame }), setSeeds: (seeds: number) => change({ seeds }) };
}

type Ask = ReturnType<typeof useEditAsk>;

type EditAskProps = { set: string; count: number; first: number; onClose: () => void; onAsk: (asked: Asked) => void };

function EditAsk({ set, count, first, onClose, onAsk }: EditAskProps): JSX.Element {
  // The pipelines that take a picture: the same choice as editing pictures (shared/edit_workflows.ts).
  const pipelines = useEditPipeline("frame_edit.workflow", canEdit);
  const pictureSlots = usePictureSlots(pipelines.slots, pipelines.workflow);
  const ask = useEditAsk(set, count, first);
  const { workflows, workflow } = pipelines;
  // A frame has no address at its own size, so the sides' rows say no sizes; what is sent is the same.
  const sendSide = useSendSide(workflow, workflows, null);
  const { mode, frame, instruction } = ask;
  const frames = mode === "one" ? [frame] : [...Array(count).keys()];
  const perFrame = mode === "one" ? ask.seeds : 1;
  const total = frames.length * perFrame;
  const isReady = !!workflow && !!instruction.trim() && (workflows || []).some((pipeline) => pipeline.ref === workflow);
  const isComfyDown = useComfyDown({ pipeline: workflow }); // the edit renders: off while its ComfyUI is down, the notice says why
  const isEnhanced = !!(workflows || []).find((pipeline) => pipeline.ref === workflow)?.enhancer;
  const send = () => onAsk({
    body: { workflow, set, frames, instruction: instruction.trim(), seeds: perFrame, backdrop: ask.backdrop.value,
      ...(pictureSlots.slots.length ? { slots: slotsBody(pictureSlots.slots, pictureSlots.chosen) } : {}),
      ...(ask.snap ? { snap: SNAP_COLOURS } : {}), ...(isEnhanced && ask.skipEnhancer ? { skip_enhancer: true } : {}), ...sendBody(sendSide) },
    one: mode === "one", name: `${set}-${ask.suffix}`, total,
  });
  const isOne = mode === "one";
  return (
    <Dialog label={t("edit with a pipeline")} size="tool" className="fedit" onClose={onClose}>
      <DialogHeader title={t("edit {set} with a pipeline", { set })} onClose={onClose} />
      <TwoPane main={<FrameIn set={set} count={count} ask={ask} pictureSlots={pictureSlots} />} side={<>
        <ComfyNotice compact pipeline={workflow} />
        <EditPipelineField workflows={pipelines.workflows} workflow={pipelines.workflow} onWorkflow={pipelines.setWorkflow} />
        <AskFields ask={ask} count={count} isEnhanced={isEnhanced} sendSide={sendSide} />
      </>} />
      <DialogFoot onCancel={onClose} onCommit={send} disabled={!isReady || isComfyDown}
        outcome={isOne
          ? tn(total, "{n} render on the render line · you pick one · a new set", "{n} renders on the render line · you pick one · a new set")
          : tn(total, "{n} render on the render line · one seed for all · a new set", "{n} renders on the render line · one seed for all · a new set")}
        title={!isReady ? t("choose a pipeline and write an instruction") : ""}
        commit={tn(total, "render {n} edit", "render {n} edits")} />
    </Dialog>
  );
}

// What goes in (a tool's left, approved 2026-12-19, D22): the pictures the pipeline takes on the
// stage, the frame shown the one worked on, and the strip of the set's frames under it, which
// chooses the frame sent (one frame) or the one shown (every frame).
function FrameIn({ set, count, ask, pictureSlots }: { set: string; count: number; ask: Ask; pictureSlots: PictureSlots }): JSX.Element {
  const { frame, setFrame, mode } = ask;
  const alt = t("frame {n} of {set}", { n: frame + 1, set });
  return (
    <>
      <PaneBar><span class="field-cap">{t("what goes in")}</span>
        <span class="hint">{mode === "one" ? alt : t("every frame of {set}, one after the other · frame {n} shown", { set, n: frame + 1 })}</span></PaneBar>
      <SlotStage state={pictureSlots} subject="frame" picture={() => <img class="fedit-big" src={frameUrl(set, frame, 320)} alt={alt} />} />
      <FrameStrip className="fedit-frames" label={t("the frame to send")} count={count} index={frame}
        onPick={setFrame} cell={(at) => <img src={frameUrl(set, at, 96)} alt="" loading="lazy" />} />
    </>
  );
}

// The instruction and its presets, one frame or all, the seeds, and the options (the longest side
// sent among them).
function AskFields({ ask, count, isEnhanced, sendSide }: { ask: Ask; count: number; isEnhanced: boolean; sendSide: SendSide }): JSX.Element {
  const { instruction, setInstruction, mode, setMode, seeds, setSeeds, snap, setSnap, skipEnhancer, setSkipEnhancer, choose } = ask;
  return (
    <>
      <TextArea label={t("instruction")} rows="3" value={instruction} maxLength={PROMPT_MAX}
        placeholder={t("the same character seen from behind, same pose…")}
        onInput={(e) => setInstruction(e.currentTarget.value)} />
      <div class="fedit-presets" role="group" aria-label={t("presets")}>
        {EDIT_PRESETS.map((preset) => <Chip key={preset.label} title={presetText(preset)} onClick={() => choose(preset)}>{tw(preset.label)}</Chip>)}
      </div>
      <Captioned label={t("frames")}>
        <Segmented label={t("frames")} wide value={mode} onChange={setMode}
          options={[["one", t("this frame")], ["all", t("every frame ({n})", { n: count })]]} />
      </Captioned>
      <span class="hint">{mode === "one"
        ? t("one frame: you pick from the seeds")
        : t("several: one seed for all, and the results in order")}</span>
      <RenderOptions seeds={seeds} onSeeds={setSeeds} oneSeed={mode === "all"}
        snap={{ checked: snap, onChange: setSnap, label: t("snap to the set's colours ({n}, from the frame sent first)", { n: SNAP_COLOURS }) }}
        backdrop={{ choice: ask.backdrop, prompts: [instruction] }}
        enhancer={isEnhanced ? { checked: skipEnhancer, onChange: setSkipEnhancer } : null} knobs={sendOption(sendSide)} />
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
  const { draft: { chosen, name: typed }, set: keepPick, forget } = useDraft(pickDrafts, set, NOT_PICKED);
  const setChosen = (picked: string | null): void => keepPick({ chosen: picked });
  const look = useResultLook(run.items, asked.body.frames || [], asked.one);
  const setName = useSetName({ given: taken, suggest: asked.name, kept: { name: typed, keep: (next) => keepPick({ name: next }) } });
  const name = setName.clean;
  const { busy, problem, run: act } = useAction({ inline: true });
  const { done, ids } = run;
  const pick = asked.one ? chosen : null;
  const use = asked.one ? (pick ? [pick] : []) : ids;
  // The order has the server's default; the schema marks it required, so the body is named as one.
  const make = () => act(() => api.build.make({ render_ids: use, name, from_set: set,
    mode: setName.sent } as BodyOf<"buildFrameSet">), { onDone: onMade });
  return (
    <Dialog label={t("edit with a pipeline")} size="tool" className="fedit" locked={busy} onClose={onClose} onKey={look.keys}>
      <DialogHeader title={t("edit {set} with a pipeline", { set })} onClose={onClose} />
      <TwoPane main={<PaneScroll>
        <ResultsLine set={set} asked={asked} run={run} />
        <div class="fedit-look">
          <ResultPane set={set} look={look} chosen={chosen} onChoose={asked.one ? setChosen : null} />
          <EditTiles run={run} chosen={chosen} onChoose={asked.one ? setChosen : undefined}
            looked={look.looked?.id} onLook={look.setLooked} />
        </div>
        {/* a done run has its list of what it made */}
        {asked.one && done && run.made!.length > 0 && !chosen && <p class="hint">{t("tick the one to keep; a click compares it with the frame")}</p>}
        <RunCompare run={run} />
      </PaneScroll>} side={<>
        <SetNameField set={setName} label={t("new frame set")} />
        <IfTaken set={setName} />
        <span class="hint">{tn(use.length, "{n} frame, linked: edited from {set}. The rest stay in assets.",
          "{n} frames, linked: edited from {set}. The rest stay in assets.", { set })}</span>
        <DialogError error={problem} />
      </>} />
      <DialogFoot onCancel={onClose} cancelLabel={t("close")} onCommit={make} busy={busy} busyLabel={t("making…")}
        second={done ? { label: t("let it go"), title: t("the results stay in assets; no set is made"), onClick: () => { forget(); forgetSession(id); onClose(); } } : null}
        disabled={!done || !use.length || !name || setName.needsChoice}
        title={!done ? t("wait for the edit to finish") : !use.length ? t("choose a result first") : setName.needsChoice ? t("that name is taken") : ""}
        commit={setCommitWords(setName)} danger={setName.sent === "replace"} />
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
