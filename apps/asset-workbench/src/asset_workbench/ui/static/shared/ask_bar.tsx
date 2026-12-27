// The ask bar (`.ask`; in the window canvas 2026-12-16, row a): the selection bar taking words. It
// says what it acts on, takes what should change, one chip says how it renders (ask_how.tsx opens
// over it) and one button renders. The words have a line of their own, the rest is under them (ask
// bar redesign 2026-12-17, A), so nothing the bar says squeezes them. It is the edit form every maker of an
// edit uses (edit_pictures.tsx, `useEditForm`), so the pipeline, the seeds and the settings are
// the ones chosen last, wherever that was.
//
// Asking clears the words and keeps the bar: the results land in the place, and the bar waits for
// the next change. Esc, or back, gives the selection's actions again; the words stay with the
// pictures (`askDrafts`) until they are rendered.

import type { ComponentChildren, JSX } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { Chip } from "../ui/chip.js";
import { TextArea } from "../ui/fields.js";
import { IconButton } from "../ui/icon_button.js";
import { IconChevronDown, IconChevronLeft, IconPlus } from "../ui/icons.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { useComfyDown, useComfyHealth } from "../state/comfy.js";
import { openSettings } from "../lib/settings_link.js";
import { t } from "../lib/i18n.js";
import { createDrafts } from "../lib/unsaved.js";
import { EDIT_MODE, VARIANT_MODE, PROMPT_MAX } from "./edit_modes.js";
import type { EditPicture } from "./edit_modes.js";
import { bodyOf, editKey, useEditForm } from "./edit_pictures.js";
import type { EditForm } from "./edit_pictures.js";
import { SlotPicker, isReference } from "./edit_slots.js";
import { AskHow, howSummary } from "./ask_how.js";
import { AskOn } from "./ask_on.js";
import { AskDiff, AskSays } from "./ask_prompt.js";
import { useWritten } from "./ask_written.js";
import { heldIds } from "./held_picture.js";

// The words typed last for the same pictures, a change not rendered yet or their whole prompt, while
// the page is open.
type AskDraft = { text: string; isPrompt: boolean };
const NOT_ASKED: AskDraft = { text: "", isPrompt: false };
const askDrafts = createDrafts<AskDraft>({ asks: () => false });

// Esc anywhere in the bar goes back, and stays here: the grid would let the selection go.
const escapes = (onBack: (() => void) | null) => (event: KeyboardEvent) => {
  if (event.key !== "Escape" || !onBack) return;
  event.preventDefault();
  event.stopPropagation();
  onBack();
};

type AskFrameProps = { pictures: ReadonlyArray<EditPicture>; onBack: (() => void) | null; label?: string; words?: ComponentChildren; children: ComponentChildren };

// The bar's frame: back first, then what it acts on, then what is asked. At the foot of a
// picture's page (`onBack` null) the page says both, so it has neither. `words`: the box the
// bar takes words in, on a line of its own over the rest; a bar without one is a single line.
export function AskFrame({ pictures, onBack, label = t("what to do with the selection"), words = null, children }: AskFrameProps): JSX.Element {
  return (
    <div class={"ask" + (words ? " words" : "")} role="group" aria-label={label} onKeyDown={escapes(onBack)}>
      {words}
      {onBack && <IconButton icon={IconChevronLeft} label={t("back")} hint={t("back (esc)")} onClick={onBack} />}
      {onBack && <AskOn pictures={pictures} />}
      {children}
    </div>
  );
}

// The next reference the pipeline has and nothing is in yet; null when it takes no more.
function freeReference({ slots, pictureSlots }: EditForm): string | null {
  return slots.find((slot) => isReference(slot) && pictureSlots.choiceOf(slot.node).gets === "none")?.node ?? null;
}

