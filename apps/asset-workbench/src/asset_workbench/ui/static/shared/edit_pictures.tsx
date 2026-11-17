// "Edit with a pipeline…" on pictures (canvas G2): one or more pictures through a pipeline that
// takes a picture, with an instruction ("seen from behind", "recolour the scarf red"). The
// picture the workflow works on is the picture; each reference beside it gets nothing, the
// picture again or another one (edit_slots.tsx, variant canvas VA), and the render options carry
// generate's size, seed strategy and optional parameters (edit_knobs.tsx). It is an `edit` render
// on the project's render line,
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
// jobs pill follows them (state/dialog_sessions.ts holds the session; the shell draws the dialog,
// app/session_dialogs.tsx). The dialog has no results step (gaps canvas 6B): what it makes waits
// in assets, to review, under a band that names the picture (stages/assets/assets_groups.tsx),
// and the strip's "see the edits…" leads there. The band's "again, with changes…" opens the
// dialog on the same picture with the words it was asked with (`openAgain`).
//
// Its parts (the form, the pipeline field, the words, the render options, the bodies and the
// opened-again step) are exported for catalog › make › a variation… (stages/catalog/new_variation.tsx),
// the same dialog aimed at a new variation of a character.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { EmptyState, GoTo } from "../ui/empty.js";
import { Check } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { Captioned, TextArea } from "../ui/fields.js";
import { DialogError } from "../ui/dialog_error.js";
import { Chip } from "../ui/chip.js";
import { useProgress } from "../state/progress.js";
import { forgetSession, openDialog, runOf, sessionId, useSessionState } from "../state/dialog_sessions.js";
import { useLaunch } from "../state/dialog_watch.js";
import { EDIT_PRESETS, LOOK_PRESETS, presetText, SEED_LIMIT, SNAP_COLOURS, canEdit, editPipelineChoices, startEdit } from "./edit_render.js";
import type { EditPreset } from "./edit_render.js";
import { useEditRun } from "./edit_render.js";
import { Thumb } from "./thumb.js";
import { EDIT, EDIT_MODE, LOOK, LOOK_MODE, VARIANT, VARIANT_MODE } from "./edit_modes.js";
import type { EditMode, EditPicture, LookOpen } from "./edit_modes.js";
import { modelPrompt } from "../lib/model_prompts.js";
import { useWorkflowPref, useWorkflows } from "./edit_workflows.js";
import { VariantPrompt, useOwnPrompt } from "./variant_prompt.js";
import { usePref } from "../lib/prefs.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { RenderOptions, isSeedChoice } from "./render_options.js";
import { knobsBody, knobsOption, useEditKnobs } from "./edit_knobs.js";
import { PictureSlotRows, lookSlotsBody, slotsBody, usePictureSlots } from "./edit_slots.js";
import { t, tn, tw } from "../lib/i18n.js";

export { EDIT, LOOK, VARIANT };
export type { EditPicture, LookOpen };

// Whether a Check was ticked by the change it hears.

const NO_SLOTS: Schema<"SourceField">[] = [];

// Pictures shown in the "what goes in" strip; the rest are counted.
const SHOWN = 8;
// How much of what was asked the session keeps, to fill in again when the edit did not run.
const ASKED_KEPT = 4000;

// What was put on the line: the edit's instruction, and how many images it makes.
type EditAsk = { instruction: string; total: number };
// Where the dialog had got: nothing asked yet, or the edit on the line.
type EditSession = { asked: EditAsk | null };

// What the dialog is opened with (kept with its session); `variant` is a variant of the one picture,
// `text` the words to start from (asked again from its results).
// `look`: the pictures are a character and items, made into a picture of that look of hers.
export type EditOpen = { pictures: EditPicture[]; variant?: boolean; text?: string; look?: LookOpen };
// A variant handed to generate instead: the row's label and words, the picture and its own prompt.
export type VariantRow = { label: string; prompt: string; own?: string; picture: { render?: string; library?: string; name?: string } };

// The key the pictures' session goes by: the same pictures find the same edit again.
export const editKey = (pictures: ReadonlyArray<EditPicture>): string => pictures.map((picture) => picture.key).join("+");

