// What a row of the game export says of itself, in the page's words. The server sends a stable
// key for its state and its note (features/catalog/exports/game.py, `said`) and the values they
// are built from; a key this page does not know is said in the server's English. The dialog
// (stages/catalog/game_export.tsx) says a row's; a sync, why a sheet does not go (not_going.tsx).

import { tw, w } from "../lib/i18n.js";

type PlanRow = Answer<"planGameExport">["rows"][number];
type Said = Schema<"GameExportSaid">;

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
};

const NOTES: Record<string, string> = {
  animation_gone: w("{name} is not on its sheet, or its frames are not in the set; ticked, every frame is written"),
  drift: w("frames stand up to {percent}% off {target} px"),
  id_taken: w("{owner} already has this id"),
  not_written_here: w("already in the game's folder, not written by the workbench"),
  changed_in_game: w("changed in the game's folder since it was exported"),
};

export const stateOf = (row: PlanRow): string => (STATES[row.said.state] ? tw(STATES[row.said.state], row.said.params) : row.state);

export function noteOf(row: PlanRow): string {
  const words = row.said.note ? NOTES[row.said.note] : undefined;
  return words ? tw(words, row.said.params) : row.note ?? "";
}

// Why a row is held back, in one line: its note where it has one, else its state.
export function reasonOf({ state, note, params }: Said, english: string): string {
  const words = note ? NOTES[note] : STATES[state];
  return words ? tw(words, params) : english;
}
