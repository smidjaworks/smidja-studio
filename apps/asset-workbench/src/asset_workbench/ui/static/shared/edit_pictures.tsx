// "Edit with a pipeline…" on pictures (canvas G2): one or more pictures through a pipeline that
// takes a picture, with an instruction ("seen from behind", "recolour the scarf red"). Every
// picture the workflow takes is the picture. It is an `edit` render on the project's render line,
// as a frame set's edit is (`stages/build/frame_edit.js`); what it makes lands in the gallery as
// `<label> · edited`, linked in the history to the render it was made from, and the picture
// itself is never touched. A picture that is no render of this project (one kept from elsewhere,
// a board's) is copied into the project's references first, as change view does.
//
// "A variant…" is the same dialog on one picture (make from canvas 2026-11-15, 2A; edit_modes.ts):
// its text is the prompt that made the picture, filled in to be changed (variant_prompt.tsx), its
// results are `<label> · variant`, and "open in generate" hands the picture and the prompt to the
// prompts step as a row instead (app/variant_generate.ts).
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
import { EDIT, EDIT_MODE, VARIANT, VARIANT_MODE } from "./edit_modes.js";
import type { EditMode, EditPicture } from "./edit_modes.js";
import { useWorkflowPref, useWorkflows } from "./edit_workflows.js";
import { VariantPrompt, useOwnPrompt } from "./variant_prompt.js";
import { usePref } from "../lib/prefs.js";
import { useAnswer } from "../lib/hooks.js";
import { clamp } from "../lib/format.js";
import * as api from "../lib/api.js";
import { t, tn, tw } from "../lib/i18n.js";

export { EDIT, VARIANT };
export type { EditPicture };

// Whether a Check was ticked by the change it hears.
const isChecked = (event: Event): boolean => (event.currentTarget as HTMLInputElement).checked;

// Pictures shown in the "what goes in" strip; the rest are counted.
const SHOWN = 8;
// How much of what was asked the results show (and the session keeps): a variant's is a whole prompt.
const ASKED_SHOWN = 1200;

// What was put on the line: the edit's instruction, and how many images it makes.
type EditAsk = { instruction: string; total: number };
// Where the dialog had got: nothing asked yet, or the edit on the line.
type EditSession = { asked: EditAsk | null };

// What the dialog is opened with (kept with its session); `variant` is a variant of the one picture.
export type EditOpen = { pictures: EditPicture[]; variant?: boolean };
// A variant handed to generate instead: the row's label and words, the picture and its own prompt.
export type VariantRow = { label: string; prompt: string; own?: string; picture: { render?: string; library?: string; name?: string } };

// The key the pictures' session goes by: the same pictures find the same edit again.
export const editKey = (pictures: ReadonlyArray<EditPicture>): string => pictures.map((picture) => picture.key).join("+");

// Edit with a pipeline opened on pictures, from any place: the shell draws it (app/session_dialogs.tsx).
export const openEdit = (pictures: EditPicture[]): void => openDialog(EDIT, editKey(pictures), { pictures });
// A variant opened on one picture, the same way.
export const openVariant = (picture: EditPicture): void => openDialog(VARIANT, picture.key, { pictures: [picture], variant: true });

// The edit being set up: the pipeline and what it takes, the instruction, the seeds and the knobs.
function useEditForm(pictures: EditPicture[], mode: EditMode) {
  const workflows = useWorkflows();
  // The pipeline a frame set's edit uses too: one choice for "edit with a pipeline" everywhere.
  const [workflow, setWorkflow] = useWorkflowPref("frame_edit.workflow", workflows, canEdit);
  const [slots] = useAnswer(() => (workflow ? api.generate.sources(workflow).then((answer) => answer.sources) : null), [workflow],
    { initial: [], empty: [] });
  const [instruction, setInstruction] = useState("");
  // A variant's text is the prompt that made its picture, filled in once it is read.
  const own = useOwnPrompt(mode.isVariant ? pictures[0] : null, setInstruction);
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
    mode, own, edits, workflow, setWorkflow, slots: slots || [], instruction, setInstruction, seeds, setSeeds, setSameSeed, snap, setSnap,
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

// An edit's instruction, or a variant's prompt; and the presets, which are the instruction of an
// edit and are added to the end of a variant's prompt.
function EditText({ form }: { form: EditForm }): JSX.Element {
  const { mode, instruction, setInstruction } = form;
  const addPreset = (text: string) => {
    form.own.touch();
    setInstruction(mode.isVariant && instruction.trim() ? `${instruction.trimEnd()}\n${text}` : text);
  };
  return (
    <>
      {mode.isVariant
        ? <VariantPrompt value={instruction} onInput={setInstruction} state={form.own} />
        : <TextArea label={t("instruction")} rows={3} value={instruction} maxLength={4000}
          placeholder={t("the same character holding a staff, same outfit and colours…")}
          onInput={(event) => setInstruction(event.currentTarget.value)} />}
      <div class="fedit-presets" role="group" aria-label={t("presets")}>
        {EDIT_PRESETS.map((preset) => <Chip key={preset.label} title={presetText(preset)} onClick={() => addPreset(presetText(preset))}>{tw(preset.label)}</Chip>)}
      </div>
    </>
  );
}

// The seeds and the knobs.
function EditFields({ form, isMany }: { form: EditForm; isMany: boolean }): JSX.Element {
  const { one, hasSeed, seedFits, fromSeed } = form;
  return (
    <>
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
    tags: [form.mode.tag],
    ...(form.mode.isVariant ? { variant: true } : {}),
    ...(form.fromSeed ? { seed: form.one?.seed } : {}),
    ...(form.snap ? { snap: SNAP_COLOURS } : {}),
    ...(form.isEnhanced && form.skipEnhancer ? { skip_enhancer: true } : {}),
  };
}

// `onGenerate`, for a variant: the picture and the prompt go to generate as a row instead.
type EditPicturesDialogProps = { pictures: EditPicture[]; variant?: boolean; onGenerate?: ((row: VariantRow) => void) | null; onClose: () => void };

// `pictures`: [{key, render | library, thumb, label, seed}]. They go in the order given.
export function EditPicturesDialog({ pictures, variant = false, onGenerate = null, onClose }: EditPicturesDialogProps): JSX.Element {
  const mode = variant ? VARIANT_MODE : EDIT_MODE;
  const id = sessionId(mode.kind, editKey(pictures));
  const { state, update } = useSessionState<EditSession>(id, () => ({ asked: null }));
  if (state.asked) return <EditPicturesResults id={id} mode={mode} pictures={pictures} asked={state.asked} onClose={onClose} />;
  return <EditPicturesAsk id={id} mode={mode} pictures={pictures} onGenerate={onGenerate} onAsked={(asked) => update({ asked })} onClose={onClose} />;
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
    startEdit(track, `${id}:run`, bodyOf(form, images), form.mode.job(pictures), form.total);
    onAsked({ instruction: form.instruction.trim().slice(0, ASKED_SHOWN), total: form.total });
    launch(form.mode.launched(form.total));
  });
  return { begin, action };
}

