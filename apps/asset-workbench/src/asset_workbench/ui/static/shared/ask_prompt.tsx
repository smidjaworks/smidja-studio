// The prompt in the ask bar (`.ask-says`, `.ask-peek`, `.ask-diff`; canvas *the prompt in the bar*
// 2026-12-16, A): a switch says what the bar's words are, a change or the whole prompt. Pointing
// at *whole prompt*, or reaching it with Tab, shows the prompt on a card over the bar, to read and
// to copy; pressing it puts the prompt in the box, with what was changed in it on a line under it.
// Several pictures have a prompt each, so for them it is off and says so.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { copyText } from "../lib/download.js";
import { diffWords } from "../lib/diff.js";
import type { DiffPart } from "../lib/diff.js";
import { t } from "../lib/i18n.js";
import type { EditForm } from "./edit_pictures.js";
import { ownPromptHint } from "./variant_prompt.js";

// Long enough to go from the word to the card over it.
const LEAVE_MS = 250;
const WHOLE = "says-whole";

// Whether the card is open: from the word it hangs on, for as long as the pointer or the focus is
// on either. Pressing the word, or Esc, shuts it.
function usePeek() {
  const [isOpen, setOpen] = useState(false);
  const timer = useRef(0);
  const isOnWord = (target: EventTarget | null) => !!(target as Element | null)?.closest?.("." + WHOLE);
  const show = (event: Event) => { if (isOnWord(event.target) || isOpen) { clearTimeout(timer.current); setOpen(true); } };
  const leave = () => { clearTimeout(timer.current); timer.current = window.setTimeout(() => setOpen(false), LEAVE_MS); };
  const shut = () => { clearTimeout(timer.current); setOpen(false); };
  // The first Esc shuts the card and keeps the bar.
  const handleKey = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !isOpen) return;
    event.preventDefault();
    event.stopPropagation();
    shut();
  };
  useEffect(() => () => clearTimeout(timer.current), []);
  return { isOpen, shut, on: { onPointerOver: show, onPointerLeave: leave, onFocusIn: show, onFocusOut: leave, onKeyDown: handleKey } };
}

// What becomes of the words typed as a change, which the prompt shown does not have in it.
const whatIsSent = (form: EditForm): string => (form.isEnhanced && !form.skipEnhancer
  ? t("your change is not in it: the pipeline writes a whole prompt from your words while it renders")
  : t("your change is not in it: your words are sent as you type them"));

function PromptPeek({ form }: { form: EditForm }): JSX.Element {
  const showBanner = useBanner();
  const { own } = form.own;
  const prompt = own && own.origin !== "none" ? own.prompt : "";
  const copy = () => copyText(prompt).then((done) => (done ? showBanner.done(t("copied")) : showBanner.warn(t("could not copy"))));
  return (
    <div class="ask-peek" role="dialog" aria-label={t("the whole prompt")}>
      <div class="ask-how-row"><span class="field-cap">{own?.origin === "source" ? t("the prompt of the picture it was edited from") : t("the prompt it was made with")}</span><span class="grow"></span>
        {prompt && <button type="button" class="btn text small" onClick={copy}>{t("copy")}</button>}</div>
      {prompt ? <p>{prompt}</p> : <span class="hint">{ownPromptHint(form.own)}</span>}
      {prompt && form.instruction.trim() && <span class="hint ask-peek-sent">{whatIsSent(form)}</span>}
    </div>
  );
}

type AskSaysProps = { form: EditForm; isPrompt: boolean; onPrompt: (isPrompt: boolean) => void };

export function AskSays({ form, isPrompt, onPrompt }: AskSaysProps): JSX.Element {
  const peek = usePeek();
  const options = [
    { value: false, label: t("a change") },
    { value: true, label: t("whole prompt"), className: WHOLE, disabled: !form.one, title: form.one ? undefined : t("each picture has its own prompt; choose one") },
  ];
  return (
    <div class="ask-says" {...(form.one && !isPrompt ? peek.on : {})}>
      <Segmented label={t("what you write")} value={isPrompt} options={options} onChange={(next: boolean) => { peek.shut(); onPrompt(next); }} />
      {peek.isOpen && !isPrompt && <PromptPeek form={form} />}
    </div>
  );
}

const ChangedWords = ({ parts }: { parts: DiffPart[] }): JSX.Element => <>
  {parts.map((part, at) => (part.kind === "add" ? <mark key={at}>{part.text}</mark> : <del key={at}>{part.text}</del>))}
</>;

// Under the whole prompt: what is different from the one that made the picture, and the way back.
export function AskDiff({ form }: { form: EditForm }): JSX.Element {
  const { own } = form.own;
  const hasOwn = !!own && own.origin !== "none";
  const changed = hasOwn ? diffWords(own.prompt, form.instruction).filter((part) => part.kind !== "same") : [];
  if (!changed.length) return <div class="ask-diff"><span>{own?.origin === "own" ? t("this is the prompt it was made with") : ownPromptHint(form.own)}</span></div>;
  return (
    <div class="ask-diff" role="group" aria-label={t("what you changed")}>
      <span>{t("you changed")}</span><span class="ask-diff-words"><ChangedWords parts={changed} /></span>
      <button type="button" class="btn text small" onClick={form.own.restore}>{t("put it back")}</button>
    </div>
  );
}
