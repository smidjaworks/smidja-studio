// The background a render is asked for, as the page holds it: `none`, a colour by name or
// `#rrggbb` (the server's backdrops.py). It is an argument of the render, never words in the
// prompt box: the server adds the words as the prompt is sent, and none to a prompt that names a
// background itself (features/make/backdrop.py asks the same of it as `namesBackdrop`).
//
// What holds, first to last: the background the prompt names, the one chosen here, the one the
// kind of work starts from (recolour, remove and fix hands keep the picture's), the setting
// (settings › ComfyUI, *background colour for sprites*). A choice is for these renders only.

import { useState } from "../vendor/hooks.module.js";
import { t, w, tw } from "../lib/i18n.js";
import { useBackdropDefault } from "../state/backdrop_default.js";

export const NO_BACKDROP = "none";
// The key colours by name, as the server has them; the names are the page's words too.
const NAMED: Record<string, { hex: string; label: string }> = {
  magenta: { hex: "#ff00ff", label: w("magenta") },
  green: { hex: "#00ff00", label: w("green") },
  white: { hex: "#ffffff", label: w("white") },
};
export const NAMED_BACKDROPS = Object.keys(NAMED);

// The edit presets that change a part of the picture: its background stays unless one is chosen.
const KEEPS_BACKGROUND: ReadonlySet<string> = new Set(["edit.recolour", "edit.remove", "edit.fix_hands"]);

/** The colour itself; null when nothing is asked. */
export const backdropHex = (value: string): string | null => (value === NO_BACKDROP ? null : NAMED[value]?.hex ?? value);

/** A colour's name, or its hex when it has none. */
export const backdropName = (value: string): string => (NAMED[value] ? tw(NAMED[value].label) : value);

/** Whether a prompt says what is behind its subject, so nothing is added to it. */
export const namesBackdrop = (prompt: string): boolean => /\b(background|backdrop)s?\b/i.test(prompt);

/** What a folded bar says of it: "on magenta", or nothing asked. */
export const backdropSummary = (value: string): string =>
  (value === NO_BACKDROP ? t("background kept") : t("on {colour}", { colour: backdropName(value) }));

// `value` is what is sent; `setting` the default, which the list marks.
export type BackdropChoice = { value: string; setting: string; choose: (value: string) => void; follow: (preset: string) => void };

/** One maker's background: the setting's until one is chosen. `keeps`: the maker starts from
 * keeping the picture's own. `follow` hears the preset an instruction starts from. */
export function useBackdrop(keeps = false): BackdropChoice {
  const setting = useBackdropDefault();
  const [chosen, setChosen] = useState<string | null>(null);
  const [isKept, setKept] = useState(keeps);
  return {
    value: chosen ?? (isKept ? NO_BACKDROP : setting), setting,
    choose: setChosen,
    follow: (preset) => setKept(keeps || KEEPS_BACKGROUND.has(preset)),
  };
}
