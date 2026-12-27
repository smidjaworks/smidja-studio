// What the casting dialog is made of: the voices a character may choose from, what is picked among
// them, and what using it would come to. Pure.

import { t, tn } from "../../lib/i18n.js";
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

// The last thing a built-in speaker said for this character, to be heard again.
export const speakerTake = (place: Place, cast: CastRow, speaker: string): Take | undefined =>
  ofCharacter(place, cast).filter((take) => take.spoken_by === SPEAKER + speaker).at(-1);

// The lines a change of its voice reaches: its own, and those of the variations that follow it.
function linesReached(place: Place, cast: CastRow): Line[] {
  const speaks = new Set(place.cast.filter((each) => each.character_id === cast.character_id || each.follows === cast.character_id).map((each) => each.character_id));
  return place.lines.filter((line) => speaks.has(line.character_id));
}

// What using the picked voice comes to, for the dialog's foot.
export function outcomeOf(place: Place, cast: CastRow, source: Source, picked: Picked | null): string {
  if (!picked) return source === "speaker" ? t("pick a speaker to use it") : t("pick a voice to use it");
  const lines = linesReached(place, cast);
  if (source === "language" || !cast.voice) {
    const waiting = lines.filter((line) => line.state === "none" && !line.why.includes("too_long")).length;
    return waiting ? tn(waiting, "{n} line can be recorded then", "{n} lines can be recorded then") : t("its lines can be recorded once they are written");
  }
  const recorded = lines.filter(isRecordedLine).length;
  return recorded ? tn(recorded, "{n} recorded line goes stale; its takes stay and still play", "{n} recorded lines go stale; their takes stay and still play") : t("no line was recorded in the voice before");
}

export function commitWords(picked: Picked | null, candidates: Candidate[]): string {
  if (!picked) return t("use it");
  if ("speaker" in picked) return t("use {name}", { name: speakerName(picked.speaker) });
  const found = candidates.find(({ take }) => take.id === picked.take);
  return found ? t("use voice {n}", { n: found.n }) : t("use it");
}

// One of its own lines for a speaker to say, long enough to hear a voice in.
const ENOUGH = 20;
export const ownLine = (place: Place, cast: CastRow): Line | undefined =>
  place.lines.find((line) => line.character_id === cast.character_id && line.words.length >= ENOUGH);

// The languages its voice has no sample in; those its lines wait for come first.
export function languagesLeft(place: Place, cast: CastRow): Language[] {
  const { voice } = cast;
  if (!voice || voice.speaker) return [];
  const waits = new Set(linesReached(place, cast).filter((line) => line.why.includes("no_sample")).map((line) => line.language));
  const left = place.languages.filter((language) => !voice.samples[language]) as Language[];
  return left.sort((one, other) => Number(waits.has(other)) - Number(waits.has(one)));
}
