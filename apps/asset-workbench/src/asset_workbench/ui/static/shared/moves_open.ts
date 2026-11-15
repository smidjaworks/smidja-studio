// How make moves is opened (stages/build/moves.tsx draws it): what it is opened with, the
// callbacks of the place that opens it, and the opener. Here, in shared, so the make list
// (make_list.tsx) and a panel can open it without importing the build stage.

import { openDialog } from "../state/dialog_sessions.js";
import type { RotateSource } from "./rotate_model.js";

// The dialog's kind among the dialog sessions (state/dialog_sessions.ts); a picture's session is
// `moves:<its key>`.
export const MOVES = "moves";

// The picture every move starts from (as change view's), and the catalog character it is, if any.
export type MovesSource = RotateSource;
export type MovesCharacter = { id: string; name: string; directions: number; owed?: string[] };

// What make moves is opened with (kept with its session), and the callbacks of the place that
// opened it: `onOpen(result, stage)` opens the build half on the set the sheet was packed from
// (the shell's own way when left out), `onClosed()` hears the dialog close.
export type MovesOpen = { source: MovesSource; character?: MovesCharacter | null };
export type MovesLive = { onOpen?: ((result: Schema<"FrameSet">, stage: string) => void) | null; onClosed?: (() => void) | null };

// Make moves opened on a picture, from any place: the shell draws it (app/session_dialogs.tsx).
export const openMoves = (open: MovesOpen, live: MovesLive | null = null): void => openDialog(MOVES, open.source.key, open, live);
