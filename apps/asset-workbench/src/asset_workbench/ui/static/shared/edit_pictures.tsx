// "Edit with a pipeline…" on pictures (canvas G2): one or more pictures through a pipeline that
// takes a picture, with an instruction ("seen from behind", "recolour the scarf red"). Every
// picture the workflow takes is the picture. It is an `edit` render on the project's render line,
// as a frame set's edit is (`stages/build/frame_edit.js`); what it makes lands in the gallery as
// `<label> · edited`, linked in the history to the render it was made from, and the picture
// itself is never touched. A picture that is no render of this project (one kept from elsewhere,
// a board's) is copied into the project's references first, as change view does.
//
// Asking for the renders closes the dialog (make from canvas 2026-11-15, 4A): the title bar's
// jobs pill follows them, and its strip's "see the edits…" opens the results, after a reload too
// (state/dialog_sessions.ts holds the session; the shell draws the dialog, app/session_dialogs.tsx).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { Check } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { NumberField, TextArea } from "../ui/fields.js";
import { Chip } from "../ui/chip.js";
import { useProgress } from "../state/progress.js";
import { forgetSession, openDialog, sessionId, useSessionState } from "../state/dialog_sessions.js";
import { useLaunch } from "../state/dialog_watch.js";
import { EDIT_PRESETS, presetText, SEED_LIMIT, SNAP_COLOURS, canEdit, pipelineLabel, startEdit } from "./edit_render.js";
import { EditTiles, useEditRun } from "./edit_render.js";
import { Thumb } from "./thumb.js";
import type { EditRunState as EditRun } from "./edit_render.js";
import { useWorkflowPref, useWorkflows } from "./edit_workflows.js";
import { usePref } from "../lib/prefs.js";
import { useAnswer } from "../lib/hooks.js";
import { clamp } from "../lib/format.js";
import * as api from "../lib/api.js";
import { t, tn, tw } from "../lib/i18n.js";

// Whether a Check was ticked by the change it hears.
const isChecked = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

// Pictures shown in the "what goes in" strip; the rest are counted.
const SHOWN = 8;

// The dialog's kind among the dialog sessions; its session is `edit:<the pictures' keys>`.
export const EDIT = "edit";
// A picture to edit: a held render of this project (`render`), or a library entry (`library`).
export type EditPicture = { key: string; render?: string; library?: string; thumb: string; label?: string; seed?: number | null };
// What was put on the line: the edit's instruction, and how many images it makes.
type EditAsk = { instruction: string; total: number };
// Where the dialog had got: nothing asked yet, or the edit on the line.
type EditSession = { asked: EditAsk | null };

// What the dialog is opened with (kept with its session).
export type EditOpen = { pictures: EditPicture[] };

// The key the pictures' session goes by: the same pictures find the same edit again.
export const editKey = (pictures: ReadonlyArray<EditPicture>): string => pictures.map((picture) => picture.key).join("+");

// Edit with a pipeline opened on pictures, from any place: the shell draws it (app/session_dialogs.tsx).
export const openEdit = (pictures: EditPicture[]): void => openDialog(EDIT, editKey(pictures), { pictures });

const titleOf = (pictures: EditPicture[]): string =>
  tn(pictures.length, "edit {n} render with a pipeline", "edit {n} renders with a pipeline");

// The edit being set up: the pipeline and what it takes, the instruction, the seeds and the knobs.
function useEditForm(pictures: EditPicture[]) {
  const workflows = useWorkflows();
  // The pipeline a frame set's edit uses too: one choice for "edit with a pipeline" everywhere.
  const [workflow, setWorkflow] = useWorkflowPref("frame_edit.workflow", workflows, canEdit);
  const [slots] = useAnswer(() => (workflow ? api.generate.sources(workflow).then((answer) => answer.sources) : null), [workflow],
    { initial: [], empty: [] });
  const [instruction, setInstruction] = useState("");
  const [seeds, setSeeds] = usePref<number | string>("picture_edit.seeds", 4);
  const [sameSeed, setSameSeed] = usePref("picture_edit.same_seed", true);
  const [snap, setSnap] = usePref("picture_edit.snap", false);
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  const edits = workflows && workflows.filter(canEdit);
  const each = clamp(Number(seeds) || 1, 1, 8);
  const one = pictures.length === 1 ? pictures[0] : null;
  // One picture's own seed is the likeliest to keep it as it is; the seeds after it follow on.
  const hasSeed = !!one && one.seed != null;
  const seedFits = hasSeed && one!.seed! + each <= SEED_LIMIT;
  const chosen = (edits || []).find((one) => one.ref === workflow);
  return {
    edits, workflow, setWorkflow, slots: slots || [], instruction, setInstruction, seeds, setSeeds, setSameSeed, snap, setSnap,
    skipEnhancer, setSkipEnhancer, each, one, hasSeed, seedFits, fromSeed: sameSeed && seedFits, total: pictures.length * each,
    isEnhanced: !!chosen?.enhancer, isReady: !!(chosen && instruction.trim()),
  };
}

