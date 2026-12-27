// "Edit…" on pictures (canvas G2; one entry since TODO canvas 2026-11-18, E1): one or more
// pictures through a pipeline that takes a picture, with an instruction ("seen from behind",
// "recolour the scarf red"), or for one picture its prompt rewritten (edit_words.tsx). The
// picture the workflow works on is the picture; each reference beside it gets nothing, the
// picture again or another one (edit_slots.tsx, variant canvas VA), and the render options carry
// generate's size, seed strategy and optional parameters (edit_knobs.tsx). It is an `edit` render
// on the project's render line,
// as a frame set's edit is (`stages/build/frame_edit.js`); what it makes lands in the gallery as
// `<label> · edited`, linked in the history to the render it was made from, and the picture
// itself is never touched. A picture that is no render of this project (one kept from elsewhere,
// a board's) is copied into the project's references first, as change view does.
//
// *Rewrite its prompt* is what "a variant…" was (make from canvas 2026-11-15, 2A; edit_modes.ts):
// its text is the prompt that made the picture, filled in to be changed (variant_prompt.tsx), its
// results are `<label> · variant`, and "open in generate" hands the picture and the prompt to the
// prompts step as a row instead (app/variant_generate.ts). Each way keeps its own text, so
// switching back finds it as it was left. The pictures have one session whichever way they are
// asked (`edit:<keys>`); what was asked says which (`asked.variant`).
//
// Asking for the renders closes the dialog (make from canvas 2026-11-15, 4A): the title bar's
// jobs pill follows them (state/dialog_sessions.ts holds the session; the shell draws the dialog,
// app/session_dialogs.tsx). The dialog has no results step (gaps canvas 6B): what it makes waits
// in assets, to review, under a band that names the picture (stages/assets/assets_groups.tsx),
// and the strip's "see the edits…" leads there. The band's "again, with changes…" opens the
// dialog on the same picture with the words it was asked with (`openAgain`). Closed before it is
// asked, the words typed stay with the pictures (`editDrafts`) and are there when it opens again.
//
// Asked, it is a tool (approved 2026-12-19, D22): the pictures the pipeline takes on the stage
// with their node names (EditStage, SlotStage), the pipeline, the words and the options in the
// column; "open in generate →" is the foot's one second way.
//
// Its parts (the form, the pipeline field, the words, the render options, the bodies and the
// opened-again step) are exported for catalog › make › a variation… (stages/catalog/new_variation.tsx),
// the same dialog aimed at a new variation of a character.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { PaneBar, TwoPane } from "../ui/two_pane.js";
import { FrameStrip } from "./viewer_shell.js";
import { useAction } from "../ui/action.js";
import { TextArea } from "../ui/fields.js";
import { DialogError } from "../ui/dialog_error.js";
import { Chip } from "../ui/chip.js";
import { useProgress } from "../state/progress.js";
import { forgetSession, openDialog, runOf, sessionId, useSessionState } from "../state/dialog_sessions.js";
import { useLaunch } from "../state/dialog_watch.js";
import { EDIT_PRESETS, LOOK_PRESETS, presetText, SNAP_COLOURS, canEdit, startEdit, useEditRun } from "./edit_render.js";
import type { EditPreset } from "./edit_render.js";
import { heldIds } from "./held_picture.js";
import { EditPipelineField } from "./pipeline_needs.js";
import { Thumb } from "./thumb.js";
import { EDIT, EDIT_MODE, LOOK, VARIANT_MODE, PROMPT_MAX } from "./edit_modes.js";
import type { EditMode, EditPicture, LookOpen } from "./edit_modes.js";
import { useEditPipeline } from "./edit_workflows.js";
import { VariantPrompt, useOwnPrompt } from "./variant_prompt.js";
import { EditWords, PROMPT, useWords } from "./edit_words.js";
import type { WordsState } from "./edit_words.js";
import { usePref } from "../lib/prefs.js";
import { createDrafts } from "../lib/unsaved.js";
import { RenderOptions, isSeedChoice } from "./render_options.js";
import { useBackdrop } from "./backdrop.js";
import { knobsBody, knobsOption, useEditKnobs } from "./edit_knobs.js";
import { SentChip, fullPictureUrl } from "./send_side.js";
import type { SendSide } from "./send_side.js";
import { PictureSlotRows, SlotStage, lookSlotsBody, slotsBody, usePictureSlots } from "./edit_slots.js";
import { t, tn, tw } from "../lib/i18n.js";
import { seedFits } from "../lib/seeds.js";

