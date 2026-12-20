// What the edit dialog's words are (TODO canvas 2026-11-18, E1): *say what to change*, an
// instruction to the edit pipeline (an edit), or *rewrite its prompt*, the prompt that made the
// picture with what should differ changed (a variant). One dialog, one menu entry (*edit…*); the
// switch sits over the text box and the last choice is the person's (`picture_edit.words`, a
// global pref). Several pictures have a prompt each, so they are always said.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Segmented } from "../ui/toggles.js";
import { pref, usePref } from "../lib/prefs.js";
import { t } from "../lib/i18n.js";

export type Words = "say" | "prompt";
export const SAY: Words = "say";
export const PROMPT: Words = "prompt";

const isWords = (value: unknown): boolean => value === SAY || value === PROMPT;

// Before a way is chosen here, one who last made a variant from the viewer starts with a prompt.
const firstWords = (): Words => (pref<string>("viewer.make_last", "") === "variant" ? PROMPT : SAY);

// `asked`: the way it was opened (again, with changes; a variant session from before), else the
// remembered one. Chosen here, it is remembered.
export function useWords(count: number, asked: boolean | undefined) {
  const [chosen, setChosen] = usePref<Words>("picture_edit.words", firstWords(), { scope: "global", valid: isWords });
  const [opened, setOpened] = useState<Words | null>(asked === undefined ? null : asked ? PROMPT : SAY);
  const canPrompt = count === 1;
  const words: Words = canPrompt ? opened ?? chosen : SAY;
  const choose = (next: Words): void => { setOpened(null); setChosen(next); };
  return { words, canPrompt, choose };
}

export type WordsState = ReturnType<typeof useWords>;

const hintOf = (words: Words): string => (words === PROMPT
  ? t("the prompt that made it is filled in; change what should differ")
  : t("an instruction to the edit pipeline: what to change, the rest stays"));

// The switch, with what the chosen way means beside it.
export function EditWords({ state }: { state: WordsState }): JSX.Element {
  const options = [
    { value: SAY, label: t("say what to change") },
    { value: PROMPT, label: t("rewrite its prompt"), disabled: !state.canPrompt,
      title: state.canPrompt ? undefined : t("takes one picture: each picture has its own prompt") },
  ];
  return (
    <div class="fedit-words row gap-10">
      <Segmented label={t("what you write")} value={state.words} options={options} onChange={(next: Words) => state.choose(next)} />
      <span class="hint">{hintOf(state.words)}</span>
    </div>
  );
}