type EditForm = ReturnType<typeof useEditForm>;

// What goes in: the one render big, or a strip of them.
function EditInput({ pictures, one }: { pictures: EditPicture[]; one: EditPicture | null }): JSX.Element {
  return (
    <div class="fedit-in">
      <span class="fedit-cap">{t("what goes in")}</span>
      {one
        ? <Thumb className="fedit-big" src={one.thumb} alt={one.label || t("the render")} lazy={false} />
        : <div class="fedit-strip">
          {pictures.slice(0, SHOWN).map((picture) => <span class="fedit-frame" key={picture.key} title={picture.label || ""}>
            <Thumb src={picture.thumb} alt={picture.label || ""} /></span>)}
          {pictures.length > SHOWN && <span class="hint">{t("and {n} more", { n: pictures.length - SHOWN })}</span>}
        </div>}
      <span class="hint">{t("the renders stay as they are; what comes back is new")}</span>
    </div>
  );
}

// The pipeline and the pictures it takes, or what is needed when none can edit.
function PipelineField({ form }: { form: EditForm }): JSX.Element {
  const { edits, workflow, setWorkflow, slots } = form;
  return (
    <>
      {edits && !edits.length
        ? <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
          action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}</EmptyState>
        : <SelectBox label={t("pipeline")} value={workflow}
          options={(edits || []).map((one) => ({ value: one.ref, label: pipelineLabel(one), detail: tn(one.needs.length, "takes {n} picture", "takes {n} pictures") }))}
          onChange={(event) => setWorkflow(event.currentTarget.value)} />}
      {slots.length > 0 && <div class="fedit-slots">
        <span class="fedit-cap">{t("pictures")}</span>
        {slots.map((slot) => <div class="fedit-slot" key={slot.node}>
          <span>{slot.label} · {slot.node}</span><span class="fedit-gets">{t("← the render")}</span></div>)}
      </div>}
    </>
  );
}

// The instruction and its presets, the seeds, and the knobs.
function EditFields({ form, isMany }: { form: EditForm; isMany: boolean }): JSX.Element {
  const { one, hasSeed, seedFits, fromSeed } = form;
  return (
    <>
      <TextArea label={t("instruction")} rows={3} value={form.instruction} maxLength={4000}
        placeholder={t("the same character holding a staff, same outfit and colours…")}
        onInput={(event) => form.setInstruction(event.currentTarget.value)} />
      <div class="fedit-presets" role="group" aria-label={t("presets")}>
        {EDIT_PRESETS.map((preset) => <Chip key={preset.label} title={presetText(preset)} onClick={() => form.setInstruction(presetText(preset))}>{tw(preset.label)}</Chip>)}
      </div>
      <div class="fedit-row">
        <NumberField label={isMany ? t("seeds per render") : t("seeds")} value={form.seeds} min={1} max={8}
          onInput={(event) => form.setSeeds(event.currentTarget.value)} />
      </div>
      {hasSeed && <div><Check label={t("start from its seed ({seed})", { seed: one?.seed })} checked={fromSeed}
          disabled={!seedFits} title={seedFits ? "" : t("too high to count on from")}
          onChange={(event) => form.setSameSeed(isChecked(event))} />
        {!seedFits && <span class="hint">{t("too high to count on from")}</span>}</div>}
      <Check label={t("snap to its colours ({n}, from the first picture)", { n: SNAP_COLOURS })} checked={form.snap}
        onChange={(event) => form.setSnap(isChecked(event))} />
      {form.isEnhanced && <Check label={t("skip the prompt enhancer (faster)")} checked={form.skipEnhancer}
        title={t("the instruction goes to the model as written")} onChange={(event) => form.setSkipEnhancer(isChecked(event))} />}
    </>
  );
}

// The edit's body, as the render line takes it; `images` are the pictures as the line loads them.
function bodyOf(form: EditForm, images: string[]): Record<string, unknown> {
  return {
    workflow: form.workflow, images, instruction: form.instruction.trim(), seeds: form.each,
    tags: ["edited"],
    ...(form.fromSeed ? { seed: form.one?.seed } : {}),
    ...(form.snap ? { snap: SNAP_COLOURS } : {}),
    ...(form.isEnhanced && form.skipEnhancer ? { skip_enhancer: true } : {}),
  };
}

