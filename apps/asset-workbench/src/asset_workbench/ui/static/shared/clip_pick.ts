// A frame set just made from a clip to pick from (pick from a clip canvas 2026-11-22, P1). The
// assets place makes the set (stages/assets/pick_from_clip.ts) and holds this note; the pick step
// shows its band (stages/build/clip_band.tsx) while the set is open, until the picks are saved or
// the band is dismissed. Here, in shared, so neither place imports the other.

import { useEffect, useState } from "../vendor/hooks.module.js";

// Where the band's ways back go: a place, and its address' query.
export type PlaceBack = { place: string; params: Record<string, string> };

export type ClipPick = {
  // The set made, and how many frames it holds.
  set: string;
  frames: number;
  // The range's frames as the clip player says them ("1 – 4"); "" for the whole clip.
  range: string;
  // Sets made from the same clip before (the same origin): a new version of one instead.
  earlier: string[];
  // Back where the person came from; and there with the clip open, its range to set again.
  back: PlaceBack;
  again: PlaceBack;
  // The pick starts on every frame, not on the suggested ones (decode frames…' "start the pick with").
  isEvery?: boolean;
};

let held: ClipPick | null = null;
const listeners = new Set<() => void>();

// A new note (or none): the band of the set before it goes.
export function holdClipPick(note: ClipPick | null): void {
  held = note;
  listeners.forEach((listener) => listener());
}

// The note held, drawn again as it changes.
export function useClipPick(): ClipPick | null {
  const [note, setNote] = useState<ClipPick | null>(held);
  useEffect(() => {
    const listener = () => setNote(held);
    listeners.add(listener);
    listener();
    return () => { listeners.delete(listener); };
  }, []);
  return note;
}
