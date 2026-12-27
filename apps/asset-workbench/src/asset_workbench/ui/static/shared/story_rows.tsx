// The story's rows, drawn the same wherever the story is read: the quest card's steps table and a
// dialog's script in the story place (panels/story/quest.tsx, script.tsx), and a character's
// *story* view in the catalog (stages/catalog/story_view.tsx; make from canvas 2026-11-15, 6B).
//
// `StepsHead` and `StepRow` are the steps table's rows (`.story-step`): the number, the state pip
// and goal with a quote mark when the step has a dialog, where, who, and a last cell. The pip is
// the caller's: a button that moves the step on in the quest card, `StepPip` (a mark) where the
// table is only read. `ScriptRow` is one row of a script (`.script-row`), `SaidLine` a
// character's words in it, `owedMarks` what a row owes as warn chips, `QuestStatus` a quest's
// status as the catalog's `.st`.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { classes } from "../lib/format.js";
import { IconQuote } from "../ui/icons.js";
import { Avatar } from "./catalog_status.js";
import type { Owed } from "./owed.js";

// Someone in a step or on a line: a character of the catalog, with its portrait when it has one.
export type Portrayed = { portrait?: Schema<"Link"> | null };
type Named = Portrayed & { name: string };

// A character's portrait as a small picture, when it is a library image ("" when it has none).
export const portraitUrl = (who: Portrayed | null): string =>
  (who && who.portrait && who.portrait.ok && who.portrait.kind === "library" ? api.library.thumbUrl(who.portrait.ref, 64) : "");

const STATE_WORDS: Record<string, () => string> = { todo: () => t("planned"), begun: () => t("in progress"), done: () => t("done") };
export const stateWords = (state: string): string => (STATE_WORDS[state] ? STATE_WORDS[state]() : state);

const KIND_WORDS: Record<string, () => string> = { main: () => t("main"), side: () => t("side"), barks: () => t("barks") };
// A quest's kind in the page's words (the raw value when it has none).
export const kindWords = (kind: string): string => (KIND_WORDS[kind] ? KIND_WORDS[kind]() : kind);

const STATUS: Record<string, { cls: string; words: () => string }> = {
  planned: { cls: "planned", words: () => t("planned") },
  in_progress: { cls: "wip", words: () => t("in progress") },
  done: { cls: "done", words: () => t("done") },
};

// A quest's status, read from its steps.
export function QuestStatus({ status }: { status: string }): JSX.Element {
  const known = STATUS[status] || STATUS.planned;
  return <span class={"st " + known.cls}>{known.words()}</span>;
}

// A step's state as a mark, where the table is only read.
export function StepPip({ state }: { state: string }): JSX.Element {
  return <span class={"story-pip " + state} role="img" aria-label={t("state: {state}", { state: stateWords(state) })}></span>;
}

// Someone in a step, as a chip with their portrait.
export function WhoChip({ who }: { who: Named }): JSX.Element {
  return <span class="chip"><Avatar name={who.name} size="s" src={portraitUrl(who)} /> {who.name}</span>;
}

// The steps table's head; `tail` names the last column, when the table has one.
export function StepsHead({ tail }: { tail?: string }): JSX.Element {
  return (
    <div class="story-step head" role="row">
      <span role="columnheader"></span><span class="micro" role="columnheader">{t("step")}</span>
      <span class="micro" role="columnheader">{t("where")}</span><span class="micro" role="columnheader">{t("who")}</span>
      {tail && <span class="micro" role="columnheader">{tail}</span>}
    </div>
  );
}

// A row a click opens, opened from the keyboard too: a tab stop, and Enter or Space on the row
// itself (not on a control inside it) does what the click does. Nothing for a row with no click.
const pressable = (onClick?: () => void) => (onClick ? {
  tabIndex: 0,
  onClick,
  onKeyDown: (event: KeyboardEvent) => {
    if ((event.key !== "Enter" && event.key !== " ") || event.target !== event.currentTarget) return;
    event.preventDefault();
    onClick();
  },
} : {});

type StepRowProps = {
  n: number;
  goal: string;
  where: string | null;
  // The step's dialog by name, when it has one.
  dialog: string | null;
  pip: Children;
  who: Children;
  tail?: Children;
  className?: string;
  isUnfolded?: boolean;
  onClick?: () => void;
};

export function StepRow({ n, goal, where, dialog, pip, who, tail, className = "", isUnfolded, onClick }: StepRowProps): JSX.Element {
  return (
    <div class={classes("story-step", className)} role="row" aria-expanded={onClick ? !!isUnfolded : undefined} {...pressable(onClick)}>
      <span class="mono hint" role="cell">{n}</span>
      <span class="story-step-goal" role="cell">{pip}
        {goal ? <span title={goal}>{goal}</span> : <span class="hint">{t("untitled step")}</span>}
        {dialog && <span class="story-step-dialog" title={dialog}><IconQuote size="xs" /></span>}</span>
      <span class="hint" role="cell">{where || "—"}</span>
      <span class="cat-chips row gap-8" role="cell">{who}</span>
      {tail && <span role="cell">{tail}</span>}
    </div>
  );
}

const OWED_WORDS: Record<string, () => string> = {
  character: () => t("no such character"),
  portrait: () => t("no portrait"),
  background: () => t("no picture"),
  area: () => t("no such area"),
  dialog: () => t("no such dialog"),
};

// What a row owes, riding on it as warn chips.
export const owedMarks = (owed: Owed[]): JSX.Element[] =>
  owed.map((item) => <span key={item.kind + item.id} class="chip warn" title={item.name}>{OWED_WORDS[item.kind] ? OWED_WORDS[item.kind]() : item.kind}</span>);

type SaidLineProps = { who: Named | null; speaker: string; expression: string; intent?: string; cue: string; text: string; owed: JSX.Element[] };

// A character's words: the speaker in small capitals with the expression, the intent and the cue,
// then the words.
export function SaidLine({ who, speaker, expression, intent = "", cue, text, owed }: SaidLineProps): JSX.Element {
  return (
    <>
      <span class="script-speaker">
        {who ? <Avatar name={who.name} size="s" src={portraitUrl(who)} /> : null}
        <b>{speaker}</b>
        {expression && <span class="chip">{expression}</span>}
        {intent && <span class="script-intent">{intent}</span>}
        {cue && <span class="chip">🔊 {cue}</span>}
        {owed}
      </span>
      <span class="script-words">{text || <span class="hint">{t("(no words yet)")}</span>}</span>
    </>
  );
}

type ScriptRowProps = {
  n: Children;
  kind: string;
  label?: string;
  id?: string;
  className?: string;
  title?: string;
  tail?: Children;
  onClick?: () => void;
  children: Children;
};

// One row of a script: its number, its body, and a last cell (the story place's ×).
export function ScriptRow({ n, kind, label, id, className = "", title, tail, onClick, children }: ScriptRowProps): JSX.Element {
  return (
    <div id={id} class={classes("script-row " + kind, className)} role="listitem" aria-label={label} title={title} {...pressable(onClick)}>
      <span class="script-n mono hint">{n}</span>
      <span class="script-body">{children}</span>
      {tail}
    </div>
  );
}