// Edit with a pipeline opened on pictures, from any place: the shell draws it (app/session_dialogs.tsx).
export const openEdit = (pictures: EditPicture[]): void => openDialog(EDIT, editKey(pictures), { pictures });
// A variant opened on one picture, the same way.
export const openVariant = (picture: EditPicture): void => openDialog(VARIANT, picture.key, { pictures: [picture], variant: true });
// A look's picture: the character first, then each item (`look.slots` the slot each goes in).
export const openLook = (pictures: EditPicture[], look: LookOpen): void => openDialog(LOOK, editKey(pictures), { pictures, look });

// A look's instruction to start from: its name, and each item and the slot it goes in.
export const lookText = (look: LookOpen): string => modelPrompt("look.instruction", {
  name: look.name, items: look.slots.map((slot, at) => modelPrompt("look.item", { n: at + 2, slot })).join(", "),
});

const kindOf = (isVariant: boolean): string => (isVariant ? VARIANT : EDIT);
export const isRunning = (id: string): boolean => { const run = runOf(`${id}:run`); return !!run && run.made === null && !run.failed; };

// Whether the pictures' edit (or variant) is still on the line: asking again waits for it.
export const isEditRunning = (pictures: EditPicture[], isVariant: boolean): boolean => isRunning(sessionId(kindOf(isVariant), editKey(pictures)));

// The same edit asked again, with the words it was asked with to change (the band over its
// results in assets). What is left of the one before is let go: its results are in assets.
export function openAgain(pictures: EditPicture[], isVariant: boolean, text: string): void {
  forgetSession(sessionId(kindOf(isVariant), editKey(pictures)));
  openDialog(kindOf(isVariant), editKey(pictures), { pictures, text, ...(isVariant ? { variant: true } : {}) });
}

// The edit being set up: the pipeline and what it takes, the instruction, the seeds and the knobs.
export function useEditForm(pictures: EditPicture[], mode: EditMode, text: string) {
  const workflows = useWorkflows();
  // The pipeline a frame set's edit uses too: one choice for "edit with a pipeline" everywhere.
  const [workflow, setWorkflow] = useWorkflowPref("frame_edit.workflow", workflows, canEdit);
  const [slots] = useAnswer(() => (workflow ? api.generate.sources(workflow).then((answer) => answer.sources) : null), [workflow],
    { initial: NO_SLOTS, empty: NO_SLOTS });
  const shown = slots || NO_SLOTS;
  const pictureSlots = usePictureSlots(shown, workflow);
  const knobs = useEditKnobs(workflow);
  const [instruction, setInstruction] = useState(text);
  // A variant's text is the prompt that made its picture, filled in once it is read; not over
  // the words it is opened with.
  const own = useOwnPrompt(mode.isVariant ? pictures[0] : null, setInstruction, !!text);
  const [seeds, setSeeds] = usePref<number>("picture_edit.seeds", 4, { valid: isSeedChoice });
  const [sameSeed, setSameSeed] = usePref("picture_edit.same_seed", true);
  const [snap, setSnap] = usePref("picture_edit.snap", false);
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  const edits = workflows && workflows.filter(canEdit);
  const each = seeds;
  const one = pictures.length === 1 ? pictures[0] : null;
  // One picture's own seed is the likeliest to keep it as it is; the seeds after it follow on.
  const hasSeed = !!one && one.seed != null;
  const seedFits = hasSeed && one!.seed! + each <= SEED_LIMIT;
  const chosen = (edits || []).find((one) => one.ref === workflow);
  return {
    mode, own, edits, workflow, setWorkflow, slots: shown, pictureSlots, knobs, instruction, setInstruction, seeds, setSeeds, setSameSeed, snap, setSnap,
    skipEnhancer, setSkipEnhancer, each, one, hasSeed, seedFits, fromSeed: sameSeed && seedFits,
    // A look's pictures are one set (her and the items she holds); an edit's are each edited.
    total: (mode.kind === LOOK ? 1 : pictures.length) * each,
    isEnhanced: !!chosen?.enhancer, isReady: !!(chosen && instruction.trim()),
  };
}

export type EditForm = ReturnType<typeof useEditForm>;

