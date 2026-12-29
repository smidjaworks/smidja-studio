// The effects side of the sound place read from its answer (`GET /sound-effects.json`): the sounds
// nobody says and what characters do that no sound is written for, one *effect* each; which are shown,
// in which groups, and what each state is called. Pure.

import { soundEffects, library } from "../../../lib/api.js";
import { joined } from "../../../lib/format.js";
import { t, tc, tn } from "../../../lib/i18n.js";
import { actionKey } from "../../../lib/sound_sides.js";
import type { StatTile } from "../../../ui/stat_tiles.js";
import type { Heard } from "../listen_bar.js";

export type EffectsAnswer = Answer<"getSounds">;
export type Take = Schema<"SoundTake">;
export type Track = Schema<"SoundTrack">;
export type Person = Schema<"SoundCharacter">;
type Why = Schema<"SoundWhy">;
export type State = "none" | Schema<"SoundState">;
export type Grouping = "character" | "action";

export type Effect = {
  // The sound's own, or the action's key while nothing is written for it.
  id: string;
  sound_id: string | null;
  character_id: string | null;
  // Whose it is, or empty for a sound outside a character.
  who: string;
  anim_type_id: string | null;
  // The animation's, or what the game calls it by.
  name: string;
  // What is heard; empty while nothing is written, when `draft` is what it would start from.
  description: string;
  draft: string;
  seconds: number;
  plays_seconds: number | null;
  state: State;
  why: Why[];
  takes: Take[];
  tracks: Track[];
  // What is done to it once it is made (./processing.ts).
  processing: Schema<"SoundProcessing">;
};

export function effectsOf({ sounds, actions, characters }: EffectsAnswer): Effect[] {
  const nameOf = new Map(characters.map((person) => [person.character_id, person.name]));
  const written = sounds.map((sound): Effect => ({ ...sound, sound_id: sound.id, who: sound.character ?? "", name: sound.animation ?? sound.name, draft: sound.description }));
  const unwritten = actions.map(({ description, ...action }): Effect => ({
    ...action, id: actionKey(action.character_id, action.anim_type_id, action.name), sound_id: null, who: nameOf.get(action.character_id) ?? "",
    description: "", draft: description, state: action.tracks.length ? "ready" : "none", why: [], takes: [], processing: {},
  }));
  return [...written, ...unwritten];
}

// The effect an address names, by its sound or by the action it is for.
export const effectAt = (effects: ReadonlyArray<Effect>, named: string | null): Effect | undefined =>
  effects.find((effect) => effect.id === named) ?? effects.find(({ character_id: who, anim_type_id: type, name }) => who !== null && actionKey(who, type, name) === named);

// The effects, with one more when the address names a sound of a character's own that is not there yet
// (one named in the catalog, to be made here).
export function withNamed(effects: Effect[], people: ReadonlyArray<Person>, named: string | null): Effect[] {
  const [, who, name] = /^([^:]+):~(.+)$/s.exec(named ?? "") ?? [];
  const person = people.find((each) => each.character_id === who);
  if (!person || !name || effectAt(effects, named)) return effects;
  return [...effects, { id: actionKey(who, null, name), sound_id: null, character_id: who, who: person.name, anim_type_id: null, name, description: "", draft: "",
    seconds: 1, plays_seconds: null, state: "none", why: [], takes: [], tracks: [], processing: {} }];
}

type StateLook = { id: State; words: () => string; row: string; dot: string };
const STATE_LOOKS: StateLook[] = [
  { id: "none", words: () => t("no sound"), row: "missing", dot: "failed" },
  { id: "to_make", words: () => t("to make"), row: "planned", dot: "waiting" },
  { id: "to_pick", words: () => t("to pick"), row: "review", dot: "you" },
  { id: "stale", words: () => t("stale"), row: "stale", dot: "stale" },
  { id: "ready", words: () => t("ready"), row: "done", dot: "done" },
];
export const lookOf = (state: State): StateLook => STATE_LOOKS.find((look) => look.id === state) ?? STATE_LOOKS[0];

