// Editing one prompt by talking to the writer: say what to change, see the prompt with only that
// changed (a word diff against the text it started from), and keep going. Each answer is the whole
// prompt, so "use this" takes the latest as it is. The thread is the page's; every ask sends it.
// Used under a batch row's rewrite ("edit this one") and under a saved prompt's text box.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useProgress } from "../state/progress.js";
import { useAction } from "../ui/action.js";
import { TextField } from "../ui/fields.js";
import { PromptDiff } from "./prompt_diff.js";
import { t } from "../lib/i18n.js";
import { ModelOffline } from "./model_status.js";

type AskFieldProps = {
  label: ComponentChildren;
  value: string;
  placeholder?: string;
  onInput: (text: string) => void;
  onEnter?: () => void;
  disabled?: boolean;
  quick?: ReadonlyArray<string>;
  onQuick?: (text: string) => void;
  children?: ComponentChildren;
};

// What should change in a prompt, said in words: a captioned line, then the `quick` nudges, each one
// click (`onQuick(text)`), and the caller's buttons (`children`) at the end of the row.
export function AskField({ label, value, placeholder, onInput, onEnter, disabled, quick = [], onQuick, children }: AskFieldProps): JSX.Element {
  return <><label class="field"><span>{label}</span>
      <TextField bare value={value} disabled={disabled} placeholder={placeholder}
        onInput={(event) => onInput(event.currentTarget.value)} onEnter={onEnter} /></label>
    <div class="regen-foot">
      {quick.length > 0 && <span class="hint">{t("quick:")}</span>}
      {quick.map((nudge) => <button type="button" key={nudge} class="chip pick" disabled={disabled} onClick={() => onQuick?.(nudge)}>{nudge}</button>)}
      <span class="grow"></span>
      {children}
    </div></>;
}

// One ask and what the writer answered.
type Turn = { ask: string; prompt: string; note?: string | null; unchanged?: boolean };

// useProgress()'s track, as a chat edit calls it.
type TrackChat = (label: string, run: (id: string) => Promise<Answer<"chatEditPrompt">>) => Promise<Answer<"chatEditPrompt">>;

type ChatOptions = { prompt: string; target?: string | null; rules: string };

// The thread: the turns so far, the ask being typed, and `send(text?)` that asks the writer.
function useChat({ prompt, target, rules }: ChatOptions) {
  const track: TrackChat = useProgress();
  const { busy: isAsking, run } = useAction();
  const [turns, setTurns] = useState<Turn[]>([]); // oldest first
  const [ask, setAsk] = useState("");
  const send = (text?: string) => {
    const wanted = (text ?? ask).trim();
    if (!wanted || isAsking) return;
    const body = { prompt, ask: wanted, turns: turns.map((turn) => ({ ask: turn.ask, prompt: turn.prompt })), target_model: target || null, rules };
    run(() => track(t("editing a prompt"), (id) => api.prompts.chatEdit(body, id)), {
      onDone: (answer) => {
        setTurns((now) => [...now, { ask: wanted, prompt: answer.prompt, note: answer.note || answer.format_note, unchanged: answer.unchanged }]);
        setAsk("");
      },
    });
  };
  return { turns, ask, setAsk, isAsking, send };
}

type ThreadProps = { turns: Turn[]; prompt: string };

// What was asked and answered; the latest answer as a diff against the prompt it started from.
function Thread({ turns, prompt }: ThreadProps): JSX.Element {
  const latest = turns[turns.length - 1];
  return <ol class="pchat-thread" aria-label={t("what you asked and what the writer changed")}>
    {turns.map((turn, i) => <li key={i}>
      <div class="pchat-turn"><span class="pchat-who">{t("you")}</span><span>{turn.ask}</span></div>
      <div class="pchat-turn"><span class="pchat-who">{t("writer")}</span>
        {turn === latest
          ? <div class="pchat-answer">
              <PromptDiff className="pdiff" label={t("the prompt with the changes asked for")} before={prompt} after={turn.prompt} />
              {(turn.note || turn.unchanged) && <span class="hint">{turn.unchanged ? t("nothing changed") + (turn.note ? ": " : "") : ""}{turn.note}</span>}
            </div>
          : <span class="hint">{turn.note || t("changed the prompt")} · {t("superseded")}</span>}</div>
    </li>)}
  </ol>;
}

type PromptChatProps = {
  prompt: string;
  target?: string | null;
  rules?: string;
  quick?: ReadonlyArray<string>;
  useLabel?: string;
  onUse: (text: string) => void;
  children?: ComponentChildren;
};

// `prompt` is the text the thread starts from; `onUse(text)` takes the latest answer.
// `quick` are nudges to ask with one click; `children` go in the foot, before "use this".
export function PromptChat({ prompt, target, rules = "", quick = [], useLabel = t("use this"), onUse, children }: PromptChatProps): JSX.Element {
  const { turns, ask, setAsk, isAsking, send } = useChat({ prompt, target, rules });
  const latest = turns.length ? turns[turns.length - 1] : null;
  return <div class="pchat">
    <ModelOffline what={t("editing a prompt")} />
    {turns.length > 0 && <Thread turns={turns} prompt={prompt} />}
    <AskField label={turns.length ? t("what else should change?") : t("what should change?")} value={ask} disabled={isAsking}
      placeholder={turns.length ? t("and only three tails") : t("the crown becomes small antlers")}
      onInput={setAsk} onEnter={() => send()} quick={quick} onQuick={send}>
      {children}
      <button type="button" class="btn tonal small" disabled={isAsking || !ask.trim()} onClick={() => send()}>
        {isAsking ? t("asking…") : turns.length ? t("ask again") : t("ask")}</button>
      <button type="button" class="btn filled small" disabled={!latest || latest.unchanged || isAsking}
        onClick={() => latest && onUse(latest.prompt)}>{useLabel}</button>
    </AskField>
  </div>;
}
