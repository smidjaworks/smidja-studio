// What the effects side shows and has open: what narrows the list, the sound in the pane (in the
// address, so a link opens it), for whom a sound is being written, and what several ticked sounds are
// given.

import { useState } from "../../../vendor/hooks.module.js";
import { usePref } from "../../../lib/prefs.js";
import { setHashParams, useHashParam } from "../../../lib/route.js";
import { useHearing } from "../listen_bar.js";
import { isOfFiles, withAdded } from "./model.js";
import type { Effect, Grouping, Shown } from "./model.js";
import type { Changed } from "./use_effects.js";

export function useShown() {
  const [shown, setShown] = useState<Shown>({ text: "", who: null, state: null });
  const [by, setBy] = usePref<Grouping>("effects.by", "character", { valid: (value) => value === "character" || value === "action" });
  return { shown, by, setBy, change: (next: Partial<Shown>): void => setShown((now: Shown) => ({ ...now, ...next })) };
}

export function useOpened() {
  const sound = useHashParam("sound");
  // The character whose sounds in the catalog led here.
  const from = useHashParam("back");
  const [writing, setWriting] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Effect[] | null>(null);
  return { sound, from, writing, setWriting, removing, setRemoving, ...useHearing(), showSound: (id: string): void => setHashParams({ sound: id }) };
}
export type Opened = ReturnType<typeof useOpened>;

// Words typed for the ticked sounds that have none, and what is added to every one's.
type Given = { words: Record<string, string>; added: string };
const NOTHING: Given = { words: {}, added: "" };

export function useGiven() {
  const [given, setGiven] = useState<Given>(NOTHING);
  const wordsFor = (effect: Effect): string => given.words[effect.id] ?? (effect.description || (isOfFiles(effect) ? "" : effect.draft));
  return {
    added: given.added, wordsFor,
    setWords: (id: string, text: string): void => setGiven((now: Given) => ({ ...now, words: { ...now.words, [id]: text } })),
    setAdded: (added: string): void => setGiven((now: Given) => ({ ...now, added })),
    clear: (): void => setGiven(NOTHING),
    // What making them writes first: each whose words are not what it has.
    changesOf: (effects: Effect[]): Changed[] => effects.map((effect) => ({ effect, change: { description: withAdded(wordsFor(effect).trim() || effect.draft, given.added) } }))
      .filter(({ effect, change }) => change.description !== effect.description),
  };
}
export type GivenState = ReturnType<typeof useGiven>;