export { EDIT };
export type { EditPicture };

// How much of what was asked the session keeps, to fill in again when the edit did not run.
const ASKED_KEPT = PROMPT_MAX;

// What was put on the line: the edit's instruction (or a variant's prompt), how many images it
// makes, and whether it was a variant (a session from before E1 has no `variant`: its kind says).
type EditAsk = { instruction: string; total: number; variant?: boolean };
// Where the dialog had got: nothing asked yet, or the edit on the line.
type EditSession = { asked: EditAsk | null };

// What the dialog is opened with (kept with its session); `variant`: opened rewriting the one
// picture's prompt (true) or saying what to change (false), else the way chosen last;
// `text` the words to start from (asked again from its results).
export type EditOpen = { pictures: EditPicture[]; variant?: boolean; text?: string };
// A variant handed to generate instead: the row's label and words, the picture and its own prompt.
type VariantRow = { label: string; prompt: string; own?: string; picture: { render?: string; library?: string; name?: string } };

// The key the pictures' session goes by: the same pictures find the same edit again.
export const editKey = (pictures: ReadonlyArray<EditPicture>): string => pictures.map((picture) => picture.key).join("+");

// Edit… opened on pictures, from any place: the shell draws it (app/session_dialogs.tsx).
export const openEdit = (pictures: EditPicture[]): void => openDialog(EDIT, editKey(pictures), { pictures });

// Whether a session of the edit dialog asked for a variant.
export function isVariantSession(state: unknown, props: unknown): boolean {
  const asked = (state as EditSession | null)?.asked;
  return asked?.variant ?? !!(props as EditOpen | null)?.variant;
}


export const isRunning = (id: string): boolean => { const run = runOf(`${id}:run`); return !!run && run.made === null && !run.failed; };

// Whether the pictures' edit (or variant) is still on the line: asking again waits for it.
export const isEditRunning = (pictures: EditPicture[]): boolean => isRunning(sessionId(EDIT, editKey(pictures)));

// The same edit asked again, the same way, with the words it was asked with to change (the band
// over its results in assets). What is left of the one before is let go: its results are in assets.
export function openAgain(pictures: EditPicture[], isVariant: boolean, text: string): void {
  editDrafts.forget(editKey(pictures));
  forgetSession(sessionId(EDIT, editKey(pictures)));
  openDialog(EDIT, editKey(pictures), { pictures, text, variant: isVariant });
}

// The words typed and not asked for yet, one text a way (an instruction, a prompt), by the pictures
// they are about. A prompt only read from the picture is not typed.
type EditDraft = { edit: string; variant: string };
const NO_WORDS: EditDraft = { edit: "", variant: "" };
const editDrafts = createDrafts<EditDraft>();

// Where a form's typed words are kept until it asks: what is there, and a way's words as they are
// typed ("" when the box holds nothing of the person's own).
export type KeptWords = { typed: Partial<EditDraft>; keep: (way: keyof EditDraft, value: string) => void };

const keptWords = (key: string): KeptWords => ({
  typed: editDrafts.of(key, NO_WORDS),
  keep: (way, value) => editDrafts.keep(key, { ...editDrafts.of(key, NO_WORDS), [way]: value }, NO_WORDS),
});

// The words in the box. A dialog that switches (`isSwitched`: say what to change, rewrite its
// prompt) keeps a text for each way, so switching back finds it as it was left; and it reads a lone
// picture's prompt while the instruction is shown too, so the prompt is there when switched to.
// A prompt is the one that made the picture, filled in once read; not over the words opened with.
// What is typed is kept in `kept`, when there is one, and is what the box opens with next.
function useBoxText(pictures: EditPicture[], mode: EditMode, text: string, { isSwitched, kept }: { isSwitched: boolean; kept: KeptWords | null }) {
  const keyOf = (isVariant: boolean): keyof EditDraft => (isSwitched && isVariant ? "variant" : "edit");
  const key = keyOf(mode.isVariant);
  const [typed] = useState<Partial<EditDraft>>(kept?.typed ?? {});
  const [texts, setTexts] = useState<Partial<EditDraft>>(() => ({ [key]: text, ...typed }));
  const show = (way: keyof EditDraft, value: string): void => setTexts((now) => ({ ...now, [way]: value }));
  const keep = (way: keyof EditDraft, value: string): void => kept?.keep(way, value);
  const isPrompted = mode.isVariant || (isSwitched && pictures.length === 1);
  const fillOwn = (prompt: string): void => { show(keyOf(true), prompt); keep(keyOf(true), ""); };
  const own = useOwnPrompt(isPrompted ? pictures[0] : null, fillOwn, (!!text && mode.isVariant) || !!typed[keyOf(true)]);
  // The prompt's own box filled in from elsewhere (the ask bar's written prompt), shown or not.
  const fillPrompt = (prompt: string) => { own.touch(); show(keyOf(true), prompt); };
  return { instruction: texts[key] ?? "", setInstruction: (value: string) => { show(key, value); keep(key, value); }, own, fillPrompt };
}

