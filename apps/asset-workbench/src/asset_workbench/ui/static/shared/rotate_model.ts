// What change view (rotate_dialog.tsx) works out apart from drawing: where it had got with a
// picture, the sides asked and each one's own words, and the bodies of the edit and clip
// renders it puts on the render line.

import { t } from "../lib/i18n.js";
import { openDialog } from "../state/dialog_sessions.js";
import { SNAP_COLOURS } from "./edit_render.js";
import { SIDES, stillText, viewOf, viewText } from "./views.js";
import type { Workflow } from "./pipelines_model.js";
import type { KnobsBody } from "./edit_knobs.js";

// The dialog's kind among the dialog sessions (state/dialog_sessions.ts); a picture's session is
// `rotate:<its key>`.
export const ROTATE = "rotate";

// A side written by hand, after the eight.
export const OTHER = "other";
// Where each side sits on the direction pad (shared/direction_pad.tsx): the back at the top, the
// front at the foot.
export const AT: Record<string, string> = {
  back: "n", back_right: "ne", right: "e", front_right: "se", front: "s", front_left: "sw", left: "w", back_left: "nw",
};
// The chosen sides' rows go round the pad clockwise from the back, as the pad is read.
export const COMPASS: ReadonlyArray<string> = ["back", "back_right", "right", "front_right", "front", "front_left", "left", "back_left"];

// The picture the views are of: `seed` its own (or null); a held render's id, or a library entry's
// (copied into the project's references when the views are asked).
export type RotateSource = { key: string; name: string; thumb: string; seed: number | null; render?: string; library?: string; step?: string };
// A character the picks may be added to as references.
export type RotateCharacter = { id: string; name: string };
// What change view is opened with (kept with its session), and the callbacks of the place that
// opened it: `onAdded(answer)` hears the picks were added to the character's references.
export type RotateOpen = { source: RotateSource; character?: RotateCharacter | null };
export type RotateLive = { onAdded?: ((answer: Answer<"addCharacterReferences">) => void) | null };

// Change view opened on a picture, from any place: the shell draws it (app/session_dialogs.tsx).
export const openRotate = (open: RotateOpen, live: RotateLive | null = null): void => openDialog(ROTATE, open.source.key, open, live);

// A side asked for, with what it asks.
export type AskedSide = { id: string; instruction: string };
// A side a clip may be made from: this picture (`isOwn`) or a picked view.
export type ClipSide = { id: string; image: string; isOwn: boolean };

export type RotatePhase = "ask" | "pick" | "clips" | "clipping";

// Where the dialog had got with a picture. `instructions` are each side's own words, as its row
// holds them ("other": the direction written by hand, `other` its name, its row shown while `hasOther`).
export type RotateSession = {
  phase: RotatePhase;
  faces: string;
  chosen: string[];
  instructions: Record<string, string>;
  other: string;
  hasOther?: boolean;
  asked: AskedSide[];
  picks: Record<string, string>;
  image: string | null;
  motions: Record<string, string>;
  clipSource: boolean;
  clipped: string[];
  seeds?: number;
  fromSeed?: boolean;
};

export const newSession = (): RotateSession => ({
  phase: "ask", faces: "front", chosen: [], instructions: {}, other: "", hasOther: false,
  asked: [], picks: {}, image: null, motions: {}, clipSource: true, clipped: [],
});

export const canClip = (workflow: Workflow): boolean => workflow.type === "video" && (workflow.needs || []).length > 0;
export const sideLabel = (id: string): string => (id === OTHER ? t("other") : SIDES.find((side) => side.id === id)?.label || id);
// The side as the page draws it, in its language (sideLabel stays the English a job's name keeps).
export const sideText = (id: string): string => (id === OTHER ? t("other") : SIDES.find((side) => side.id === id)?.text || id);

// What a side's row holds: its own words, "" when left empty.
export const wordsOf = (session: RotateSession, id: string): string => session.instructions[id] ?? "";

// What a side asks for: the words its row holds, else the side's own, its view in the game's camera.
export const instructionOf = (session: RotateSession, id: string, camera: string): string =>
  wordsOf(session, id).trim() || viewText(viewOf(id), undefined, camera);