// What the header says beside the title: an edit's one picture, a variant's seed (its title names it).
function stepOf({ mode, one }: EditForm): string {
  if (!one) return "";
  const seed = one.seed != null ? t("seed {seed}", { seed: one.seed }) : "";
  if (mode.isVariant) return one.label === seed ? "" : seed;
  return one.label || seed;
}

type EditPicturesAskProps = Omit<EditPicturesDialogProps, "variant"> & { id: string; mode: EditMode; onAsked: (asked: EditAsk) => void };

// "open in generate": the session is let go, since nothing was put on the line from here.
function useToGenerate({ id, onGenerate, onClose }: EditPicturesAskProps, form: EditForm): (() => void) | null {
  const { one } = form;
  if (!onGenerate || !one) return null;
  return () => {
    const own = form.own.own?.prompt;
    onGenerate({ label: t("variant · {name}", { name: one.label || t("picture") }), prompt: form.instruction.trim(), own: own || undefined,
      picture: { render: one.render, library: one.library, name: one.label } });
    forgetSession(id);
    onClose();
  };
}

function EditPicturesAsk(props: EditPicturesAskProps): JSX.Element {
  const { id, mode, pictures, onAsked, onClose } = props;
  const form = useEditForm(pictures, mode);
  const { begin, action } = useBegin(id, pictures, form, onAsked);
  const toGenerate = useToGenerate(props, form);
  const { one, total, isReady } = form;
  const title = mode.title(pictures);
  return (
    <Dialog label={title} size="medium" className="fedit" locked={action.busy} onClose={onClose}>
      <DialogHeader title={title} step={stepOf(form)} onClose={onClose} />
      <div class="dialog-body fedit-body">
        <EditInput pictures={pictures} one={one} />
        <div class="fedit-form">
          <PipelineField form={form} />
          <EditText form={form} />
          <EditFields form={form} isMany={pictures.length > 1} />
          {action.problem && <p class="rot-err" role="alert">{action.problem}</p>}
        </div>
      </div>
      <div class="dialog-footer">
        <span class="hint grow">{tn(total, "{n} render on the render line", "{n} renders on the render line")} · {mode.kept()}</span>
        {toGenerate && <button type="button" class="btn text" disabled={!form.instruction.trim() || action.busy}
          title={t("the picture and this prompt as a row of generate's prompts, to change and render there")}
          onClick={toGenerate}>{t("open in generate →")}</button>}
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!isReady || action.busy}
          title={!isReady ? mode.notReady() : ""} onClick={begin}>{mode.go(total)}</button>
      </div>
    </Dialog>
  );
}

// How far the edit has got: not run, done (with what it did not make), or on the line.
function progressLine(run: EditRun, total: number, mode: EditMode): string {
  const { done, failed, lost, ids, made } = run;
  if (failed) return mode.failed(failed);
  if (!done) return t("{done} of {total} · on the render line; closing this leaves it running", { done: ids.length, total });
  const results = tn((made || []).length, "{n} result", "{n} results");
  return lost ? mode.madeSome(results, lost) : mode.made(results);
}

type EditPicturesResultsProps = { id: string; mode: EditMode; pictures: EditPicture[]; asked: EditAsk; onClose: () => void };

// The edit on the render line and its results as they land. They are in the gallery already; this
// only shows them, so closing it leaves the edit running. Done, the session is forgotten: the
// same pictures then start a new edit.
function EditPicturesResults({ id, mode, pictures, asked, onClose }: EditPicturesResultsProps): JSX.Element {
  const run = useEditRun(`${id}:run`);
  const isOver = !run || run.done || !!run.failed;
  const title = mode.title(pictures);
  const finish = () => { if (isOver) forgetSession(id); onClose(); };
  return (
    <Dialog label={title} size="medium" className="fedit" onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <div class="dialog-body fedit-picking">
        <p class="fedit-asked">“{asked.instruction}”</p>
        <p class="hint">{run ? progressLine(run, asked.total, mode) : t("no longer on the render line; what it made is in assets")}</p>
        {run && <EditTiles run={run} />}
      </div>
      <div class="dialog-footer">
        <button type="button" class="btn filled" onClick={finish}>{isOver ? t("done") : t("close")}</button>
      </div>
    </Dialog>
  );
}
