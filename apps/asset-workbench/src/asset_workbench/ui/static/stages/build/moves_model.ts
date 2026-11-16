// What make moves (moves.tsx) works out: the moves' words, the instruction a clip is rendered
// with, a clip's length as overrides, the dialog's session, and the catalog's directions.

import { modelPrompt } from "../../lib/model_prompts.js";
import { w } from "../../lib/i18n.js";
import type { MovesCharacter } from "../../shared/moves_open.js";
import type { Workflow } from "../../shared/pipelines_model.js";
import { newCanvas } from "./moves_canvas.js";
import type { ClipCanvas } from "./moves_canvas.js";

export { MOVES, openMoves } from "../../shared/moves_open.js";
export type { MovesCharacter, MovesLive, MovesOpen, MovesSource } from "../../shared/moves_open.js";

export const LENGTHS = [2, 4, 6];
// The most frames a move's clip is decoded into before pick thins them.
export const MAX_FRAMES = 48;

// Which way the picture faces, the words a move takes for it, and the catalog direction it is.
export const FACES = [
  { value: "right", label: w("right"), way: "move.way.right", direction: "right" },
  { value: "left", label: w("left"), way: "move.way.left", direction: "left" },
  { value: "front", label: w("front"), way: "move.way.down", direction: "down" },
  { value: "back", label: w("back"), way: "move.way.up", direction: "up" },
];

// What each common move does, in the words a video model reads (model prompts move.*).
const MOTIONS: Record<string, string> = {
  idle: "move.idle",
  walk: "move.walk",
  run: "move.run",
  jump: "move.jump",
  attack: "move.attack",
  hurt: "move.hurt",
  death: "move.death",
};

// What every move's words end with, so its clip makes good sprites; each can be left off.
export const KEEPS = [
  { id: "camera", label: w("the camera does not move"), prompt: "move.keep.camera" },
  { id: "place", label: w("in place, does not travel"), prompt: "move.keep.place" },
  { id: "whole", label: w("whole body in frame"), prompt: "move.keep.whole" },
  { id: "plain", label: w("plain white background"), prompt: "move.keep.plain" },
];

export type AnimType = Schema<"AnimType">;
// What the dialog reads of the catalog; empty when reading it failed.
export type MovesCatalog = { anim_types: AnimType[]; characters: Schema<"Character">[] };
export type FrameSet = Schema<"FrameSet">;

// A move's row on the ask: chosen, its length in seconds, its words. `sent` is what is sent
// once it was changed by hand (the parts no longer write it), `unwanted` what its clip should
// not show, `open` whether the row is unfolded to show them. `h3` is what is sent once the
// writer wrote the move for MiniMax H3 (its three-part document, sent as it is), `h3Own` whether
// that was changed by hand since.
export type MoveRow = {
  on: boolean; length: number; text: string; sent?: string | null; unwanted?: string; open?: boolean;
  h3?: string | null; h3Own?: boolean;
};
// Where the character's words came from: the picture's own prompt, the catalog's description,
// nowhere (none are said), or written by hand.
export type SaidFrom = "prompt" | "catalog" | "none" | "own";
// The character, said in every move.
export type Said = { from: SaidFrom; text: string };
// The pipeline's negative prompt, as generate's parameters name it: where an override goes.
export type NegativeField = { node: string; widget: string; value: string };
// The most an edit's instruction holds (the server's EditBody).
export const MAX_SENT = 4000;
// A move asked onto the render line.
export type AskedMove = { id: string; name: string; loops: boolean; instruction: string };
// The part of a clip that loops, in seconds, and how far its ends are apart.
export type LoopRange = { start: number; end: number; seam: number };
// A picked move on its way to the sheet.
export type SheetMove = AskedMove & { clip: string; range: LoopRange | null };

export type LineStatus = "waiting" | "running" | "done" | "ready" | "stopped";
// A move's line on the way to the sheet; a stopped one keeps the frame set it reached.
export type SheetLine = { status: LineStatus; text: string; result?: FrameSet };
export type BuiltSheet = { set: string; file: string; moves: string[] };
export type SheetState = {
  name: string; lines: Record<string, SheetLine>; result: FrameSet | null; sheet: BuiltSheet | null; failed: string | null;
};

export type MovesPhase = "ask" | "pick" | "sheet";
export type MovesSession = {
  phase: MovesPhase; faces: string; rows: Record<string, MoveRow> | null; keeps: Record<string, boolean>;
  said: Said; unwanted: string; canvas: ClipCanvas;
  asked: AskedMove[]; picks: Record<string, string>; ranges: Record<string, LoopRange | null>;
  image: string | null; sheet: SheetState | null;
};

export const newSession = (): MovesSession => ({
  phase: "ask", faces: "right", rows: null, keeps: {}, said: { from: "none", text: "" }, unwanted: "", canvas: newCanvas(), asked: [], picks: {}, ranges: {}, image: null, sheet: null,
});

export const canClip = (workflow: Workflow): boolean => workflow.type === "video" && (workflow.needs || []).length > 0;
export const faceOf = (faces: string) => FACES.find((face) => face.value === faces) || FACES[0];
export const wayOf = (faces: string): string => modelPrompt(faceOf(faces).way);

/** The words a move starts from. */
export function motionOf(name: string, faces: string): string {
  const motion = MOTIONS[name];
  return motion ? modelPrompt(motion, { way: wayOf(faces) }) : modelPrompt("move.other", { name });
}

/** The instruction a move's clip is rendered with: the character's words as a sentence of
 * their own (when any are said), the move's words, then what keeps it a sprite. */
