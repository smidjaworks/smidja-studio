// The ask bar (`.ask`; in the window canvas 2026-12-16, row a): the selection bar taking words. It
// says what it acts on, takes what should change, one chip says how it renders (ask_how.tsx opens
// over it) and one button renders, always in this order. It is the edit form every maker of an
// edit uses (edit_pictures.tsx, `useEditForm`), so the pipeline, the seeds and the settings are
// the ones chosen last, wherever that was.
//
// Asking clears the words and keeps the bar: the results land in the place, and the bar waits for
// the next change. Esc, or back, gives the selection's actions again; the words stay with the
// pictures (`drafts`) until they are rendered.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Chip } from "../ui/chip.js";
import { TextArea } from "../ui/fields.js";
import { IconChevronDown, IconChevronLeft, IconPlus } from "../ui/icons.js";
import { useAction } from "../ui/action.js";
import { useBanner } from "../ui/banner.js";
import { useProgress } from "../state/progress.js";
import { useComfyDown } from "../state/comfy.js";
import * as api from "../lib/api.js";
import { openSettings } from "../lib/settings_link.js";
import { t } from "../lib/i18n.js";
import { EDIT_MODE, VARIANT_MODE } from "./edit_modes.js";
import type { EditPicture } from "./edit_modes.js";
import { bodyOf, editKey, useEditForm } from "./edit_pictures.js";
import type { EditForm } from "./edit_pictures.js";
import { SlotPicker, isReference } from "./edit_slots.js";
import { AskHow, howSummary } from "./ask_how.js";
import { AskOn } from "./ask_on.js";
import { AskDiff, AskSays } from "./ask_prompt.js";

const MAX_WORDS = 4000;

// The words typed last for the same pictures, a change not rendered yet or their whole prompt, while
// the page is open.
type Draft = { text: string; isPrompt: boolean };
const drafts = new Map<string, Draft>();

// Esc anywhere in the bar goes back, and stays here: the grid would let the selection go.
const escapes = (onBack: (() => void) | null) => (event: KeyboardEvent) => {
  if (event.key !== "Escape" || !onBack) return;
  event.preventDefault();
  event.stopPropagation();
  onBack();
};

type AskFrameProps = { pictures: ReadonlyArray<EditPicture>; onBack: (() => void) | null; label?: string; isWhole?: boolean; children: ComponentChildren };

// The bar's frame: back first, then what it acts on, then what is asked. At the foot of a
// picture's page (`onBack` null) the page says both, so it has neither. `isWhole`: the box holds a
// whole prompt, so it has the width to itself.
export function AskFrame({ pictures, onBack, label = t("what to do with the selection"), isWhole = false, children }: AskFrameProps): JSX.Element {
  return (
    <div class={"ask" + (isWhole ? " whole" : "")} role="group" aria-label={label} onKeyDown={escapes(onBack)}>
      {onBack && <button type="button" class="icon-btn" title={t("back (esc)")} aria-label={t("back")} onClick={onBack}><IconChevronLeft size="md" /></button>}
      {onBack && <AskOn pictures={pictures} />}
      {children}
    </div>
  );
}

// The next reference the pipeline has and nothing is in yet; null when it takes no more.
function freeReference({ slots, pictureSlots }: EditForm): string | null {
  return slots.find((slot) => isReference(slot) && pictureSlots.choiceOf(slot.node).gets === "none")?.node ?? null;
}

function AddReference({ form }: { form: EditForm }): JSX.Element | null {
  const free = freeReference(form);
  if (!form.slots.some(isReference)) return null;
  return (
    <button type="button" class="icon-btn" disabled={!free} aria-label={t("add a reference")}
      title={free ? t("add a reference") : t("this pipeline takes no more references")}
      onClick={() => free && form.pictureSlots.setPicking(free)}><IconPlus size="md" /></button>
  );
}

// The words: what should change, or the whole prompt (ask_prompt.tsx).
type AskWordsProps = { form: EditForm; isPrompt: boolean; isNext: boolean; isFocused: boolean; onWords: (words: string) => void; onEnter: () => void };