type EditFormWays = { isSwitched?: boolean; keeps?: boolean; kept?: KeptWords | null };

// The edit being set up: the pipeline and what it takes, the instruction, the seeds and the knobs.
// `isSwitched`: the box changes between saying what to change and the whole prompt. `keeps`: the
// background stays as it is unless a colour is chosen (frames redrawn in their set). `kept`:
// where what is typed is kept until it is asked for.
export function useEditForm(pictures: EditPicture[], mode: EditMode, text: string, { isSwitched = false, keeps = false, kept = null }: EditFormWays = {}) {
  // The pipeline a frame set's edit uses too: one choice for "edit with a pipeline" everywhere.
  const { workflows: edits, workflow, setWorkflow, slots: shown } = useEditPipeline("frame_edit.workflow", canEdit);
  const pictureSlots = usePictureSlots(shown, workflow);
  // The first picture is what "as the source" and the longest side sent are said of.
  const knobs = useEditKnobs(workflow, "picture_edit", { pipelines: edits, src: pictures.length ? fullPictureUrl(pictures[0]) : null });
  const { instruction, setInstruction, own, fillPrompt } = useBoxText(pictures, mode, text, { isSwitched, kept });
  const [seeds, setSeeds] = usePref<number>("picture_edit.seeds", 4, { valid: isSeedChoice });
  const [sameSeed, setSameSeed] = usePref("picture_edit.same_seed", true);
  const [snap, setSnap] = usePref("picture_edit.snap", false);
  const backdrop = useBackdrop(keeps);
  const [skipEnhancer, setSkipEnhancer] = usePref("frame_edit.skip_enhancer", true);
  const one = pictures.length === 1 ? pictures[0] : null;
  // One picture's own seed is the likeliest to keep it as it is; the seeds after it follow on.
  const hasSeed = !!one && one.seed != null;
  const isSeedFree = seedFits(one?.seed, seeds);
  const chosen = (edits || []).find((one) => one.ref === workflow);
  return {
    mode, own, fillPrompt, edits, workflow, setWorkflow, slots: shown, pictureSlots, knobs, instruction, setInstruction, seeds, setSeeds, setSameSeed, snap, setSnap, backdrop,
    skipEnhancer, setSkipEnhancer, one, hasSeed, isSeedFree, fromSeed: sameSeed && isSeedFree,
    // A look's pictures are one set (her and the items she holds); an edit's are each edited.
    total: (mode.kind === LOOK ? 1 : pictures.length) * seeds,
    isEnhanced: !!chosen?.enhancer, isReady: !!(chosen && instruction.trim()) && !knobs.params.isLoading, // what it read last is another pipeline's
  };
}

export type EditForm = ReturnType<typeof useEditForm>;

// What goes in, large: the one picture.
export function EditInput({ picture }: { picture: EditPicture }): JSX.Element {
  return (
    <div class="fedit-in">
      <span class="field-cap">{t("what goes in")}</span>
      <div class="fedit-pic"><Thumb className="fedit-big" src={picture.thumb} alt={picture.label || t("the render")} lazy={false} /></div>
      <span class="hint">{t("the renders stay as they are; what comes back is new")}</span>
    </div>
  );
}

// The pipeline and the pictures it takes, or what is needed when none can edit; `rows` false
// where the pictures stand on the stage instead (EditStage).
export function PipelineField({ form, rows = true }: { form: EditForm; rows?: boolean }): JSX.Element {
  const { edits, workflow, setWorkflow } = form;
  return (
    <>
      <EditPipelineField workflows={edits} workflow={workflow} onWorkflow={setWorkflow} />
      {rows && <PictureSlotRows state={form.pictureSlots} />}
    </>
  );
}

