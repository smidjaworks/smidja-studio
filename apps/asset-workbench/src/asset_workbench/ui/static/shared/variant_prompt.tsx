// A variant's prompt box (edit_pictures.tsx in its variant mode; make from canvas 2026-11-15, 2A):
// it opens holding the prompt that made the picture (`GET /generate/own-prompt`: an edit's result
// answers the prompt of the picture it was edited from), which is changed where the variant
// should differ. Under it, "back to its prompt" puts that prompt back and "draft with the writer"
// asks the writer for a varied one (`POST /prompts/variant`).

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { TextArea } from "../ui/fields.js";
import { DialogError } from "../ui/dialog_error.js";
import { useAction } from "../ui/action.js";
import { useAnswer } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { t } from "../lib/i18n.js";
import type { EditPicture } from "./edit_modes.js";

// The longest prompt an edit render takes.
const MAX_PROMPT = 4000;

type Own = Answer<"getOwnPrompt">;

// The picture's own prompt, read once and put in the box until the person has typed in it.
// `picture` is null for an edit, which has no prompt to start from. `isFilled`: the box opens with
// words of its own (asked again from its results), which the picture's prompt does not replace.
export function useOwnPrompt(picture: EditPicture | null, setPrompt: (text: string) => void, isFilled = false) {
  const asked = picture && (picture.render ? { render: picture.render } : { library: picture.library });
  const { answer: own, error } = useAnswer<Own>(() => (asked ? api.generate.ownPrompt(asked) : null), [picture?.key], { empty: null });
  const [isTouched, setTouched] = useState(isFilled);
  useEffect(() => { if (own && !isTouched) setPrompt(own.prompt); }, [own]);
  return { own, isFailed: !!error, touch: () => setTouched(true), restore: () => { if (own) setPrompt(own.prompt); } };
}

export type OwnPromptState = ReturnType<typeof useOwnPrompt>;

// What is said of the prompt in the box (and by the ask bar, ask_prompt.tsx).
export function ownPromptHint({ own, isFailed }: OwnPromptState): string {
  if (isFailed) return t("its prompt could not be read; write what the picture shows");
  if (!own) return t("reading its prompt…");
  if (own.origin === "none") return t("the picture goes in as the source; no prompt came with it, so write what it shows");
  if (own.origin === "source") return t("the picture goes in as the source; the prompt of the picture it was edited from is filled in");
  return t("the picture goes in as the source; its own prompt is filled in");
}

// The writer's draft of a varied prompt, from the picture's own when it has one, else the box's.
function useDraft(value: string, own: Own | null, setPrompt: (text: string) => void) {
  const action = useAction({ inline: true });
  const original = (own?.prompt || value).trim();
  const run = () => action.run(async () => { setPrompt((await api.prompts.variant({ prompt: original })).prompt); });
  return { run, canRun: !!original && !action.busy, isDrafting: action.busy, problem: action.problem };
}

type VariantPromptProps = { value: string; onInput: (text: string) => void; state: OwnPromptState };

export function VariantPrompt({ value, onInput, state }: VariantPromptProps): JSX.Element {
  const { own } = state;
  const type = (text: string) => { state.touch(); onInput(text); };
  const draft = useDraft(value, own, type);
  const canRestore = !!own && own.origin !== "none" && value !== own.prompt;
  return (
    <div class="fedit-prompt">
      <TextArea label={t("prompt · the words that made it; change what should differ")} rows={6} value={value} maxLength={MAX_PROMPT}
        placeholder={own?.origin === "none" ? t("what the picture shows, and what should differ") : ""}
        onInput={(event: { currentTarget: HTMLTextAreaElement }) => type(event.currentTarget.value)} />
      <div class="fedit-prompt-foot row gap-6">
        <span class="hint grow">{ownPromptHint(state)}</span>
        <button type="button" class="btn text small" disabled={!canRestore} onClick={state.restore}>{t("back to its prompt")}</button>
        <button type="button" class="btn text small" disabled={!draft.canRun}
          title={draft.canRun || draft.isDrafting ? t("ask the writer for a varied prompt") : t("there is no prompt to draft from; write what the picture shows first")}
          onClick={draft.run}>{draft.isDrafting ? t("drafting…") : t("draft with the writer")}</button>
      </div>
      <DialogError error={draft.problem} />
    </div>
  );
}
