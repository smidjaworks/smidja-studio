// The voices side of the sound place read from its answer (`GET /voices.json`): which lines are shown, in which
// groups, what each state is called and what a take is said to be. Pure.

import { voices } from "../../../lib/api.js";
import { joined } from "../../../lib/format.js";
import { t, tc, tn } from "../../../lib/i18n.js";
import type { CastRow, Voice, VoicesAnswer } from "../../../shared/voice_words.js";
import type { StatTile } from "../../../ui/stat_tiles.js";
import type { Heard } from "../listen_bar.js";

export { languageWord, sampleOf, speakerName, voiceWords } from "../../../shared/voice_words.js";
export type { CastRow, Voice };
export type Place = VoicesAnswer;
export type Line = Schema<"VoicedLine">;
export type Take = Schema<"VoiceTake">;
export type Speaker = Schema<"Speaker">;
export type State = Line["state"];
export type Grouping = "character" | "dialog";

// A state's word, its look on a row (`.st`) and its dot on the tiles (`.stat-dot`), in the order
// a line goes through them.
type StateLook = { id: State; words: () => string; row: string; dot: string };
const STATE_LOOKS: StateLook[] = [
  { id: "none", words: () => t("no voice"), row: "missing", dot: "failed" },
  { id: "to_record", words: () => t("to record"), row: "planned", dot: "waiting" },
  { id: "to_pick", words: () => t("to pick"), row: "review", dot: "you" },
  { id: "stale", words: () => t("stale"), row: "stale", dot: "stale" },
  { id: "ready", words: () => t("ready"), row: "done", dot: "done" },
];
export const lookOf = (state: State): StateLook => STATE_LOOKS.find((look) => look.id === state) ?? STATE_LOOKS[0];

export function tilesOf(lines: ReadonlyArray<Line>): StatTile<State>[] {
  return STATE_LOOKS.map(({ id, words, dot }) => ({ id, count: lines.filter((line) => line.state === id).length, label: words(), tone: dot }));
}

export const isOwed = (line: Line): boolean => line.state === "to_record" || line.state === "stale";
// Recorded, in the voice it is said in now.
export const isRecordedLine = (line: Line): boolean => line.state === "ready" || line.state === "to_pick";
export const isNamed = (line: Line): boolean => line.dialog_id === null;

// The lines with a take in use, each to be heard with the first of them.
export const heardIn = (lines: ReadonlyArray<Line>, nameOf: (characterId: string) => string): Heard[] => lines.flatMap((line) => {
  const take = line.takes.find((each) => each.picked && !each.dropped);
  return take ? [{ row: line.id, key: take.id, src: voices.takeUrl(take.id), seconds: take.seconds, words: joined(nameOf(line.character_id), line.words) }] : [];
});

// Why a line cannot be said, or what changed since it was recorded.
const WHY_WORDS: Record<Line["why"][number], () => string> = {
  no_voice: () => t("its character has no voice yet"),
  no_sample: () => t("the voice has not been heard in this language yet"),
  too_long: () => t("too long to be said at once"),
  words: () => t("the words changed since this was recorded"),
  direction: () => t("the direction changed since this was recorded"),
  voice: () => t("the voice changed since this was recorded"),
};
export const whyOf = (line: Line): string => line.why.map((why) => WHY_WORDS[why]()).join(" · ");

// ---- what is shown ---------------------------------------------------------------------

export type Shown = { text: string; who: string | null; state: State | null };

const isFound = (line: Line, text: string): boolean => {
  const said = `${line.name} ${line.dialog} ${line.words} ${line.emotion} ${line.intent}`.toLowerCase();
  return text.toLowerCase().split(/\s+/).every((word) => said.includes(word));
};

export const ofWho = (lines: ReadonlyArray<Line>, who: string | null): Line[] => lines.filter((line) => who === null || line.character_id === who);

export const shownOf = (lines: ReadonlyArray<Line>, { text, who, state }: Shown): Line[] =>
  ofWho(lines, who).filter((line) => (state === null || line.state === state) && isFound(line, text));

export type CastGroup = { cast: CastRow; lines: Line[] };

export const isNarrowed = ({ text, state }: Shown): boolean => !!text || state !== null;

// The characters with a line to show, and while nothing narrows the list, the others too, but for a
// variation that speaks as its base; those with neither a voice nor a line come last.
export function castGroups(place: Place, lines: ReadonlyArray<Line>, shown: Shown): CastGroup[] {
  const { who } = shown;
  const isBare = ({ cast, lines: own }: CastGroup): boolean => !own.length && !cast.voice;
  return place.cast.map((cast) => ({ cast, lines: lines.filter((line) => line.character_id === cast.character_id) }))
    .filter(({ cast, lines: own }) => own.length > 0 || (!isNarrowed(shown) && (who === cast.character_id || (who === null && !cast.follows))))
    .sort((one, other) => Number(isBare(one)) - Number(isBare(other)));
}

