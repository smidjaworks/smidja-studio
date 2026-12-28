// A character's voice in words, and the take it is heard by: said by the sound place
// (panels/sound/voices/) and in the catalog, beside the character it belongs to. Pure.

import { t } from "../lib/i18n.js";

export type VoicesAnswer = Schema<"VoicesPlace">;
export type CastRow = Schema<"CastRow">;
export type Voice = Schema<"Voice">;

const LANGUAGE_WORDS: Record<string, () => string> = {
  english: () => t("English"), japanese: () => t("Japanese"), chinese: () => t("Chinese"), korean: () => t("Korean"),
};
export const languageWord = (language: string): string => LANGUAGE_WORDS[language]?.() ?? language;

export const speakerName = (id: string): string => id.replace(/_/g, " ");

// A voice in a few words: what it was described as, or whose built-in one it is.
export const voiceWords = (voice: Voice): string => (voice.speaker ? t("{name}, a built-in speaker", { name: speakerName(voice.speaker) }) : voice.description);

// The take a voice is heard by: its sample, English first; a speaker's, one it said for this character.
export function sampleOf(place: Pick<VoicesAnswer, "voices" | "languages">, cast: CastRow): string | null {
  const voice = cast.voice;
  if (!voice) return null;
  if (voice.speaker) return place.voices.find((take) => take.character_id === (cast.follows ?? cast.character_id) && take.spoken_by === "speaker:" + voice.speaker && !take.dropped)?.id ?? null;
  const language = [...place.languages, ...Object.keys(voice.samples)].find((each) => voice.samples[each]);
  return language ? voice.samples[language] : null;
}