// Whether the row of the direction written by hand is shown (a session from before the rows
// shows it when it has a name).
export const hasOtherRow = (session: RotateSession): boolean => session.hasOther ?? !!session.other;

// The direction written by hand, once named: its row's words, else its name as the view.
function otherAsked(session: RotateSession, camera: string): AskedSide[] {
  const other = session.other.trim();
  if (!hasOtherRow(session) || !other) return [];
  return [{ id: OTHER, instruction: wordsOf(session, OTHER).trim() || viewText(other, undefined, camera) }];
}

// The sides asked: the ones chosen on the pad, in turnaround order, then the one written by hand.
export function askedSides(session: RotateSession, camera: string): AskedSide[] {
  return [
    ...SIDES.filter((side) => session.chosen.includes(side.id)).map((side) => ({ id: side.id, instruction: instructionOf(session, side.id, camera) })),
    ...otherAsked(session, camera),
  ];
}

// The chosen sides in the order their rows are drawn.
export const rowsOf = (session: RotateSession): string[] => COMPASS.filter((id) => session.chosen.includes(id));

// A side chosen on the pad, or left out (its words are kept, should it be chosen again).
export function toggledSide(session: RotateSession, id: string): Partial<RotateSession> {
  const isOn = session.chosen.includes(id);
  return { chosen: isOn ? session.chosen.filter((chosen) => chosen !== id) : [...session.chosen, id] };
}

// A side's row written in.
export const withWords = (session: RotateSession, id: string, words: string): Partial<RotateSession> =>
  ({ instructions: { ...session.instructions, [id]: words } });

// The direction written by hand left out: its row goes, with its name and words.
export const withoutOther = (session: RotateSession): Partial<RotateSession> =>
  ({ hasOther: false, other: "", instructions: { ...session.instructions, [OTHER]: "" } });

// The way the picture faces, which is then not a side to ask for.
export const facing = (session: RotateSession, faces: string): Partial<RotateSession> =>
  ({ faces, chosen: session.chosen.filter((chosen) => chosen !== faces) });

// The tags every render of a side carries.
export const tagsOf = (id: string, character: RotateCharacter | null): string[] =>
  ["rotate", sideLabel(id), ...(character ? [character.name] : [])];

// `edit` is generate's knobs as the body takes them (edit_knobs.tsx `knobsBody`): the size, the
// seed strategy and the changed parameters, the same a variant sends.
type ViewKnobs = { workflow: string; seeds: number; fromSeed: boolean; isEnhanced: boolean; skipEnhancer: boolean; snap: boolean; edit: KnobsBody };

// The edit render of one side.
export function viewBody(source: RotateSource, image: string, side: AskedSide, knobs: ViewKnobs, character: RotateCharacter | null) {
  return {
    maker: "view", workflow: knobs.workflow, images: [image], instruction: side.instruction, seeds: knobs.seeds, ...knobs.edit,
    ...(knobs.fromSeed ? { seed: source.seed } : {}),
    ...(knobs.isEnhanced && knobs.skipEnhancer ? { skip_enhancer: true } : {}),
    ...(knobs.snap ? { snap: SNAP_COLOURS } : {}),
    label: `${source.name} · ${sideLabel(side.id)}`,
    tags: tagsOf(side.id, character),
  };
}

// The sides a clip may be made from: this picture (once its id is known), then each picked view.
export function clipSides(session: RotateSession): ClipSide[] {
  const picked = session.asked.filter((side) => session.picks[side.id]);
  return [
    ...(session.image ? [{ id: session.faces, image: session.image, isOwn: true }] : []),
    ...picked.map((side) => ({ id: side.id, image: session.picks[side.id], isOwn: false })),
  ];
}

// What the writer is asked to draft a clip's motion from: the picture, the side and the camera.
export const stillOf = (source: RotateSource, session: RotateSession, id: string, camera: string): string =>
  stillText(source.name, id === OTHER ? session.other : viewOf(id), camera);
