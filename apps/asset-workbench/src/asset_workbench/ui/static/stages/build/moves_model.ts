// What make moves (moves.tsx) works out: the moves' words, the instruction a clip is rendered
// with, a clip's length as overrides, the dialog's session, and the catalog's directions.

import { w } from "../../lib/i18n.js";
import type { RotateSource } from "../../shared/rotate_model.js";
import type { Workflow } from "../../shared/pipelines_model.js";

export const SEEDS = [1, 2, 4];
export const LENGTHS = [2, 4, 6];
// The most frames a move's clip is decoded into before pick thins them.
export const MAX_FRAMES = 48;

// Which way the picture faces, the words a move takes for it, and the catalog direction it is.
export const FACES = [
  { value: "right", label: w("right"), way: "to the right", direction: "right" },
  { value: "left", label: w("left"), way: "to the left", direction: "left" },
  { value: "front", label: w("front"), way: "towards the camera", direction: "down" },
  { value: "back", label: w("back"), way: "away from the camera", direction: "up" },
];

// What each common move does, in the words a video model reads (English, never translated).
const MOTIONS: Record<string, string> = {
  idle: "stands still, breathes slowly and blinks once; ends as it began",
  walk: "walks {way} at an easy pace, two full steps, arms swinging",
  run: "runs {way}, leaning forward, a steady stride",
  jump: "crouches, jumps straight up and lands where it started",
  attack: "strikes {way} in one quick motion, then stands again",
  hurt: "flinches back from a hit, then recovers",
  death: "staggers, sinks down and falls to the side",
};

// What every move's words end with, so its clip makes good sprites; each can be left off.
export const KEEPS = [
  { id: "camera", label: w("the camera does not move"), text: "fixed camera that does not move" },
  { id: "place", label: w("in place, does not travel"), text: "the character moves in place and stays where it is in the frame" },
  { id: "whole", label: w("whole body in frame"), text: "the whole body stays in the frame" },
  { id: "plain", label: w("plain white background"), text: "plain white background" },
];

// The picture every move starts from (as change view's), and the catalog character it is, if any.
export type MovesSource = RotateSource;
export type MovesCharacter = { id: string; name: string; directions: number; owed?: string[] };
export type AnimType = Schema<"AnimType">;
// What the dialog reads of the catalog; empty when reading it failed.
export type MovesCatalog = { anim_types: AnimType[]; characters: Schema<"Character">[] };
export type FrameSet = Schema<"FrameSet">;

// A move's row on the ask: chosen, its length in seconds, its words.
export type MoveRow = { on: boolean; length: number; text: string };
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
  asked: AskedMove[]; picks: Record<string, string>; ranges: Record<string, LoopRange | null>;
  image: string | null; sheet: SheetState | null;
};

export const newSession = (): MovesSession => ({
  phase: "ask", faces: "right", rows: null, keeps: {}, asked: [], picks: {}, ranges: {}, image: null, sheet: null,
});

export const canClip = (workflow: Workflow): boolean => workflow.type === "video" && (workflow.needs || []).length > 0;
export const faceOf = (faces: string) => FACES.find((face) => face.value === faces) || FACES[0];
export const wayOf = (faces: string): string => faceOf(faces).way;

/** The words a move starts from. */
export function motionOf(name: string, faces: string): string {
  return (MOTIONS[name] || `does its ${name} move`).replace("{way}", wayOf(faces));
}

/** The instruction a move's clip is rendered with: its words, then what keeps it a sprite. */
export function instructionOf(text: string, keeps: Record<string, boolean>): string {
  const ends = KEEPS.filter((keep) => keeps[keep.id] !== false).map((keep) => keep.text);
  return [`the character ${text.trim()}`, ...ends].join(", ");
}

type LengthKnobs = Pick<Schema<"MediaKnobs">, "duration" | "frames" | "fps">;
type Overrides = Record<string, Record<string, number>>;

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