// What goes in, on a tool's left (approved 2026-12-19, D22): the pictures the pipeline takes on
// the stage (with what the one worked on is sent at, when smaller: `send`), and with several, a
// strip of them under it choosing the one shown.
export function EditStage({ pictures, form, send = null }: { pictures: EditPicture[]; form: EditForm; send?: SendSide | null }): JSX.Element {
  const [shown, setShown] = useState(0);
  const picture = pictures[Math.min(shown, pictures.length - 1)];
  const name = picture.label || t("the render");
  return (
    <>
      <PaneBar><span class="field-cap">{t("what goes in")}</span>
        <span class="hint">{pictures.length > 1
          ? tn(pictures.length, "{n} picture, one after the other · {name} shown", "{n} pictures, one after the other · {name} shown", { name })
          : t("the renders stay as they are; what comes back is new")}</span></PaneBar>
      <SlotStage state={form.pictureSlots} picture={() => <div class="fedit-pic">
        <Thumb className="fedit-big" src={picture.thumb} alt={name} lazy={false} />{send && pictures.length === 1 && <SentChip send={send} />}</div>} />
      {pictures.length > 1 && <FrameStrip className="fedit-frames" label={t("pictures")} count={pictures.length} index={shown} onPick={setShown}
        cellLabel={(at) => pictures[at].label || t("picture {n}", { n: at + 1 })}
        cell={(at) => <Thumb src={pictures[at].thumb} alt="" />} />}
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
    form.backdrop.follow(preset.prompt);
    setInstruction(isAdded && instruction.trim() ? `${instruction.trimEnd()}\n${text}` : text);
    onPreset?.(preset);
  };
  return (
    <>
      {mode.isVariant
        ? <VariantPrompt value={instruction} onInput={setInstruction} state={form.own} />
        : <TextArea label={t("instruction")} rows={3} value={instruction} maxLength={PROMPT_MAX}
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
    <RenderOptions seeds={form.seeds} onSeeds={form.setSeeds} each={form.total > form.seeds}
      fromSeed={form.hasSeed ? { seed: form.one?.seed, checked: form.fromSeed, fits: form.isSeedFree, onChange: form.setSameSeed } : null}
      snap={{ checked: form.snap, onChange: form.setSnap }} backdrop={{ choice: form.backdrop, prompts: [form.instruction] }}
      enhancer={form.isEnhanced ? { checked: form.skipEnhancer, onChange: form.setSkipEnhancer } : null}
      knobs={knobsOption(form.knobs)} />
  );
}

// The edit's body, as the render line takes it; `images` are the pictures as the line loads them,
// and every picture slot says what it gets.
export function bodyOf(form: EditForm, images: string[]): Record<string, unknown> {
  return {
    workflow: form.workflow, images, instruction: form.instruction.trim(), seeds: form.seeds,
    tags: [form.mode.tag], ...knobsBody(form.knobs), backdrop: form.backdrop.value,
    ...(form.slots.length ? { slots: slotsBody(form.slots, form.pictureSlots.chosen) } : {}),
    ...(form.mode.isVariant ? { variant: true } : {}),
    ...(form.fromSeed ? { seed: form.one?.seed } : {}),
    ...(form.snap ? { snap: SNAP_COLOURS } : {}),
    ...(form.isEnhanced && form.skipEnhancer ? { skip_enhancer: true } : {}),
  };
}

// `onGenerate`, for a variant: the picture and the prompt go to generate as a row instead.
// `variant` and `text`: the way and the words to start from (EditOpen). `onResults` shows where
// the results wait (assets, to review), told whether they are variants.
type EditPicturesDialogProps = {
  pictures: EditPicture[]; variant?: boolean; text?: string;
  onGenerate?: ((row: VariantRow) => void) | null; onResults?: ((isVariant: boolean) => void) | null; onClose: () => void;
};

// `pictures`: [{key, render | library, thumb, label, seed}]. They go in the order given. Asked,
// there is nothing more to show here; an edit that did not run is asked again from its words.
export function EditPicturesDialog(props: EditPicturesDialogProps): JSX.Element {
  const { pictures, text = "", onResults = null, onClose } = props;
  const id = sessionId(EDIT, editKey(pictures));
  const { state, update } = useSessionState<EditSession>(id, () => ({ asked: null }));
  const run = useEditRun(`${id}:run`);
  const asked = state.asked;
  const failed = asked && run?.failed ? run.failed : null;
  const isVariant = asked ? isVariantSession(state, null) : props.variant;
  if (asked && !failed) return <EditSent id={id} onResults={onResults && (() => onResults(!!isVariant))} onClose={onClose} />;
  return <EditPicturesAsk id={id} pictures={pictures} variant={isVariant} text={asked ? asked.instruction : text}
    failed={failed} onGenerate={props.onGenerate ?? null} onAsked={(next) => update({ asked: next })} onClose={onClose} />;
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

// A look's body: her picture worked on, the items in the pipeline's references; the server gives
// the first result to the character `look.id` (a variation) as it lands, no page needed.
export function lookBody(form: EditForm, images: string[], look: LookOpen): Record<string, unknown> {
  const [her, ...items] = images;
  return { ...bodyOf(form, [her]), slots: lookSlotsBody(form.slots, form.pictureSlots.chosen, items), portrait_of: look.id };
}

// Putting the edit on the line: a picture that is no render here is copied into the project
// first; then the dialog closes and the jobs pill follows the renders.
function useBegin(id: string, pictures: EditPicture[], form: EditForm, onAsked: (asked: EditAsk) => void) {
  const track = useProgress();
  const launch = useLaunch(id);
  const action = useAction({ inline: true });
  const begin = () => action.run(async () => {
    const images = await heldIds(pictures);
    startEdit(track, `${id}:run`, bodyOf(form, images), form.mode.job(pictures), form.total);
    editDrafts.forget(editKey(pictures));
    onAsked({ instruction: form.instruction.trim().slice(0, ASKED_KEPT), total: form.total, variant: form.mode.isVariant });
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

type EditPicturesAskProps = {
  id: string; pictures: EditPicture[]; variant: boolean | undefined; text: string; failed: string | null;
  onGenerate: ((row: VariantRow) => void) | null; onAsked: (asked: EditAsk) => void; onClose: () => void;
};

// "open in generate", for a prompt: the session is let go, since nothing was put on the line from here.
function useToGenerate({ id, pictures, onGenerate, onClose }: EditPicturesAskProps, form: EditForm): (() => void) | null {
  const { one } = form;
  if (!onGenerate || !one || !form.mode.isVariant) return null;
  return () => {
    const own = form.own.own?.prompt;
    onGenerate({ label: t("variant · {name}", { name: one.label || t("picture") }), prompt: form.instruction.trim(), own: own || undefined,
      picture: { render: one.render, library: one.library, name: one.label } });
    editDrafts.forget(editKey(pictures));
    forgetSession(id);
    onClose();
  };
}

type EditFootProps = { form: EditForm; busy: boolean; toGenerate: (() => void) | null; onBegin: () => void; onClose: () => void };

// The foot: what goes on the line, cancel, open in generate (a prompt, the one second way) and render.
function EditFoot({ form, busy, toGenerate, onBegin, onClose }: EditFootProps): JSX.Element {
  const { mode, total, isReady } = form;
  return (
    <DialogFoot onCancel={onClose} onCommit={onBegin} busy={busy} disabled={!isReady}
      outcome={<>{tn(total, "{n} render on the render line", "{n} renders on the render line")} · {mode.kept()}</>}
      second={toGenerate ? { label: t("open in generate →"), onClick: toGenerate, disabled: !form.instruction.trim(),
        title: t("the picture and this prompt as a row of generate's prompts, to change and render there") } : null}
      title={!isReady ? mode.notReady() : ""} commit={mode.go(total)} />
  );
}

// The way the words are (say what to change, rewrite its prompt), and the mode it makes.
function useAskMode({ pictures, variant }: EditPicturesAskProps): { words: WordsState; mode: EditMode } {
  const words = useWords(pictures.length, variant);
  return { words, mode: words.words === PROMPT ? VARIANT_MODE : EDIT_MODE };
}

function EditPicturesAsk(props: EditPicturesAskProps): JSX.Element {
  const { id, pictures, onAsked, onClose } = props;
  const { words, mode } = useAskMode(props);
  const form = useEditForm(pictures, mode, props.text, { isSwitched: !!words, kept: keptWords(editKey(pictures)) });
  const { begin, action } = useBegin(id, pictures, form, onAsked);
  const toGenerate = useToGenerate(props, form);
  const title = mode.title(pictures);
  return (
    <Dialog label={title} size="tool" className="fedit" locked={action.busy} onClose={onClose}>
      <DialogHeader title={title} step={stepOf(form)} onClose={onClose} />
      <TwoPane main={<EditStage pictures={pictures} form={form} send={form.knobs.send} />} side={<>
        <PipelineField form={form} rows={false} />
        {words && <EditWords state={words} />}
        <EditText form={form} />
        <EditFields form={form} />
        <DialogError error={action.problem || (props.failed ? mode.failed(props.failed) : null)} />
      </>} />
      <EditFoot form={form} busy={action.busy} toGenerate={toGenerate} onBegin={begin} onClose={onClose} />
    </Dialog>
  );
}