export function AddReference({ form }: { form: EditForm }): JSX.Element | null {
  const free = freeReference(form);
  if (!form.slots.some(isReference)) return null;
  return (
    <IconButton icon={IconPlus} disabled={!free} label={t("add a reference")}
      hint={free ? t("add a reference") : t("this pipeline takes no more references")}
      onClick={() => free && form.pictureSlots.setPicking(free)} />
  );
}

type WordsBoxProps = { label: string; placeholder?: string; value: string; isFocused: boolean; onInput: (words: string) => void; onEnter: () => void };

// The line a bar takes words in: it grows as they wrap, and Enter renders.
export function WordsBox({ label, placeholder = label, value, isFocused, onInput, onEnter }: WordsBoxProps): JSX.Element {
  return (
    <label class="writer-idea">
      <TextArea bare autoFocus={isFocused} rows={1} maxLength={PROMPT_MAX} ariaLabel={label} placeholder={placeholder} value={value}
        sendsOnEnter onSubmit={(event) => { event.preventDefault(); onEnter(); }} onInput={(event) => onInput(event.currentTarget.value)} />
    </label>
  );
}

// The words: what should change, or the whole prompt (ask_prompt.tsx).
type AskWordsProps = { form: EditForm; isPrompt: boolean; isNext: boolean; isFocused: boolean; onWords: (words: string) => void; onEnter: () => void };

export function AskWords({ form, isPrompt, isNext, isFocused, onWords, onEnter }: AskWordsProps): JSX.Element {
  const count = form.total / form.seeds;
  const asks = isPrompt ? t("the whole prompt") : count > 1 ? t("what should change on all {n}?", { n: count }) : isNext ? t("what else should change?") : t("what should change?");
  const type = (text: string) => { if (isPrompt) form.own.touch(); onWords(text); form.setInstruction(text); };
  return <WordsBox label={asks} value={form.instruction} isFocused={isFocused} onInput={type} onEnter={onEnter} />;
}

// What the place hears of an edit: asked (its id on the line, how many pictures it makes), what
// it made, and that it made nothing after all.
export type AskHeard = { onAsked: (id: string, total: number) => void; onMade: (count: number) => void; onGone: (id: string) => void };

// A whole prompt is sent as it stands: the pipeline's enhancer does not write another from it. The
// one it wrote from a change (`written`) goes with the change.
const askedBody = (form: EditForm, images: string[], written: string): Record<string, unknown> => ({
  ...bodyOf(form, images), ...(form.mode.isVariant && form.isEnhanced ? { skip_enhancer: true } : {}), ...(written ? { written } : {}),
});

// Puts the edit on the line; a picture that is no render here is copied into the project first.
function useAsk(pictures: ReadonlyArray<EditPicture>, form: EditForm, written: string, { onAsked, onMade, onGone }: AskHeard) {
  const track = useProgress();
  const showBanner = useBanner();
  const action = useAction();
  const begin = () => {
    if (!form.isReady || action.busy) return;
    action.run(async () => {
      const images = await heldIds(pictures);
      let asked = "";
      const { total } = form;
      track(form.mode.job(pictures), null, { render: { kind: "edit", body: askedBody(form, images, written) }, stage: "assets",
        onId: (id) => { asked = id; onAsked(id, total); } })
        .then((made) => onMade(made.run_image_ids.length))
        .catch((error) => { onGone(asked); if (!(error as { cancelled?: boolean }).cancelled) showBanner.error(error); });
    });
  };
  return { begin, isBusy: action.busy };
}

type AskBarProps = { pictures: EditPicture[]; onBack: (() => void) | null; heard: AskHeard };

// The chip that says how it renders, and opens it.
export function AskHowChip({ form, isOpen, onToggle }: { form: EditForm; isOpen: boolean; onToggle: () => void }): JSX.Element {
  return <Chip expanded={isOpen} title={t("how it renders")} onClick={onToggle}><span class="ask-sum">{howSummary(form)}</span> <IconChevronDown size="sm" /></Chip>;
}

