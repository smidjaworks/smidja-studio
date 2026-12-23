// Again, with other words (TODO canvas 2026-12-19, 1): the asset's prompt in a field, so a render
// (a clip, a track's caption, a picture) can be asked again with its words changed. *again, new
// seed* asks it as it was; *render these words →* asks it with the field's words, on while they
// differ from its own. Under them, what stays: its pipeline, its pictures and its size. The place
// says what asks (`MakeAgain`, stages/assets/use_again.ts); the selection bar's *again…* comes
// here through `focusAgainWords()`.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { TextArea } from "../ui/fields.js";
import { IconDice } from "../ui/icons.js";
import type { MakeAgain } from "./make_list.js";
import { PROMPT_MAX } from "./edit_modes.js";

// The field on screen now, for the selection bar's *again…*.
let shownField: HTMLTextAreaElement | null = null;

// Puts the cursor in the words of the asset shown, at their end; false when none is on screen.
export function focusAgainWords(): boolean {
  if (!shownField) return false;
  shownField.focus();
  shownField.setSelectionRange(shownField.value.length, shownField.value.length);
  return true;
}

type AgainWordsProps = {
  // The words it was made with.
  prompt: string;
  // Its pipeline by its title, and whether it was made from a picture (an edit, a clip from a still).
  pipeline: string;
  isFromPicture: boolean;
  again: MakeAgain;
};

export function AgainWords({ prompt, pipeline, isFromPicture, again }: AgainWordsProps): JSX.Element {
  const [draft, setDraft] = useState(prompt);
  const field = useRef<HTMLTextAreaElement | null>(null);
  useEffect(() => { setDraft(prompt); }, [prompt]);
  useEffect(() => {
    shownField = field.current;
    return () => { if (shownField === field.current) shownField = null; };
  }, []);
  const words = draft.trim();
  const isChanged = words !== "" && words !== prompt.trim();
  const render = () => { if (isChanged && again.words) again.words(words); };
  const stays = isFromPicture ? t("same start picture and size") : t("same settings and size");
  return (
    <section class="lbx-block again-words" aria-label={t("again, with other words")}>
      <div class="lbx-block-head"><span class="lbx-label">{t("prompt")}</span><span class="grow"></span>
        <span class="hint">{t("change it to render other words")}</span></div>
      <label class="writer-idea"><TextArea bare rows={3} ariaLabel={t("prompt")} value={draft} maxLength={PROMPT_MAX} inputRef={field}
        onInput={(event) => setDraft(event.currentTarget.value)} onSubmit={render} /></label>
      <div class="again-words-row">
        <button type="button" class="btn tonal small" disabled={!!again.why} title={again.why || ""} onClick={again.open}>
          <IconDice size="sm" /> {t("again, new seed")}</button>
        <button type="button" class="btn filled small" disabled={!!again.why || !isChanged || !again.words}
          title={isChanged ? t("one more of it, asked with these words") : t("change the words first")} onClick={render}>
          {t("render these words →")}</button>
      </div>
      <span class="hint again-words-stays">{pipeline ? `${pipeline} · ${stays}` : stays}</span>
    </section>
  );
}
