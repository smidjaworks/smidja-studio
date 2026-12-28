// What the casting dialog is made of: the voices a character may choose from, what is picked among
// them, and what using it would come to. Pure.

import { countedDesc } from "../../../lib/collections.js";
import { joined } from "../../../lib/format.js";
import { t, tn } from "../../../lib/i18n.js";
import { isRecordedLine, speakerName } from "./model.js";
import type { CastRow, Line, Place, Take } from "./model.js";

// Where a voice comes from: words, a built-in speaker, or the one it has, heard in another language.
export type Source = "describe" | "speaker" | "language";
export type Picked = { take: string } | { speaker: string };
export type Candidate = { take: Take; n: number };
export type Language = "english" | "japanese" | "chinese";

export const SPEAKER = "speaker:";

const ofCharacter = (place: Place, cast: CastRow): Take[] => place.voices.filter((take) => take.character_id === cast.character_id && !take.dropped);

// The voices made for it from a description, the newest first, each numbered as it was made; the
// one it speaks with is not among them.
export function describedVoices(place: Place, cast: CastRow): Candidate[] {
  const used = new Set(Object.values(cast.voice?.samples ?? {}));
  return ofCharacter(place, cast).filter((take) => take.spoken_by === "").map((take, at) => ({ take, n: at + 1 }))
    .filter(({ take }) => !used.has(take.id)).reverse();
}

// The voice it has, heard in a language it had no sample in: the newest first.
export function languageVoices(place: Place, cast: CastRow, language: Language): Candidate[] {
  const { voice } = cast;
  if (!voice) return [];
  return ofCharacter(place, cast).filter((take) => take.voice_id === voice.id && take.language === language).map((take, at) => ({ take, n: at + 1 }))
    .filter(({ take }) => take.id !== voice.samples[language]).reverse();
}

// What was asked to be said, in one line as the server keeps it.
const inOneLine = (words: string): string => words.trim().split(/\s+/).join(" ");

// The last thing a built-in speaker said for this character in `language`, to be heard again: the
// words typed, or with none typed whatever it said.
export const speakerTake = (place: Place, cast: CastRow, speaker: string, { language, words }: { language: Language; words: string }): Take | undefined =>
  ofCharacter(place, cast).filter((take) => take.spoken_by === SPEAKER + speaker && take.language === language && (!words.trim() || inOneLine(take.words) === inOneLine(words))).at(-1);

// The lines a change reaches: a voice of its own, those of the character and of the variations that
// follow it; its voice in another language, everybody's who speaks with that voice.
function linesReached(place: Place, cast: CastRow, source: Source): Line[] {
  const owner = source === "language" ? cast.follows ?? cast.character_id : cast.character_id;
  const speaks = new Set(place.cast.filter((each) => each.character_id === owner || each.follows === owner).map((each) => each.character_id));
  return place.lines.filter((line) => speaks.has(line.character_id));
}

// The language the picked one is heard in; null for a built-in speaker, who speaks them all.
const languageOf = (place: Place, picked: Picked): string | null => ("take" in picked ? place.voices.find((take) => take.id === picked.take)?.language ?? null : null);

// How many recorded lines go stale with a new voice: those of its language, none when it is the
// same speaker (a variation given the one it borrowed).
function staleText(cast: CastRow, picked: Picked, spoken: ReadonlyArray<Line>): string {
  const isSame = "speaker" in picked && picked.speaker === cast.voice?.speaker;
  const recorded = isSame ? 0 : spoken.filter(isRecordedLine).length;
  return recorded ? tn(recorded, "{n} recorded line goes stale; its takes stay and still play", "{n} recorded lines go stale; their takes stay and still play") : t("no recorded line goes stale");
}

// What using the picked voice comes to, for the dialog's foot. A made voice speaks the language it
// was heard in; lines in another wait until it is heard in that one too.
export function outcomeOf(place: Place, cast: CastRow, source: Source, picked: Picked | null): string {
  if (!picked) return source === "speaker" ? t("pick a speaker to use it") : t("pick a voice to use it");
  const language = languageOf(place, picked);
  const lines = linesReached(place, cast, source).filter((line) => !line.why.includes("too_long"));
  const spoken = lines.filter((line) => language === null || line.language === language);
  const others = source === "language" ? 0 : lines.length - spoken.length;
  const wait = others > 0 && tn(others, "{n} line waits until it is heard in its language", "{n} lines wait until it is heard in their language");
  if (source !== "language" && cast.voice) return joined(staleText(cast, picked, spoken), wait);
  const ready = spoken.filter((line) => line.state === "none").length;
  return joined(ready > 0 && tn(ready, "{n} line can be recorded then", "{n} lines can be recorded then"), wait) || t("its lines can be recorded once they are written");
}

export function commitWords(picked: Picked | null, candidates: Candidate[]): string {
  if (!picked) return t("use it");
  if ("speaker" in picked) return t("use {name}", { name: speakerName(picked.speaker) });
  const found = candidates.find(({ take }) => take.id === picked.take);
  return found ? t("use voice {n}", { n: found.n }) : t("use it");
}

// One of its own lines in `language` for a speaker to say, long enough to hear a voice in: a
// Japanese or Chinese letter says more than an English one.
const ENOUGH: Record<Language, number> = { english: 20, japanese: 8, chinese: 6 };
export const ownLine = (place: Place, cast: CastRow, language: Language): Line | undefined =>
  place.lines.find((line) => line.character_id === cast.character_id && line.language === language && line.words.length >= ENOUGH[language]);

// The language most of the lines it would say are in; English with none written.
export function mostSpoken(place: Place, cast: CastRow): Language {
  const [most] = countedDesc(linesReached(place, cast, "describe").map((line) => line.language));
  return (most?.[0] ?? "english") as Language;
}

// The languages its voice has no sample in; those its lines wait for come first.
export function languagesLeft(place: Place, cast: CastRow): Language[] {
  const { voice } = cast;
  if (!voice || voice.speaker) return [];
  const waits = new Set(linesReached(place, cast, "language").filter((line) => line.why.includes("no_sample")).map((line) => line.language));
  const left = place.languages.filter((language) => !voice.samples[language]) as Language[];
  return left.sort((one, other) => Number(waits.has(other)) - Number(waits.has(one)));
}