// Why nothing renders now, and the way to the settings that mend it. It stands where the chip was:
// there is nothing to set up for a render that cannot be asked. `pipeline` is what it renders with:
// one that runs on another ComfyUI than the one in use waits on that one, which is then named.
export function AskDown({ pipeline }: { pipeline?: string | null }): JSX.Element {
  const { name } = useComfyHealth({ pipeline });
  return (
    <>
      <span class="ask-down" role="status">{name ? t("{name} is not answering", { name }) : t("ComfyUI is not answering")}</span>
      <button type="button" class="btn text" onClick={() => openSettings("comfyui")}>{t("connections…")}</button>
    </>
  );
}

// Why nothing renders now, and the button that renders `total`.
type AskGoProps = { total: number; isReady: boolean; isDown: boolean; pipeline: string | null; onGo: () => void };

export function AskGo({ total, isReady, isDown, pipeline, onGo }: AskGoProps): JSX.Element {
  return (
    <>
      {isDown && <AskDown pipeline={pipeline} />}
      <button type="button" class="btn filled" disabled={!isReady || isDown} onClick={onGo}>{t("render {n}", { n: total })}</button>
    </>
  );
}

// The bar's words: the edit they make, whether they are a change or the whole prompt, the prompt the
// pipeline wrote from a change, and the draft kept of them.
function useAskWords(pictures: EditPicture[]) {
  const key = editKey(pictures);
  const draft = { ...NOT_ASKED, ...askDrafts.of(key, NOT_ASKED) };
  const [isPrompt, setPrompt] = useState(draft.isPrompt);
  const form = useEditForm(pictures, isPrompt ? VARIANT_MODE : EDIT_MODE, draft.text, { isSwitched: true });
  const change = useWritten(form, pictures);
  const filled = useRef("");
  const keepDraft = (text: string) => askDrafts.keep(key, { text, isPrompt }, NOT_ASKED);
  // The whole prompt opens on the one written, once: what was changed in it since is kept.
  const choose = (next: boolean) => {
    if (next && change.text && change.text !== filled.current) {
      filled.current = change.text;
      form.fillPrompt(change.text);
      askDrafts.keep(key, { text: change.text, isPrompt: true }, NOT_ASKED);
    }
    setPrompt(next);
  };
  const clear = () => { if (isPrompt) return; change.drop(); form.setInstruction(""); askDrafts.forget(key); };
  return { form, isPrompt, change, written: isPrompt ? "" : change.text, choose, keepDraft, clear };
}

export function AskBar({ pictures, onBack, heard }: AskBarProps): JSX.Element {
  const { form, isPrompt, change, written, choose, keepDraft, clear } = useAskWords(pictures);
  const [isHowOpen, setHowOpen] = useState(false);
  const [hasAsked, setAsked] = useState(false);
  const isDown = useComfyDown({ pipeline: form.workflow });
  const { begin, isBusy } = useAsk(pictures, form, written, { ...heard, onAsked: (id, total) => {
    setHowOpen(false); setAsked(true); clear();
    heard.onAsked(id, total);
  } });
  return (
    <>
      {isHowOpen && !isDown && <AskHow form={form} />}
      <AskFrame pictures={pictures} onBack={onBack} words={<>
        <AskWords form={form} isPrompt={isPrompt} isNext={hasAsked} isFocused={!!onBack} onWords={keepDraft} onEnter={() => { if (!isDown) begin(); }} />
        {isPrompt && <AskDiff form={form} />}
      </>}>
        <AskSays form={form} written={change} isPrompt={isPrompt} onPrompt={choose} />
        <span class="grow"></span>
        <AddReference form={form} />
        {!isDown && <AskHowChip form={form} isOpen={isHowOpen} onToggle={() => setHowOpen(!isHowOpen)} />}
        <AskGo total={form.total} isReady={form.isReady && !isBusy} isDown={isDown} pipeline={form.workflow} onGo={begin} />
      </AskFrame>
      <SlotPicker state={form.pictureSlots} />
    </>
  );
}