// What goes in: the one render big, or a strip of them.
export function EditInput({ pictures, one }: { pictures: EditPicture[]; one: EditPicture | null }): JSX.Element {
  return (
    <div class="fedit-in">
      <span class="field-cap">{t("what goes in")}</span>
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
export function PipelineField({ form }: { form: EditForm }): JSX.Element {
  const { edits, workflow, setWorkflow } = form;
  return (
    <>
      {edits && !edits.length
        ? <EmptyState inline needs title={t("needs a pipeline that takes a picture")}
          action={<GoTo href="#/game?tab=pipelines">{t("pipelines")}</GoTo>}>{t("Import an edit workflow, one with a Load Image node, like Qwen-Image edit.")}</EmptyState>
        : <Captioned label={t("pipeline")}><SelectBox label={t("pipeline")} value={workflow}
          options={editPipelineChoices(edits || [])}
          onChange={(event) => setWorkflow(event.currentTarget.value)} /></Captioned>}
      <PictureSlotRows state={form.pictureSlots} />
    </>
  );
}

type EditTextProps = { form: EditForm; presets?: ReadonlyArray<EditPreset> | null; onPreset?: ((preset: EditPreset) => void) | null };

// An edit's instruction, or a variant's prompt; and the presets, which are the instruction of an
// edit and are added to the end of a variant's prompt. `presets` other than the mode's own; `onPreset`
// hears which was added (a new variation takes its name).
export function EditText({ form, presets = null, onPreset = null }: EditTextProps): JSX.Element {
  const { mode, instruction, setInstruction } = form;
  const isAdded = mode.isVariant || mode.kind === LOOK;
  const shown = presets || (mode.kind === LOOK ? LOOK_PRESETS : EDIT_PRESETS);
  const addPreset = (preset: EditPreset) => {
    const text = presetText(preset);
    form.own.touch();
    setInstruction(isAdded && instruction.trim() ? `${instruction.trimEnd()}\n${text}` : text);
    onPreset?.(preset);
  };
  return (
    <>
      {mode.isVariant
        ? <VariantPrompt value={instruction} onInput={setInstruction} state={form.own} />
        : <TextArea label={t("instruction")} rows={3} value={instruction} maxLength={4000}
          placeholder={t("the same character holding a staff, same outfit and colours…")}
          onInput={(event) => setInstruction(event.currentTarget.value)} />}
      <div class="fedit-presets" role="group" aria-label={t("presets")}>
        {shown.map((preset) => <Chip key={preset.label} title={presetText(preset)} onClick={() => addPreset(preset)}>{tw(preset.label)}</Chip>)}
      </div>
    </>
  );
}

// The render options: the seeds, the picture's own seed, generate's knobs, snap and the enhancer.
export function EditFields({ form }: { form: EditForm }): JSX.Element {
  return (
    <RenderOptions seeds={form.each} onSeeds={form.setSeeds} each={form.total > form.each}
      fromSeed={form.hasSeed ? { seed: form.one?.seed, checked: form.fromSeed, fits: form.seedFits, onChange: form.setSameSeed } : null}
      snap={{ checked: form.snap, onChange: form.setSnap }}
      enhancer={form.isEnhanced ? { checked: form.skipEnhancer, onChange: form.setSkipEnhancer } : null}
      knobs={knobsOption(form.knobs)} />
  );
}

// The edit's body, as the render line takes it; `images` are the pictures as the line loads them,
// and every picture slot says what it gets.
export function bodyOf(form: EditForm, images: string[]): Record<string, unknown> {
  return {
    workflow: form.workflow, images, instruction: form.instruction.trim(), seeds: form.each,
    tags: [form.mode.tag], ...knobsBody(form.knobs),
    ...(form.slots.length ? { slots: slotsBody(form.slots, form.pictureSlots.chosen) } : {}),
    ...(form.mode.isVariant ? { variant: true } : {}),
    ...(form.fromSeed ? { seed: form.one?.seed } : {}),
    ...(form.snap ? { snap: SNAP_COLOURS } : {}),
    ...(form.isEnhanced && form.skipEnhancer ? { skip_enhancer: true } : {}),
  };
}

// `onGenerate`, for a variant: the picture and the prompt go to generate as a row instead.
// `text`: the words to start from. `onResults` shows where the results wait (assets, to review).
// `look`: a look's picture, its words started from the look, its first result saved as the look's.
type EditPicturesDialogProps = {
  pictures: EditPicture[]; variant?: boolean; text?: string; look?: LookOpen | null;
  onGenerate?: ((row: VariantRow) => void) | null; onResults?: (() => void) | null; onClose: () => void;
};

// `pictures`: [{key, render | library, thumb, label, seed}]. They go in the order given. Asked,
// there is nothing more to show here; an edit that did not run is asked again from its words.
export function EditPicturesDialog({ pictures, variant = false, text = "", look = null, onGenerate = null, onResults = null, onClose }: EditPicturesDialogProps): JSX.Element {
  const mode = look ? LOOK_MODE : variant ? VARIANT_MODE : EDIT_MODE;
  const id = sessionId(mode.kind, editKey(pictures));
  const { state, update } = useSessionState<EditSession>(id, () => ({ asked: null }));
  const run = useEditRun(`${id}:run`);
  const failed = state.asked && run?.failed ? run.failed : null;
  if (state.asked && !failed) return <EditSent id={id} onResults={onResults} onClose={onClose} />;
  return <EditPicturesAsk id={id} mode={mode} pictures={pictures} text={failed ? state.asked!.instruction : text || (look ? lookText(look) : "")}
    look={look} problem={failed ? mode.failed(failed) : null} onGenerate={onGenerate} onAsked={(asked) => update({ asked })} onClose={onClose} />;
}

// Opened again once asked: the results are in assets, so that is where it leads. Over, the
// session is forgotten (the same pictures then start a new edit); still rendering, it is kept.
export function EditSent({ id, onResults, onClose }: { id: string; onResults: (() => void) | null; onClose: () => void }): null {
  useEffect(() => {
    if (isRunning(id)) onClose(); else forgetSession(id);
    onResults?.();
  }, [id]);
  return null;
}

// Putting the edit on the line: a picture that is no render here is copied into the project
// first; then the dialog closes and the jobs pill follows the renders.
// A look's body: her picture worked on, the items in the pipeline's references; the server gives
// the first result to the character `look.id` (a variation) as it lands, no page needed.
export function lookBody(form: EditForm, images: string[], look: LookOpen): Record<string, unknown> {
  const [her, ...items] = images;
  return { ...bodyOf(form, [her]), slots: lookSlotsBody(form.slots, form.pictureSlots.chosen, items), portrait_of: look.id };
}


function useBegin(id: string, pictures: EditPicture[], form: EditForm, onAsked: (asked: EditAsk) => void, look: LookOpen | null) {
  const track = useProgress();
  const launch = useLaunch(id);
  const action = useAction({ inline: true });
  const begin = () => action.run(async () => {
    const images = await Promise.all(pictures.map((picture) =>
      picture.render ?? api.generate.keepSource({ library_id: picture.library }).then((kept) => kept.id)));
    startEdit(track, `${id}:run`, look ? lookBody(form, images, look) : bodyOf(form, images), form.mode.job(pictures), form.total);
    onAsked({ instruction: form.instruction.trim().slice(0, ASKED_KEPT), total: form.total });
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

type EditPicturesAskProps = Omit<EditPicturesDialogProps, "variant" | "onResults" | "text"> &
  { id: string; mode: EditMode; text: string; problem: string | null; onAsked: (asked: EditAsk) => void };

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
  const form = useEditForm(pictures, mode, props.text);
  const { begin, action } = useBegin(id, pictures, form, onAsked, props.look ?? null);
  const toGenerate = useToGenerate(props, form);
  const { one, total, isReady } = form;
  const title = mode.title(pictures);
  return (
    <Dialog label={title} size="large" className="fedit" locked={action.busy} onClose={onClose}>
      <DialogHeader title={title} step={stepOf(form)} onClose={onClose} />
      <div class="dialog-body fedit-body">
        <EditInput pictures={pictures} one={one} />
        <div class="fedit-form">
          <PipelineField form={form} />
          <EditText form={form} />
          <EditFields form={form} />
          <DialogError error={action.problem || props.problem} />
        </div>
      </div>
      <div class="dialog-footer">
        {toGenerate && <button type="button" class="btn text" disabled={!form.instruction.trim() || action.busy}
          title={t("the picture and this prompt as a row of generate's prompts, to change and render there")}
          onClick={toGenerate}>{t("open in generate →")}</button>}
        <span class="hint grow">{tn(total, "{n} render on the render line", "{n} renders on the render line")} · {mode.kept()}</span>
        <button type="button" class="btn text" onClick={onClose}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!isReady || action.busy}
          title={!isReady ? mode.notReady() : ""} onClick={begin}>{mode.go(total)}</button>
      </div>
    </Dialog>
  );
}
