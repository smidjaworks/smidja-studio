// How recolour is opened on a picture (recolour_picture.tsx draws it): what it is opened with,
// the callback of the place that opens it, and the opener. Apart from the dialog, so the make
// list (make_list.tsx) opens it without drawing it.

import { openDialog } from "../state/dialog_sessions.js";
import type { RotateSource } from "./rotate_model.js";

// The dialog's kind among the dialog sessions (state/dialog_sessions.ts). It renders nothing on
// the line, so its session is never kept: it is forgotten as the dialog closes.
export const RECOLOUR = "recolour";

// The picture to recolour, as change view takes one: a held render's id, or a library entry's.
// `variant`: "a variant in the catalog" starts ticked (catalog › make › a variation… › a recolour).
export type RecolourOpen = { source: RotateSource; variant?: boolean };
export type RecolourMade = Answer<"recolourPicture">;
// `onMade(made)` hears the new picture was kept (assets reads again, a board places it).
export type RecolourLive = { onMade?: ((made: RecolourMade) => void) | null };

// Recolour opened on a picture, from any place: the shell draws it (app/session_dialogs.tsx).
export const openRecolour = (open: RecolourOpen, live: RecolourLive | null = null): void => openDialog(RECOLOUR, open.source.key, open, live);
