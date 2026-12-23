// What the editor's handlers read at the moment they run (index.tsx keeps it in a ref, written on
// every render): the keyboard and pointer handlers are bound once, so they read the state through
// `live` rather than from the render that made them.

import type { RefObject } from "preact";
import type { EditSettings } from "./settings.js";
import type { Sides } from "./model/canvas.js";
import type { Point } from "./model/types.js";

// A frame of the set as the server lists it.
export type FrameEntry = { index: number; name: string };

export type LiveState = {
  settings: EditSettings;
  zoom: number;
  pan: Point;
  active: number;
  checked: Set<number>;
  bgPreview: boolean;
  comparing: boolean;
  spaceHeld: boolean;
  altHeld: boolean;
  frames: FrameEntry[];
  corners: number[][] | null;
  loop: number[][] | null;
  solo: string | null;
  turnText: string;
  // What each side of the canvas would gain (the canvas tool).
  sides: Sides;
  marksShown: boolean;
  // Whether a background removal is keyed here and saved as edit saves, the set's next version (a
  // host that keeps versions), rather than made by the host's derive.
  keysHere: boolean;
  // Whether a save made now replaces the current version, as the "…" beside it says (save_choice.ts).
  replace: boolean;
  // Whether the frames are changed with AI (redraw/): no tool draws then.
  isAi: boolean;
};

export type Live = RefObject<LiveState>;

// A survey of the character's height in every frame (size.py), as the size route answers it.
export type Survey = Schema<"SizeSurvey">;