function AskWords({ form, isPrompt, isNext, isFocused, onWords, onEnter }: AskWordsProps): JSX.Element {
  const count = form.total / form.each;
  const asks = isPrompt ? t("the whole prompt") : count > 1 ? t("what should change on all {n}?", { n: count }) : isNext ? t("what else should change?") : t("what should change?");
  const type = (text: string) => { if (isPrompt) form.own.touch(); onWords(text); form.setInstruction(text); };
  return (
    <label class="writer-idea">
      <TextArea bare autoFocus={isFocused} rows={1} maxLength={MAX_WORDS} ariaLabel={asks} placeholder={asks} value={form.instruction}
        sendsOnEnter onSubmit={(event) => { event.preventDefault(); onEnter(); }} onInput={(event) => type(event.currentTarget.value)} />
    </label>
  );
}

// What the place hears of an edit: asked (its id on the line, how many pictures it makes), what
// it made, and that it made nothing after all.
export type AskHeard = { onAsked: (id: string, total: number) => void; onMade: (count: number) => void; onGone: (id: string) => void };

// A whole prompt is sent as it stands: the pipeline's enhancer does not write another from it.
const askedBody = (form: EditForm, images: string[]): Record<string, unknown> =>
  ({ ...bodyOf(form, images), ...(form.mode.isVariant && form.isEnhanced ? { skip_enhancer: true } : {}) });

// Puts the edit on the line; a picture that is no render here is copied into the project first.
function useAsk(pictures: ReadonlyArray<EditPicture>, form: EditForm, { onAsked, onMade, onGone }: AskHeard) {
  const track = useProgress();
  const showBanner = useBanner();
  const action = useAction();
  const begin = () => {
    if (!form.isReady || action.busy) return;
    action.run(async () => {
      const images = await Promise.all(pictures.map((picture) =>
        picture.render ?? api.generate.keepSource({ library_id: picture.library }).then((kept) => kept.id)));
      let asked = "";
      const { total } = form;
      track(form.mode.job(pictures), null, { render: { kind: "edit", body: askedBody(form, images) }, stage: "assets",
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
  return <Chip expanded={isOpen} title={t("how it renders")} onClick={onToggle}>{howSummary(form)} <IconChevronDown size="sm" /></Chip>;
}

// Why nothing renders now, and the way to the settings that mend it.
export function AskDown(): JSX.Element {
  return (
    <>
      <span class="ask-down" role="status">{t("ComfyUI is not answering")}</span>
      <button type="button" class="btn text" onClick={() => openSettings("comfyui")}>{t("connections…")}</button>
    </>
  );
}

// Why nothing renders now, and the button that renders `total`.
export function AskGo({ total, isReady, isDown, onGo }: { total: number; isReady: boolean; isDown: boolean; onGo: () => void }): JSX.Element {
  return (
    <>
      {isDown && <AskDown />}
      <button type="button" class="btn filled" disabled={!isReady || isDown} onClick={onGo}>{t("render {n}", { n: total })}</button>
    </>
  );
}

export function AskBar({ pictures, onBack, heard }: AskBarProps): JSX.Element {
  const key = editKey(pictures);
  const draft = drafts.get(key);
  const [isPrompt, setPrompt] = useState(!!draft?.isPrompt);
  const [isHowOpen, setHowOpen] = useState(false);
  const [hasAsked, setAsked] = useState(false);
  const form = useEditForm(pictures, isPrompt ? VARIANT_MODE : EDIT_MODE, draft?.text ?? "", true);
  const isDown = useComfyDown();
  const { begin, isBusy } = useAsk(pictures, form, { ...heard, onAsked: (id, total) => {
    setHowOpen(false); setAsked(true); if (!isPrompt) { form.setInstruction(""); drafts.delete(key); }
    heard.onAsked(id, total);
  } });
  return (
    <>
      {isHowOpen && <AskHow form={form} />}
      <AskFrame pictures={pictures} onBack={onBack} isWhole={isPrompt}>
        <AskSays form={form} isPrompt={isPrompt} onPrompt={setPrompt} />
        <AskWords form={form} isPrompt={isPrompt} isNext={hasAsked} isFocused={!!onBack} onWords={(text) => { drafts.set(key, { text, isPrompt }); }} onEnter={() => { if (!isDown) begin(); }} />
        {isPrompt && <AskDiff form={form} />}
        {isPrompt && <span class="grow"></span>}
        <AddReference form={form} />
        <AskHowChip form={form} isOpen={isHowOpen} onToggle={() => setHowOpen(!isHowOpen)} />
        <AskGo total={form.total} isReady={form.isReady && !isBusy} isDown={isDown} onGo={begin} />
      </AskFrame>
      <SlotPicker state={form.pictureSlots} />
    </>
  );
}
