// What the story place's parts share: the server's shapes under short names, the words a quest's
// kind and a step's staging are said in, where *make…* goes for something owed, and a
// character's portrait as a small picture.

import { t } from "../../lib/i18n.js";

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
export type Owed = Schema<"Owed">;
// Someone in a step or on a line: a character of the catalog, with its portrait when it has one.
type Portrayed = { portrait?: Schema<"Link"> | null };

const KIND_WORDS: Record<string, () => string> = { main: () => t("main"), side: () => t("side"), barks: () => t("barks") };
const STAGING_WORDS: Record<string, () => string> = { overlay: () => t("overlay"), in_world: () => t("in the world"), bark: () => t("bark") };

// A quest's kind, and a step's staging, in the page's words (the raw value when it has none).
export const kindWords = (kind: string): string => (KIND_WORDS[kind] ? KIND_WORDS[kind]() : kind);
export const stagingWords = (staging: string): string => (STAGING_WORDS[staging] ? STAGING_WORDS[staging]() : staging);

// Where *make…* goes for an owed thing: a background is made in levels (an area that is not there
// yet too), a portrait or a character in the catalog; a flag or a dialog is only named.
export function makeOwed(item: Owed): void {
  if (item.kind === "background") location.hash = `#/levels?level=${encodeURIComponent(item.id)}`;
  else if (item.kind === "area") location.hash = "#/levels";
  else if (item.kind === "portrait" || item.kind === "character") location.hash = "#/catalog";
}

// A character's portrait as a small picture, when it is a library image ("" when it has none).
export const portraitUrl = (who: Portrayed | null): string =>
  (who && who.portrait && who.portrait.ok && who.portrait.kind === "library" ? `/library/image/${who.portrait.ref}?w=64` : "");
