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

const MAX_WORDS = 4000;

// The words typed for the same pictures and not rendered yet, while the page is open.
const drafts = new Map<string, string>();

// Esc anywhere in the bar goes back, and stays here: the grid would let the selection go.
const escapes = (onBack: () => void) => (event: KeyboardEvent) => {
  if (event.key !== "Escape") return;
  event.preventDefault();
  event.stopPropagation();
  onBack();
};

// The bar's frame: back first, then what it acts on, then what is asked.
export function AskFrame({ pictures, onBack, children }: { pictures: ReadonlyArray<EditPicture>; onBack: () => void; children: ComponentChildren }): JSX.Element {
  return (
    <div class="ask" role="group" aria-label={t("what to do with the selection")} onKeyDown={escapes(onBack)}>
      <button type="button" class="icon-btn" title={t("back (esc)")} aria-label={t("back")} onClick={onBack}><IconChevronLeft size="md" /></button>
      <AskOn pictures={pictures} />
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

// The words: what should change, or the prompt itself once "edit this instead" was pressed.
function AskWords({ form, isPrompt, isNext, onWords, onEnter }: { form: EditForm; isPrompt: boolean; isNext: boolean; onWords: (words: string) => void; onEnter: () => void }): JSX.Element {
  const count = form.total / form.each;
  const asks = isPrompt ? t("its prompt, rewritten") : count > 1 ? t("what should change on all {n}?", { n: count }) : isNext ? t("what else should change?") : t("what should change?");
  const type = (text: string) => { if (isPrompt) form.own.touch(); else onWords(text); form.setInstruction(text); };
  return (
    <label class="writer-idea">
      <TextArea bare autoFocus rows={1} maxLength={MAX_WORDS} ariaLabel={asks} placeholder={asks} value={form.instruction}
        sendsOnEnter onSubmit={(event) => { event.preventDefault(); onEnter(); }} onInput={(event) => type(event.currentTarget.value)} />
    </label>
  );
}

// What the place hears of an edit: asked (its id on the line, how many pictures it makes), what
// it made, and that it made nothing after all.
export type AskHeard = { onAsked: (id: string, total: number) => void; onMade: (count: number) => void; onGone: (id: string) => void };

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
      track(form.mode.job(pictures), null, { render: { kind: "edit", body: bodyOf(form, images) }, stage: "assets",
        onId: (id) => { asked = id; onAsked(id, total); } })
        .then((made) => onMade(made.run_image_ids.length))
        .catch((error) => { onGone(asked); if (!(error as { cancelled?: boolean }).cancelled) showBanner.error(error); });
    });
  };
  return { begin, isBusy: action.busy };
}

type AskBarProps = { pictures: EditPicture[]; onBack: () => void; heard: AskHeard };

export function AskBar({ pictures, onBack, heard }: AskBarProps): JSX.Element {
  const key = editKey(pictures);
  const [isPrompt, setPrompt] = useState(false);
  const [isHowOpen, setHowOpen] = useState(false);
  const [hasAsked, setAsked] = useState(false);
  const form = useEditForm(pictures, isPrompt ? VARIANT_MODE : EDIT_MODE, drafts.get(key) ?? "", true);
  const isDown = useComfyDown();
  const { begin, isBusy } = useAsk(pictures, form, { ...heard, onAsked: (id, total) => {
    setHowOpen(false); setAsked(true); if (!isPrompt) { form.setInstruction(""); drafts.delete(key); }
    heard.onAsked(id, total);
  } });
  return (
    <>
      {isHowOpen && <AskHow form={form} isPrompt={isPrompt} onPrompt={pictures.length === 1 ? setPrompt : null} />}
      <AskFrame pictures={pictures} onBack={onBack}>
        <AskWords form={form} isPrompt={isPrompt} isNext={hasAsked} onWords={(words) => { drafts.set(key, words); }} onEnter={() => { if (!isDown) begin(); }} />
        <AddReference form={form} />
        <Chip expanded={isHowOpen} title={t("how it renders")} onClick={() => setHowOpen(!isHowOpen)}>{howSummary(form)} <IconChevronDown size="sm" /></Chip>
        {isDown && <span class="ask-down" role="status">{t("ComfyUI is not answering")}</span>}
        {isDown && <button type="button" class="btn text" onClick={() => openSettings("comfyui")}>{t("connections…")}</button>}
        <button type="button" class="btn filled" disabled={!form.isReady || isBusy || isDown} onClick={begin}>{t("render {n}", { n: form.total })}</button>
      </AskFrame>
      <SlotPicker state={form.pictureSlots} />
    </>
  );
}
