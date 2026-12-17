// *With AI* in the editor, as the open set remembers it: whether the set is changed by hand or
// with AI, what was asked, and which new frame is used where. It is a dialog session
// (state/dialog_sessions.ts) with no dialog: the edit page is made again after every save and
// gone with the place, and the renders go on, so the session holds them and the title bar's jobs
// pill leads back (`openRedraw`, app/session_dialogs.tsx).
//
// Frames are remembered by their names, not their numbers: a frame removed while the others
// render leaves every new frame with the one it was made from.

import { changeSession, forgetSession, holdSession, sessionId, sessionOf, useSessionState } from "../../../../state/dialog_sessions.js";

export const REDRAW = "redraw";

export type Way = "hand" | "ai";

// One ask: its run's key, the frames sent (their names, and their numbers then), how many of each,
// and the body it was sent with, to ask for a frame again the same way.
export type RedrawAsk = { key: string; names: string[]; frames: number[]; each: number; body: Record<string, unknown> };

export type RedrawState = {
  way: Way;
  asks: RedrawAsk[];
  // The new frame chosen for a frame with several, by the frame's name; the newest when none is.
  picks: Record<string, string>;
  // The frames that stay as they were, whatever was rendered for them.
  kept: string[];
};

export type RedrawOpen = { set: string };

const fresh = (): RedrawState => ({ way: "hand", asks: [], picks: {}, kept: [] });

// A frame's name without its ending: a version saves its frames as PNGs.
export const stemOf = (name: string): string => name.replace(/\.[^.]+$/, "");

export type RedrawChange = Partial<RedrawState> | ((now: RedrawState) => Partial<RedrawState>);
export type RedrawSession = {
  id: string;
  state: RedrawState;
  change: (change: RedrawChange) => void;
  // Everything asked and chosen let go; the page stays in the way given.
  forget: (way: Way) => void;
};

// The session of `set` (null: a picture's own edit page, which has no such switch).
export function useRedrawSession(set: string | null): RedrawSession {
  const id = sessionId(REDRAW, set || "");
  const { state, update } = useSessionState<RedrawState>(id, fresh);
  const change = (next: RedrawChange): void => {
    if (!set) return;
    holdSession(REDRAW, set, { set });
    update(next);
  };
  const forget = (way: Way): void => {
    forgetSession(id);
    if (way === "ai") { holdSession(REDRAW, set || "", { set }); changeSession(id, { state: { ...fresh(), way } }); }
  };
  return { id, state: set ? state : fresh(), change, forget };
}

// The set's page turned to its new frames, before the place opens on it (the jobs pill, a toast).
export function showRedraw(set: string): void {
  const id = sessionId(REDRAW, set);
  const held = sessionOf(id)?.state as RedrawState | null | undefined;
  changeSession(id, { state: { ...fresh(), ...held, way: "ai" } });
}
