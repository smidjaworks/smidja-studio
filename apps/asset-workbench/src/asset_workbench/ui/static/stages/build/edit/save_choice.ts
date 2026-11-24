// What a save makes (TODO canvas 2026-11-24, 3A): the set's next version, v<n> staying to go back to
// (the default), or the next version *replacing* the current, which the server then forgets unless
// something keeps it (versions.py `replace`; ADR 0004, amended 2026-11-24). Chosen in the "…" beside
// every save of the edit page (the foot's and the takes', new_set_menu.tsx), for this page only, or
// remembered for the set (`remember for <set>`, pref `edit.save.how`, a choice per set).

import { createContext } from "../../../vendor/preact.module.js";
import { useContext, useState } from "../../../vendor/hooks.module.js";
import { pref, setPref } from "../../../lib/prefs.js";

export type SaveHow = "version" | "replace";
type Remembered = Record<string, SaveHow>;

const PREF = "edit.save.how";
const isHow = (value: unknown): value is SaveHow => value === "version" || value === "replace";
const rememberedNow = (): Remembered => pref<Remembered>(PREF, {}, (value) => !!value && typeof value === "object");

// The open set as a host that keeps versions says it: its name, the current and the next number.
export type SetVersionNumbers = { set: string; current: number; next: number };

export type SaveChoice = SetVersionNumbers & {
  how: SaveHow;
  remember: boolean;
  choose: (how: SaveHow) => void;
  toggleRemember: () => void;
};

// The remembered choices without the one for `set`.
function without(kept: Remembered, set: string): Remembered {
  return Object.fromEntries(Object.entries(kept).filter(([name]) => name !== set));
}

// The choice for the open set; null for a host that keeps no versions (a picture's own edit page).
// Not remembered, each page starts on a new version: the page is made again after every save.
export function useSaveChoice(numbers: SetVersionNumbers | null | undefined): SaveChoice | null {
  const [kept, setKept] = useState<Remembered>(rememberedNow);
  const [chosen, setChosen] = useState<SaveHow>("version");
  if (!numbers) return null;
  const remembered = kept[numbers.set];
  const isRemembered = isHow(remembered);
  const how = isRemembered ? remembered : chosen;
  const keep = (next: Remembered) => { setKept(next); setPref(PREF, next); };
  const choose = (next: SaveHow) => {
    setChosen(next);
    if (isRemembered) keep({ ...kept, [numbers.set]: next });
  };
  const toggleRemember = () => {
    setChosen(how);
    keep(isRemembered ? without(kept, numbers.set) : { ...kept, [numbers.set]: how });
  };
  return { ...numbers, how, remember: isRemembered, choose, toggleRemember };
}

// Whether a save made now replaces the current version.
export const replacesNow = (choice: SaveChoice | null): boolean => !!choice && choice.how === "replace";

const SaveChoiceContext = createContext<SaveChoice | null>(null);
// The edit page provides its choice once; every "…" beside a save reads it.
export const SaveChoiceProvider = SaveChoiceContext.Provider;
export const useSaveChoiceHere = (): SaveChoice | null => useContext(SaveChoiceContext);
