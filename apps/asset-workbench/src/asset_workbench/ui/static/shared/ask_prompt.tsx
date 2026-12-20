// The prompt in the ask bar (`.ask-says`, `.ask-peek`, `.ask-diff`; canvas *the prompt in the bar*
// 2026-12-16, A): a switch says what the bar's words are, a change or the whole prompt. Pointing
// at *whole prompt*, or reaching it with Tab, shows the prompt on a card over the bar, to read and
// to copy; pressing it puts the prompt in the box, with what was changed in it on a line under it.
// With a change typed and a pipeline that writes its own prompts, the card has it write the prompt
// with that change (ask_written.ts): the render then sends exactly that, and pressing *whole
// prompt* puts it in the box. Several pictures have a prompt each, so for them it is off and says so.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { Loading } from "../ui/empty.js";
import { useClickAway } from "../lib/hooks.js";
import { copyText } from "../lib/download.js";
import { diffWords } from "../lib/diff.js";
import type { DiffPart } from "../lib/diff.js";
import { t } from "../lib/i18n.js";
import type { EditForm } from "./edit_pictures.js";
import type { WrittenState } from "./ask_written.js";
import { ownPromptHint } from "./variant_prompt.js";

// Long enough to go from the word, across the line of words, to the card over the bar.
const LEAVE_MS = 450;
const WHOLE = "says-whole";

// Whether the card is open: from the word it hangs on, for as long as the pointer or the focus is
// on either. Pressing the word, or Esc, shuts it. `isHeld` (a prompt being written) keeps it open
// with the pointer gone, and what was written stays until the pointer has been on it and left; a
// press elsewhere shuts it all the same.
function usePeek(isHeld: boolean) {
  const [isOpen, setOpen] = useState(false);
  const timer = useRef(0);
  const ref = useRef<HTMLDivElement | null>(null);
  const isOnWord = (target: EventTarget | null) => !!(target as Element | null)?.closest?.("." + WHOLE);
  const show = (event: Event) => { if (isOnWord(event.target) || isOpen) { clearTimeout(timer.current); setOpen(true); } };
  const leave = () => { clearTimeout(timer.current); if (!isHeld) timer.current = window.setTimeout(() => setOpen(false), LEAVE_MS); };
  const shut = () => { clearTimeout(timer.current); setOpen(false); };
  // The first Esc shuts the card and keeps the bar.
  const handleKey = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !isOpen) return;
    event.preventDefault();
    event.stopPropagation();
    shut();
  };
  useEffect(() => () => clearTimeout(timer.current), []);
  useClickAway(ref, shut, isOpen);
  return { isOpen, shut, ref, open: () => { clearTimeout(timer.current); setOpen(true); }, on: { onPointerOver: show, onPointerLeave: leave, onFocusIn: show, onFocusOut: leave, onKeyDown: handleKey } };
}

// A prompt with its copy at the top of the card, and what else can be done with it.
function PeekHead({ label, prompt, children = null }: { label: string; prompt: string; children?: Children }): JSX.Element {
  const showBanner = useBanner();
  const copy = () => copyText(prompt).then((done) => (done ? showBanner.done(t("copied")) : showBanner.warn(t("could not copy"))));
  return (
    <div class="ask-how-row row"><span class="field-cap">{label}</span><span class="grow"></span>
      {prompt && <button type="button" class="btn text small" onClick={copy}>{t("copy")}</button>}{children}</div>
  );
}

// The prompt the pipeline wrote from the change: what the render sends.
function WrittenPeek({ written, onWrite }: { written: WrittenState; onWrite: () => void }): JSX.Element {
  return (
    <>
      <PeekHead label={t("with your change, written by the pipeline")} prompt={written.text}>
        <button type="button" class="btn text small" onClick={onWrite}>{t("write it again")}</button></PeekHead>
      <p>{written.text}</p>
      <span class="hint ask-peek-sent">{t("render uses exactly this. press whole prompt to change it first.")}</span>
    </>
  );
}

// What becomes of the change typed, which the prompt shown does not have in it: a pipeline that
// writes prompts can write it in now, another is sent the words.
function ChangeNext({ form, written, onWrite }: { form: EditForm; written: WrittenState; onWrite: () => void }): JSX.Element {
  if (!form.isEnhanced) return <span class="hint ask-peek-sent">{t("your change is not in it: your words are sent as you type them")}</span>;
  return (
    <div class="ask-how-row ask-peek-sent row"><span class="hint grow">{t("your change is not in it yet")}</span>
      <button type="button" class="btn tonal small" disabled={!written.canWrite} onClick={onWrite}>{t("write it with my change")}</button></div>
  );
}

const PeekWriting = ({ onStop }: { onStop: () => void }): JSX.Element => (
  <div class="ask-how-row ask-peek-sent row"><Loading inline>{t("the pipeline is writing it…")}</Loading><span class="grow"></span>
    <button type="button" class="btn text small" onClick={onStop}>{t("stop")}</button></div>
);

type PeekProps = { form: EditForm; written: WrittenState; onWrite: () => void };

function PromptPeek({ form, written, onWrite }: PeekProps): JSX.Element {
  const { own } = form.own;
  const prompt = own && own.origin !== "none" ? own.prompt : "";
  const label = own?.origin === "source" ? t("the prompt of the picture it was edited from") : t("the prompt it was made with");
  const card = useRef<HTMLDivElement | null>(null);
  // The button pressed goes while it writes, so the card takes the focus: Esc still shuts it.
  const write = () => { card.current?.focus(); onWrite(); };
  return (
    <div class="ask-peek" role="dialog" aria-label={t("the whole prompt")} ref={card} tabIndex={-1}>
      {written.text && !written.isWriting ? <WrittenPeek written={written} onWrite={write} /> : <>
        <PeekHead label={label} prompt={prompt} />
        {prompt ? <p>{prompt}</p> : <span class="hint">{ownPromptHint(form.own)}</span>}
        {written.isWriting ? <PeekWriting onStop={written.stop} />
          : form.instruction.trim() && <ChangeNext form={form} written={written} onWrite={write} />}
      </>}
    </div>
  );
}

type AskSaysProps = { form: EditForm; written: WrittenState; isPrompt: boolean; onPrompt: (isPrompt: boolean) => void };

export function AskSays({ form, written, isPrompt, onPrompt }: AskSaysProps): JSX.Element {
  const peek = usePeek(written.isWriting);
  const options = [
    { value: false, label: t("a change") },
    { value: true, label: t("whole prompt"), className: WHOLE, disabled: !form.one, title: form.one ? undefined : t("each picture has its own prompt; choose one") },
  ];
  return (
    <div class="ask-says" ref={peek.ref} {...(form.one && !isPrompt ? peek.on : {})}>
      <Segmented label={t("what you write")} value={isPrompt} options={options} onChange={(next: boolean) => { peek.shut(); onPrompt(next); }} />
      {peek.isOpen && !isPrompt && <PromptPeek form={form} written={written} onWrite={() => written.write(peek.open)} />}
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