export const tilesOf = (effects: ReadonlyArray<Effect>): StatTile<State>[] =>
  STATE_LOOKS.map(({ id, words, dot }) => ({ id, count: effects.filter((effect) => effect.state === id).length, label: words(), tone: dot }));

export const isOwed = ({ state }: Effect): boolean => state === "to_make" || state === "stale";
// Chosen from files, with nothing written to make one from.
export const isOfFiles = (effect: Effect): boolean => !effect.sound_id && effect.tracks.length > 0;

const WHY_WORDS: Record<Why, () => string> = {
  description: () => t("what is heard changed since this was made"),
  seconds: () => t("how long it is changed since this was made"),
};
export const whyOf = ({ why }: Effect): string => why.map((each) => WHY_WORDS[each]()).join(" · ");

export const secondsText = (seconds: number): string => t("{n} s", { n: Number(seconds.toFixed(1)) });

// Under a sound's name: how long it was asked to be and that it loops, how long its animation plays, or its files.
export function lengthText({ sound_id: written, seconds, plays_seconds: plays, tracks, processing }: Effect): string {
  const time = secondsText(seconds);
  if (written) return processing.loop ? t("asked for {time}, loops", { time }) : t("asked for {time}", { time });
  if (tracks.length) return tn(tracks.length, "{n} file", "{n} files");
  return plays === null ? t("called by the game") : t("plays for {time}", { time: secondsText(plays) });
}

// ---- what is shown ---------------------------------------------------------------------

// `who` is a character, NOBODY for the sounds outside one, or null for everything.
export const NOBODY = "nobody";
export type Shown = { text: string; who: string | null; state: State | null };

const isFound = (effect: Effect, text: string): boolean => {
  const said = `${effect.name} ${effect.who} ${effect.description}`.toLowerCase();
  return text.toLowerCase().split(/\s+/).every((word) => said.includes(word));
};
export const ofWho = (effects: ReadonlyArray<Effect>, who: string | null): Effect[] => effects.filter((effect) => who === null || (effect.character_id ?? NOBODY) === who);
export const shownOf = (effects: ReadonlyArray<Effect>, { text, who, state }: Shown): Effect[] =>
  ofWho(effects, who).filter((effect) => (state === null || effect.state === state) && isFound(effect, text));
export const isNarrowed = ({ text, state }: Shown): boolean => !!text || state !== null;

// A group of sounds: somebody's, those outside a character (`person` null), or one action's.
export type EffectGroup = { id: string; name: string; person: Person | null; effects: Effect[] };

const nobodys = (effects: ReadonlyArray<Effect>): EffectGroup => ({ id: NOBODY, name: t("outside a character"), person: null, effects: effects.filter((effect) => effect.character_id === null) });

// The characters with something to show, the sounds outside one last; `writingFor` is there whatever
// the list is narrowed to, first.
export function personGroups(people: ReadonlyArray<Person>, effects: ReadonlyArray<Effect>, writingFor: string | null): EffectGroup[] {
  const groups = people.map((person): EffectGroup => ({ id: person.character_id, name: person.name, person, effects: effects.filter((effect) => effect.character_id === person.character_id) }));
  return [...groups, nobodys(effects)].filter((group) => group.effects.length > 0 || group.id === writingFor)
    .sort((one, other) => Number(other.id === writingFor) - Number(one.id === writingFor));
}

// The sounds by what is done, whoever does it: an animation, or a name characters' sounds share.
export function actionGroups(effects: ReadonlyArray<Effect>): EffectGroup[] {
  const groups = new Map<string, EffectGroup>();
  for (const effect of effects.filter((each) => each.character_id !== null)) {
    const id = effect.anim_type_id ?? "~" + effect.name.toLowerCase();
    const group = groups.get(id) ?? { id, name: effect.name, person: null, effects: [] };
    group.effects.push(effect);
    groups.set(id, group);
  }
  const outside = nobodys(effects);
  return [...groups.values(), ...(outside.effects.length ? [outside] : [])];
}

export const soundsText = (count: number): string => (count === 1 ? tc("effects", "{n} sound", { n: count }) : tc("effects", "{n} sounds", { n: count }));