type EditPicturesDialogProps = { pictures: EditPicture[]; onClose: () => void };

// `pictures`: [{key, render | library, thumb, label, seed}]. They go in the order given.
export function EditPicturesDialog({ pictures, onClose }: EditPicturesDialogProps): JSX.Element {
  const id = sessionId(EDIT, editKey(pictures));
  const { state, update } = useSessionState<EditSession>(id, () => ({ asked: null }));
  if (state.asked) return <EditPicturesResults id={id} pictures={pictures} asked={state.asked} onClose={onClose} />;
  return <EditPicturesAsk id={id} pictures={pictures} onAsked={(asked) => update({ asked })} onClose={onClose} />;
}

// Putting the edit on the line: a picture that is no render here is copied into the project
// first; then the dialog closes and the jobs pill follows the renders.
function useBegin(id: string, pictures: EditPicture[], form: EditForm, onAsked: (asked: EditAsk) => void) {
  const track = useProgress();
  const launch = useLaunch(id);
  const action = useAction({ inline: true });
  const begin = () => action.run(async () => {
    const images = await Promise.all(pictures.map((picture) =>
      picture.render ?? api.generate.keepSource({ library_id: picture.library }).then((kept) => kept.id)));
    startEdit(track, `${id}:run`, bodyOf(form, images), t("editing {what}", { what: tn(pictures.length, "{n} picture", "{n} pictures") }), form.total);
    onAsked({ instruction: form.instruction.trim(), total: form.total });
    launch(tn(form.total, "rendering {n} edit. Carry on; it is followed in the title bar.",
      "rendering {n} edits. Carry on; they are followed in the title bar."));
  });
  return { begin, action };
}

type EditPicturesAskProps = EditPicturesDialogProps & { id: string; onAsked: (asked: EditAsk) => void };

function EditPicturesAsk({ id, pictures, onAsked, onClose }: EditPicturesAskProps): JSX.Element {
  const form = useEditForm(pictures);
  const { begin, action } = useBegin(id, pictures, form, onAsked);
  const { one, total, isReady } = form;
  const title = titleOf(pictures);
  return (
    <Dialog label={title} size="medium" className="fedit" locked={action.busy} onClose={onClose}>
      <DialogHeader title={title} step={one ? one.label || t("seed {seed}", { seed: one.seed ?? "" }) : ""} onClose={onClose} />
      <div class="dialog-body fedit-body">
        <EditInput pictures={pictures} one={one} />
        <div class="fedit-form">
          <PipelineField form={form} />
          <EditFields form={form} isMany={pictures.length > 1} />
          {action.problem && <p class="rot-err" role="alert">{action.problem}</p>}
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{tn(total, "{n} render on the render line", "{n} renders on the render line")} · {t("kept in assets as edits, linked to what they were made from")}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!isReady || action.busy}
          title={!isReady ? t("choose a pipeline and write an instruction") : ""} onClick={begin}>{tn(total, "render {n}", "render {n}")}</button>
      </div>
    </Dialog>
  );
}

// How far the edit has got: not run, done (with what it did not make), or on the line.
function progressLine(run: EditRun, total: number): string {
  const { done, failed, lost, ids, made } = run;
  if (failed) return t("the edit did not run: {why}", { why: failed });
  if (!done) return t("{done} of {total} · on the render line; closing this leaves it running", { done: ids.length, total });
  const results = tn((made || []).length, "{n} result", "{n} results");
  return lost ? t("{made}, {lost} not made · in assets as edits", { made: results, lost }) : t("{made} · in assets as edits", { made: results });
}

type EditPicturesResultsProps = { id: string; pictures: EditPicture[]; asked: EditAsk; onClose: () => void };

// The edit on the render line and its results as they land. They are in the gallery already; this
// only shows them, so closing it leaves the edit running. Done, the session is forgotten: the
// same pictures then start a new edit.
function EditPicturesResults({ id, pictures, asked, onClose }: EditPicturesResultsProps): JSX.Element {
  const run = useEditRun(`${id}:run`);
  const isOver = !run || run.done || !!run.failed;
  const title = titleOf(pictures);
  const finish = () => { if (isOver) forgetSession(id); onClose(); };
  return (
    <Dialog label={title} size="medium" className="fedit" onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body fedit-picking">
        <p class="fedit-asked">“{asked.instruction}”</p>
        <p class="hint">{run ? progressLine(run, asked.total) : t("no longer on the render line; what it made is in assets")}</p>
        {run && <EditTiles run={run} />}
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn filled" onClick={finish}>{isOver ? t("done") : t("close")}</button>
      </div>
    </Dialog>
  );
}
