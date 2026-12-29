// What the game export's dialog is asked with: its choices as remembered (`export.game`), the body the
// server plans and writes from, and which sheets, which ticks.

import { ID_PATTERN, VARIATION_IDS } from "../export_options.js";
import { tw, w } from "../../lib/i18n.js";

export type Plan = Answer<"planGameExport">;
export type SheetRow = Plan["rows"][number];
export type SoundsPlan = NonNullable<Plan["sounds"]>;
export type SoundRow = SoundsPlan["rows"][number];
export type Body = BodyOf<"planGameExport">;
// What is remembered of the dialog; an old one may still hold a `replace`, which is not sent.
export type Options = Pick<Body, "engine" | "folder" | "pattern" | "which" | "frame_data" | "manifest" | "hold_drift" | "variations" | "write_followed" | "sounds">
  & { replace?: boolean };
// The rows the user ticked or unticked against the plan, by `keyOf`.
export type Ticks = Record<string, boolean>;
export type Conflicts = "keep" | "replace";

type Choice = [string, string];
// The engines the server writes sheets for (their names are proper names), then plain: no
// engine's file. Godot and plain until the list is read, so a remembered choice still shows.
export const PLAIN: Choice = ["plain", w("plain")];
export const FIRST_ENGINES: Choice[] = [["godot", "Godot"], PLAIN];
export const WHICH: Choice[] = [["approved", w("approved")], ["review", w("+ to review")], ["all", w("all")]];
const VARIATION_WORDS: Record<(typeof VARIATION_IDS)[number], string> = { each: w("each its own folder"), base_only: w("the base only") };
export const VARIATIONS: Choice[] = VARIATION_IDS.map((id) => [id, VARIATION_WORDS[id]]);
// A list's choices with their words in the page's language.
export const inWords = (list: Choice[]): Segment[] => list.map(([id, label]) => [id, tw(label)]);

export const DEFAULTS: Options = {
  engine: "godot", folder: "", pattern: ID_PATTERN, which: "approved",
  frame_data: true, manifest: true, hold_drift: true, variations: "each", write_followed: false, sounds: true,
};

// A stored value read field by field; one a game kept with less (the Godot tab's switch alone) is
// filled from the defaults.
export function isKept(value: unknown): boolean {
  if (!value || typeof value !== "object") return false;
  const { engine, which } = value as Partial<Options>;
  return (engine === undefined || typeof engine === "string") && (which === undefined || WHICH.some(([id]) => id === which));
}

// The body without a remembered `replace`: the server's default stands, and the conflict choice says it.
export function bodyOf(options: Options): Body {
  const { replace: _replace, ...kept } = options;
  return { ...kept, folder: options.folder.trim(), pattern: options.pattern.trim() } as Body; // replace is left to the server's default
}

// A row's name among the ticks: a sheet's animation, a sound's path in the game.
export const keyOf = (row: SheetRow | SoundRow): string => ("animation_id" in row ? row.animation_id : row.id);
