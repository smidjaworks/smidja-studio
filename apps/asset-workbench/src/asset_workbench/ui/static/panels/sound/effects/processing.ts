// What is done to a sound once it is made (`Sound.processing`): how loud it is brought, the silence cut
// off its ends, its end blended into its start, its fades; of one sound, or of several at once. An
// option that is not there was not chosen: the sound is as loud as it was made, and its silence is
// cut off. Pure.

import { joined, trackText } from "../../../lib/format.js";
import { t, tn } from "../../../lib/i18n.js";
import type { Effect, Take } from "./model.js";

export type Processing = Schema<"SoundProcessing">;
export type ProcessingChange = Schema<"SoundProcessingSent">;
export const QUIETEST = -40;
export const LOUDEST = -6;
export const MOST_FADE = 10;
// Where the first step starts while nobody knows how loud a sound is: a good middle.
const MIDDLE = -20;
// This much under what was asked, in dB, a take has stopped short of it.
const SHORT_BY = 1;

type Sounds = ReadonlyArray<Effect>;

const signed = (level: number): string => String(Math.round(level)).replace("-", "\u2212");
export const levelText = (level: number): string => t("{n} dB", { n: signed(level) });

const mean = (levels: number[]): number | null => (levels.length ? levels.reduce((sum, level) => sum + level, 0) / levels.length : null);
const keptOf = ({ takes }: Effect): Take[] => takes.filter((take) => !take.dropped);
// One not measured anew is as it was made.
const nowAt = (take: Take): number | null => take.checks.level_db ?? take.original_level_db;

// How loud a sound's takes were made and are now, about; null while none was measured.
export const madeLevel = (effect: Effect): number | null => mean(keptOf(effect).flatMap((take) => take.original_level_db ?? []));
export const levelNow = (effect: Effect): number | null => mean(keptOf(effect).flatMap((take) => nowAt(take) ?? []));
const levelOfAll = (effects: Sounds): number | null => mean(effects.flatMap((effect) => levelNow(effect) ?? []));

// How loud a take is, when it could not be brought as loud as its sound is asked to be; else null.
export function stopsAt(take: Take, { processing: { level } }: Effect): number | null {
  const now = nowAt(take);
  return level !== undefined && now !== null && now < level - SHORT_BY ? now : null;
}
const stopsOf = (effect: Effect): number[] => keptOf(effect).flatMap((take) => stopsAt(take, effect) ?? []);
export const isShort = (effect: Effect): boolean => stopsOf(effect).length > 0;

// "\u221232 to \u221219", or one of them where they are alike.
function rangeOf(levels: number[]): string | null {
  if (!levels.length) return null;
  const [least, most] = [signed(Math.min(...levels)), signed(Math.max(...levels))];
  return least === most ? least : t("{lo} to {hi}", { lo: least, hi: most });
}

// An option as all of them have it: null where none chose it, undefined where they differ.
export function commonOf<Option extends keyof Processing>(effects: Sounds, option: Option): NonNullable<Processing[Option]> | null | undefined {
  const [first, ...rest] = effects.map(({ processing }) => processing[option] ?? null);
  return rest.every((each) => each === first) ? first : undefined;
}

// What the empty *how loud* says: how loud they are as they are.
export function loudGiven(effects: Sounds): string {
  if (commonOf(effects, "level") === undefined) return t("{levels} now", { levels: rangeOf(effects.flatMap((effect) => levelNow(effect) ?? [])) ?? t("differ") });
  const made = rangeOf(effects.flatMap((effect) => madeLevel(effect) ?? []));
  return made === null ? t("as made") : t("{levels} as made", { levels: made });
}

// Where the first step of the empty field starts: at what it says.
export const stepsFrom = (effects: Sounds): number => Math.round(levelOfAll(effects) ?? MIDDLE);

// Under it once it is set: that takes stop short of it, or how loud they were made.
export function loudNote(effects: Sounds): string {
  const [only] = effects;
  const stops = effects.length === 1 ? stopsOf(only) : [];
  if (stops.length) {
    const level = levelText(mean(stops) ?? 0);
    return stops.length === keptOf(only).length ? t("These stop at about {level}: any louder and they would distort.", { level }) : t("Some stop at about {level}: any louder and they would distort.", { level });
  }
  const made = rangeOf(effects.flatMap((effect) => madeLevel(effect) ?? []));
  return made === null ? "" : t("made at about {n} dB", { n: made });
}

const isCut = ({ processing }: Effect): boolean => processing.trim !== false;
const isLooped = ({ processing }: Effect): boolean => processing.loop === true;
export const areCut = (effects: Sounds): boolean => effects.every(isCut);
export const areLooped = (effects: Sounds): boolean => effects.every(isLooped);

// What *more* holds, on its folded line: "loops, silence cut off".
function restOf(effect: Effect): string {
  const { fade_in: fadeIn, fade_out: fadeOut } = effect.processing;
  const isFaded = !isLooped(effect);
  return [isLooped(effect) && t("loops"), isFaded && !!fadeIn && t("fades in {time}", { time: fadeText(fadeIn) }), isFaded && !!fadeOut && t("fades out {time}", { time: fadeText(fadeOut) }),
    isCut(effect) ? t("silence cut off") : t("silence kept")].filter(Boolean).join(", ");
}
const fadeText = (seconds: number): string => t("{n} s", { n: Number(seconds.toFixed(2)) });
export function restText(effects: Sounds): string {
  const said = new Set(effects.map(restOf));
  return said.size > 1 ? t("not the same in all") : [...said].join("");
}
export const isRestSet = (effects: Sounds): boolean => effects.some((effect) => isLooped(effect) || !isCut(effect) || !!effect.processing.fade_in || !!effect.processing.fade_out);

// The sounds with how loud each is, the loudest first and those nobody measured last.
export type Loudness = { id: string; words: string; level: string };
export function loudnessOf(effects: Sounds): Loudness[] {
  return effects.map((effect) => ({ effect, level: levelNow(effect) }))
    .sort((one, other) => (other.level ?? -Infinity) - (one.level ?? -Infinity) || 0)
    .map(({ effect, level }) => ({ id: effect.id, words: joined(effect.who, effect.name, isShort(effect) && t("as loud as it gets")), level: level === null ? t("no take yet") : levelText(level) }));
}

// ---- several changed at once -----------------------------------------------------------

const isLevel = (change: ProcessingChange): boolean => change.level !== undefined;
export const changingText = (count: number, change: ProcessingChange): string => (isLevel(change)
  ? tn(count, "Changing how loud {n} sound is", "Changing how loud {n} sounds are") : tn(count, "Changing {n} sound", "Changing {n} sounds"));

// `count` sounds had takes made anew; with none, there was nothing to redo yet.
export function redoneText(count: number, { level }: ProcessingChange): string {
  if (!count) return t("Kept for the takes you make next");
  if (typeof level === "number") return tn(count, "{n} sound redone at {level}", "{n} sounds redone at {level}", { level: levelText(level) });
  return level === null ? tn(count, "{n} sound redone, as loud as it was made", "{n} sounds redone, as loud as they were made") : tn(count, "{n} sound redone", "{n} sounds redone");
}