export type DialogGroup = { id: string | null; name: string; lines: Line[] };

// The lines by the dialog they are in, in the story's order; those of no dialog last.
export function dialogGroups(lines: ReadonlyArray<Line>): DialogGroup[] {
  const groups = new Map<string | null, DialogGroup>();
  for (const line of lines) {
    const group = groups.get(line.dialog_id) ?? { id: line.dialog_id, name: line.dialog, lines: [] };
    group.lines.push(line);
    groups.set(line.dialog_id, group);
  }
  return [...groups.values()].sort((one, other) => Number(one.id === null) - Number(other.id === null));
}

// A line here is one somebody says, where elsewhere it is a row of text.
export const linesText = (count: number): string => (count === 1 ? tc("voices", "{n} line", { n: count }) : tc("voices", "{n} lines", { n: count }));

// "7 lines · 2 to record", what of them is not ready; "3 lines wait" with nobody to say them.
export function owedText(lines: ReadonlyArray<Line>): string {
  const count = (state: State): number => lines.filter((line) => line.state === state).length;
  if (lines.length > 0 && count("none") === lines.length) return tn(lines.length, "{n} line waits", "{n} lines wait");
  return joined(linesText(lines.length), count("to_record") && t("{n} to record", { n: count("to_record") }),
    count("stale") && t("{n} stale", { n: count("stale") }), count("to_pick") && t("{n} to pick", { n: count("to_pick") }));
}

// ---- a take ----------------------------------------------------------------------------

export const directionWords = ({ emotion, intent }: Pick<Take, "emotion" | "intent">): string => joined(emotion, intent);

// How a take was recorded, where it differs from how the line is said now.
export function recordedAs(take: Take, line: Line): string {
  const how = directionWords(take);
  if (how === directionWords(line)) return how || t("as the voice is");
  return how ? t("recorded as {how}", { how }) : t("recorded with no direction");
}

// Under this much likeness a take sounds like somebody else, and over this share of wrong words it
// says something else (measured with smidja-voice; its README has the figures).
const LEAST_LIKENESS = 0.5;
const MOST_WRONG = 0.2;

export type TakeCheck = { isGood: boolean; words: string; title: string };

// What the voice server found in a take; null while it has not listened to it.
export function checkOf({ checks }: Take): TakeCheck | null {
  const { likeness, words_wrong: wrong, heard } = checks;
  if (likeness === undefined && wrong === undefined) return null;
  if (wrong !== undefined && wrong > MOST_WRONG) return { isGood: false, words: t("says “{heard}”", { heard: heard || "…" }), title: t("other words were heard than it was asked to say") };
  if (likeness !== undefined && likeness < LEAST_LIKENESS) return { isGood: false, words: t("sounds like somebody else"), title: t("far from the voice's own sample; a loud take drifts the most") };
  return { isGood: true, words: tc("voices", "checked"), title: t("says the words and sounds like the voice") };
}

// ---- writing lines ---------------------------------------------------------------------

export const MOST_NAME = 48;
export const MOST_WORDS = 1000;
export const MOST_EMOTION = 60;
export const MOST_INTENT = 160;

export type Typed = { name: string; words: string; emotion: string; intent: string };

const LINE = /^\s*([^():]*?)\s*(?:\((.*?)\))?\s*:\s*(.*)$/s;

// A line as it is typed, `name (emotion, intent): words`, as the story writes its own; null with no
// name or no words.
export function typedLine(text: string): Typed | null {
  const [, name = "", how = "", words = ""] = LINE.exec(text) ?? [];
  const at = how.indexOf(",");
  const [emotion, intent] = at < 0 ? [how, ""] : [how.slice(0, at), how.slice(at + 1)];
  return name && words.trim() ? { name, words: words.trim(), emotion: emotion.trim(), intent: intent.trim() } : null;
}

// Why a line cannot be added as it was typed; null when it can.
export function refusalOf({ name, words, emotion, intent }: Typed): string | null {
  if (name.length > MOST_NAME) return t("the name is too long");
  if (words.length > MOST_WORDS) return t("too long to be said at once");
  if (emotion.length > MOST_EMOTION || intent.length > MOST_INTENT) return t("the direction is too long");
  return /[()]/.test(emotion + intent) ? t("a bracket in the direction") : null;
}

// The emotions offered while one is typed; any words will do. English in every language of the page:
// they are what the voice model reads.
export const EMOTIONS: string[] = [
  "angry", "furious", "annoyed", "in pain", "afraid", "whispering", "grieving", "tired",
  "relieved", "hopeful", "delighted", "sly", "dry", "steady",
];
