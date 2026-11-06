// A character's sounds as the page holds them (docs/spec/sections/catalog.md, sounds): each on an
// animation's type (from a frame of it, or as it starts) or a voice line of its own, a library
// track. The page edits a draft of the whole list and saves it with the character
// (`POST /catalog/characters/save`, `sounds`), which replaces it.

import * as api from "../../lib/api.js";

export type Sound = Schema<"CharacterSound">;
export type SoundDraft = Schema<"CharacterSoundInput">;
// What a sound is for: an animation's type, or a voice line by its name.
export type SoundAction = { anim_type_id: string; voice?: null } | { voice: string; anim_type_id?: null };

export const draftOf = (sound: Sound): SoundDraft => ({
  anim_type_id: sound.anim_type_id, voice: sound.voice, track_ref: sound.track_ref, frame: sound.frame, gain_db: sound.gain_db,
});

export const isFor = (action: SoundAction) => (sound: SoundDraft): boolean =>
  action.anim_type_id ? sound.anim_type_id === action.anim_type_id : !sound.anim_type_id && sound.voice === action.voice;

// The list with the action's sounds swapped for `next`, in the place the first of them held.
export function withActionSounds(all: ReadonlyArray<SoundDraft>, action: SoundAction, next: ReadonlyArray<SoundDraft>): SoundDraft[] {
  const at = all.findIndex(isFor(action));
  const rest = all.filter((sound) => !isFor(action)(sound));
  const place = at < 0 ? rest.length : all.slice(0, at).filter((sound) => !isFor(action)(sound)).length;
  return [...rest.slice(0, place), ...next, ...rest.slice(place)];
}

// New sounds for an action, one per library track, starting on `frame` (none: as it starts).
export const soundsFor = (action: SoundAction, trackIds: ReadonlyArray<string>, frame: number | null = null): SoundDraft[] =>
  trackIds.map((track_ref) => ({
    anim_type_id: action.anim_type_id ?? null, voice: action.voice ?? null, track_ref,
    frame: action.anim_type_id ? frame : null, gain_db: 0,
  }));

// Files chosen on disk, each read as base64, into the library as tracks: their entries' ids.
export async function addSoundFiles(files: ReadonlyArray<File>): Promise<string[]> {
  const read = await Promise.all(files.map(async (file) => ({ name: file.name, data: await base64Of(file) })));
  return (await api.library.uploadSounds(read)).ids;
}

function base64Of(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).replace(/^data:[^,]*,/, ""));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

export const SOUND_FILES = ".wav,.ogg,.mp3,.flac,audio/*";

// Same lists, in order: whether a draft differs from what is kept.
export const isSame = (a: ReadonlyArray<SoundDraft>, b: ReadonlyArray<SoundDraft>): boolean =>
  JSON.stringify(a) === JSON.stringify(b);
