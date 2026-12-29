// What a row of the game export says of itself, in the page's words. The server sends a stable
// key for its state and its note (features/catalog/exports/game.py, `said`) and the values they
// are built from; a key this page does not know is said in the server's English. The dialog
// (shared/game_export/) says a row's, a sheet's or a sound's; a sync, why one does not go (not_going.tsx).

import { listText, t, tn, tw, w } from "../lib/i18n.js";

type Said = Schema<"GameExportSaid">;
// A row of either list: a sound's has `warnings`, what there is to say of one that goes all the same.
type Told = { state: string; note?: string; said: Said; warnings?: ReadonlyArray<string> };

// A slot's status, or why the row is held back or warned of.
const STATES: Record<string, string> = {
  approved: w("approved"),
  needs_review: w("to review"),
  in_progress: w("in progress"),
  planned: w("planned"),
  missing: w("missing"),
  mixed: w("plays frames of several sets"),
  flip: w("a flip of {flip_of}: give the slot that, the game mirrors it"),
  set_gone: w("set gone"),
  version_gone: w("v{version} of its set is gone"),
  animation_gone: w("animation not found"),
  no_frames: w("no frames"),
  height_off: w("height off {percent}%"),
  id_taken: w("id taken"),
  not_written_here: w("not written here"),
  changed_in_game: w("changed in game"),
  ready: w("ready"),
  stale: w("recorded before a change"),
  sound_gone: w("its file is gone"),
};

const NOTES: Record<string, string> = {
  animation_gone: w("{name} is not on its sheet, or its frames are not in the set; ticked, every frame is written"),
  drift: w("frames stand up to {percent}% off {target} px"),
  id_taken: w("{owner} already has this id"),
  not_written_here: w("already in the game's folder, not written by the workbench"),
  changed_in_game: w("changed in the game's folder since it was exported"),
};

// What of a line changed since it was recorded, as `params.changed` lists it.
const CHANGED: Record<string, string> = { words: w("its words"), direction: w("how it is said"), voice: w("its voice") };

function staleNote({ params }: Said): string {
  if (params.changed === undefined) return t("made from another description, or for another length");
  const what = String(params.changed).split(", ").map((each) => tw(CHANGED[each] ?? each));
  return t("{what} changed since it was recorded", { what: listText(what) });
}

// What is said of a sound or a line (exports/sounds.py, `_warn`); its frames count from 1 here.
const WARNINGS: Record<string, (said: Said) => string> = {
  frame_past_end: ({ params }) => t("starts on frame {n}, and its animation has {frames}", { n: Number(params.frame) + 1, frames: params.frames }),
  stale: staleNote,
  takes_gone: ({ params }) => tn(Number(params.gone), "{n} of its takes is gone from the assets", "{n} of its takes are gone from the assets"),
};

function noteWords(said: Said): string | null {
  const { note, params } = said;
  if (!note) return null;
  if (WARNINGS[note]) return WARNINGS[note](said);
  return NOTES[note] ? tw(NOTES[note], params) : null;
}

export const stateOf = (row: Told): string => (STATES[row.said.state] ? tw(STATES[row.said.state], row.said.params) : row.state);

// The row's whole note: every warning of a sound, whatever else its first key says.
export function noteOf(row: Told): string {
  const { note, params } = row.said;
  const keys = [note, ...(row.warnings ?? [])].filter((key, at, all): key is string => !!key && all.indexOf(key) === at);
  const words = keys.map((key) => noteWords({ state: row.said.state, note: key, params }));
  return words.length > 0 && words.every(Boolean) ? words.join("; ") : row.note ?? "";
}

// Why a row is held back, in one line: its note where it has one, else its state.
export function reasonOf({ state, note, params }: Said, english: string): string {
  if (note) return noteWords({ state, note, params }) ?? english;
  return STATES[state] ? tw(STATES[state], params) : english;
}

// What a game's sounds are called where they go along: with its lines, or alone.
export const soundsWord = (hasLines: boolean): string => (hasLines ? t("sounds and lines") : t("sounds"));