export function instructionOf(text: string, keeps: Record<string, boolean>, character = ""): string {
  const move = [moveWords(text), ...keptWords(keeps)].join(", ");
  const who = character.trim().replace(/[\s.]+$/, "");
  return who ? `${who}. ${move}` : move;
}

/** How the character moves, as a clause: "the character walks to the right". */
export const moveWords = (text: string): string => modelPrompt("move.character", { motion: text.trim() });

/** The ticks left on, each in the words a video model reads (move.keep.*). */
export const keptWords = (keeps: Record<string, boolean>): string[] =>
  KEEPS.filter((keep) => keeps[keep.id] !== false).map((keep) => modelPrompt(keep.prompt));

type Parts = Pick<MovesSession, "keeps" | "said" | "unwanted">;

/** How many of the ticks that keep a clip a sprite are on. */
export const keptCount = (keeps: Record<string, boolean>): number => KEEPS.filter((keep) => keeps[keep.id] !== false).length;

/** Whether the writer wrote the move for MiniMax H3. */
export const isWritten = (row: MoveRow): boolean => row.h3 != null;

/** What is sent for a move: the writer's H3 document as it stands, else its own text once
 * changed by hand, else composed from the parts. The H3 document is sent as it is: nothing is
 * put round it. */
export const sentOf = (row: MoveRow, parts: Parts): string =>
  row.h3 ?? row.sent ?? instructionOf(row.text, parts.keeps, parts.said.text);

/** What a move's clip should not show: its own words, then every move's. */
export const unwantedOf = (row: MoveRow, parts: Parts): string =>
  [row.unwanted || "", parts.unwanted].map((text) => text.trim()).filter(Boolean).join(", ");

type LengthKnobs = Pick<Schema<"MediaKnobs">, "duration" | "frames" | "fps">;
export type Overrides = Record<string, Record<string, number | string>>;

// The pipeline's negative prompt among its parameters (generate's optional parameters name it
// `negative`); none when its graph has no negative input.
export function negativeOf(fields: ReadonlyArray<Schema<"RenderField">>): NegativeField | null {
  const field = fields.find((one) => one.label === "negative");
  return field ? { node: field.node, widget: field.widget, value: String(field.value ?? "") } : null;
}

// What is not wanted as an override of the pipeline's negative prompt; none when nothing is
// said (the pipeline's own stays) or it has no such input.
export function negativeOverride(field: NegativeField | null, text: string): Overrides | null {
  return field && text.trim() ? { [field.node]: { [field.widget]: text.trim() } } : null;
}

// Overrides folded into one, node by node; none when there are none.
export function mergedOverrides(...all: ReadonlyArray<Overrides | null>): Overrides | null {
  const merged: Overrides = {};
  for (const overrides of all) {
    for (const [node, values] of Object.entries(overrides || {})) merged[node] = { ...merged[node], ...values };
  }
  return Object.keys(merged).length ? merged : null;
}

// A clip's length as knob overrides on the pipeline's graph: its duration in seconds, else its
// frame count at its frame rate. None when the graph has neither.
export function lengthOverride(knobs: LengthKnobs | null, seconds: number): Overrides | null {
  if (!knobs || !seconds) return null;
  if (knobs.duration) return { [knobs.duration.node]: { [knobs.duration.widget || "value"]: seconds } };
  const fps = knobs.fps ? Number(knobs.fps.value) : 0;
  if (knobs.frames && fps) return { [knobs.frames.node]: { [knobs.frames.widget]: Math.round(seconds * fps) } };
  return null;
}

// Whether the pipeline's graph can be asked for a length.
export const isLengthy = (knobs: LengthKnobs | null): boolean => !!(knobs && (knobs.duration || (knobs.frames && knobs.fps)));

// Each move's row, made once the anim types are known: the character's owed ones ticked, else
// the first five; a looping move four seconds long, the others two.
export function firstRows(types: AnimType[], character: MovesCharacter | null, faces: string): Record<string, MoveRow> {
  const owed = character ? new Set(character.owed || []) : null;
  return Object.fromEntries(types.map((type, i) => [type.id, {
    on: owed ? owed.has(type.name) : i < 5,
    length: type.loops && type.name === "idle" ? 4 : 2,
    text: motionOf(type.name, faces),
  }]));
}

// The picture turned another way: a move's words that were never changed follow the new way;
// words written by hand stay.
export function facedRows(now: MovesSession, types: AnimType[], faces: string): Partial<MovesSession> {
  return {
    faces,
    rows: Object.fromEntries(Object.entries(now.rows || {}).map(([id, row]) => {
      const type = types.find((one) => one.id === id);
      return [id, type && row.text === motionOf(type.name, now.faces) ? { ...row, text: motionOf(type.name, faces) } : row];
    })),
  };
}

export function slug(text: string): string {
  return String(text).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "moves";
}

// A character's directions by count, as the catalog names them (catalog/vocab.py).
export function directionsOf(count: number): string[] {
  const named: Record<number, string[]> = { 1: [""], 2: ["left", "right"], 4: ["up", "right", "down", "left"],
    8: ["up", "up_right", "right", "down_right", "down", "down_left", "left", "up_left"] };
  return named[count] || [""];
}

// The first name free among the frame sets, counting on from the wanted one; it is then taken.
export function freeName(taken: Set<string>, wanted: string): string {
  let count = 1;
  let name = wanted;
  while (taken.has(name)) name = `${wanted}-${++count}`;
  taken.add(name);
  return name;
}
