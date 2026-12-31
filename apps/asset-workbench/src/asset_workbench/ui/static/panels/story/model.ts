// What the story place's parts share: the server's shapes under short names, the words a quest's
// kind and a step's staging are said in, where *make…* goes for something owed, and a
// character's portrait as a small picture.

import { t } from "../../lib/i18n.js";
import type { Portrayed } from "../../shared/story_rows.js";

export { kindWords, portraitUrl } from "../../shared/story_rows.js";

export type Overview = Schema<"StoryOverview">;
export type OverviewAct = Overview["acts"][number];
export type QuestCardData = Schema<"QuestCard">;
export type Character = Overview["characters"][number];
export type QuestView = Schema<"QuestView">;
// The step as the card reads it: its people named (the schema joins them onto the ids it saves).
export type StepView = Omit<Schema<"QuestStepView">, "who"> & { who: (Schema<"NamedRef"> & Portrayed)[] };
export type StoryMapData = Schema<"StoryMap">;
export type DialogView = Schema<"DialogView">;
export type DialogLine = Schema<"DialogLineView">;
export type FlowNode = Schema<"FlowNode">;
export type FlowEdge = Schema<"FlowEdge">;
type Owed = Schema<"Owed">;

// How long the name of an act, a quest or a dialog may be.
export const NAME_MAX = 120;

const STAGING_WORDS: Record<string, () => string> = { overlay: () => t("overlay"), in_world: () => t("in the world"), bark: () => t("bark") };

// A quest's kind, and a step's staging, in the page's words (the raw value when it has none).
export const stagingWords = (staging: string): string => (STAGING_WORDS[staging] ? STAGING_WORDS[staging]() : staging);

// How a character and an area (null: a new one) are opened in the catalog: the shell's ways, handed
// over by the place (story.tsx).
export type CatalogWays = { onOpenCharacter: (id: string) => void; onOpenArea: (id: string | null) => void };
let ways: CatalogWays | null = null;
export const setCatalogWays = (opened: CatalogWays | null): void => { ways = opened; };

// Where *make…* goes for an owed thing, all of it in the catalog: a background to its area, an area
// that is not there yet to the form of a new one, a portrait to the character that lacks it, a
// character the catalog lacks to its characters; a flag or a dialog is only named.
export function makeOwed(item: Owed): void {
  if (item.kind === "background") ways?.onOpenArea(item.id);
  else if (item.kind === "area") ways?.onOpenArea(null);
  else if (item.kind === "portrait") ways?.onOpenCharacter(item.id);
  else if (item.kind === "character") location.hash = "#/catalog/characters";
}