// "5 sounds · 2 with none · 1 to pick": what of them is not ready.
export function owedText(effects: ReadonlyArray<Effect>): string {
  const count = (state: State): number => effects.filter((effect) => effect.state === state).length;
  return joined(soundsText(effects.length), count("none") && t("{n} with none", { n: count("none") }), count("to_make") && t("{n} to make", { n: count("to_make") }),
    count("stale") && t("{n} stale", { n: count("stale") }), count("to_pick") && t("{n} to pick", { n: count("to_pick") }));
}

// ---- what the game plays ---------------------------------------------------------------

export type Played = { key: string; src: string; seconds: number | null; loops: boolean };

// A take's address, another one once it was done anew: a player keeps what it loaded from one address.
export const srcOf = ({ id, processing }: Take): string => {
  const done = Object.entries(processing).sort(([one], [other]) => (one < other ? -1 : 1)).map(([option, value]) => `${option}=${value}`).join(",");
  return soundEffects.takeUrl(id) + (done && `?as=${encodeURIComponent(done)}`);
};

// What the game plays of a sound: its takes in use, then the files chosen on the same action.
export const playedOf = ({ takes, tracks }: Effect): Played[] => [
  ...takes.filter((take) => take.in_use && !take.dropped).map((take) => ({ key: take.id, src: srcOf(take), seconds: take.seconds, loops: !!take.processing.loop })),
  ...tracks.map((track) => ({ key: track.library_id, src: library.imageUrl(track.library_id), seconds: null, loops: false })),
];

// Every sound with something the game plays, each to be heard with the first of it.
export const heardIn = (effects: ReadonlyArray<Effect>): Heard[] =>
  effects.flatMap((effect) => playedOf(effect).slice(0, 1).map((played) => ({ ...played, key: `${effect.id}:${played.key}`, row: effect.id, words: joined(effect.who, effect.name) })));

// When it is heard: from a frame of its animation, as that starts, or whenever the game calls it.
export function playsAt({ anim_type_id: type, takes, tracks }: Effect): string {
  if (type === null) return t("called by the game");
  const frame = [...takes.filter((take) => take.in_use), ...tracks][0]?.frame ?? null;
  return frame === null ? t("plays as it starts") : t("plays on frame {n}", { n: frame + 1 });
}

// How a take was made, where it differs from what is asked for now.
export function madeAs(take: Take, { description, seconds }: Effect): string {
  if (take.description !== description) return t("made from “{words}”", { words: take.description });
  return take.asked_seconds === seconds ? "" : t("asked for {time}", { time: secondsText(take.asked_seconds) });
}

// ---- writing sounds --------------------------------------------------------------------

export const MOST_NAME = 48;
export const MOST_HEARD = 1000;
export const LEAST_SECONDS = 0.5;
export const MOST_SECONDS = 30;

// `seconds` is left out where none is typed.
export type Typed = { name: string; description: string; seconds?: number };

const SOUND = /^\s*([^():]*?)\s*(?:\(\s*(\d+(?:[.,]\d+)?)\s*s?\s*\))?\s*:\s*(.*)$/s;

// A sound as it is typed, `name (2 s): what is heard`; null with no name or nothing heard.
export function typedSound(text: string): Typed | null {
  const [, name = "", length, heard = ""] = SOUND.exec(text) ?? [];
  if (!name || !heard.trim()) return null;
  return { name, description: heard.trim(), ...(length && { seconds: Number(length.replace(",", ".")) }) };
}

// Why a sound cannot be added as it was typed; null when it can.
export function lacksOf(text: string): string | null {
  const typed = typedSound(text);
  if (!typed) return t("it needs a name, a colon and what is heard");
  if (typed.name.length > MOST_NAME) return t("the name is too long");
  const { seconds = 1 } = typed;
  return seconds < LEAST_SECONDS || seconds > MOST_SECONDS ? t("a sound is {least} to {most} s long", { least: LEAST_SECONDS, most: MOST_SECONDS }) : null;
}

// `added` at the end of what is heard, once.
export const withAdded = (words: string, added: string): string => {
  const more = added.trim();
  return !more || words.endsWith(more) ? words : `${words.trim()} ${more}`;
};
