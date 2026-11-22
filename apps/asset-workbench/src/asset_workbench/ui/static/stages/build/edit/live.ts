// What the editor's handlers read at the moment they run (index.tsx keeps it in a ref, written on
// every render): the keyboard and pointer handlers are bound once, so they read the state through
// `live` rather than from the render that made them.

import type { RefObject } from "preact";
import type { EditSettings } from "./settings.js";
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
  marksShown: boolean;
  // Where the background removal goes: the set's next version, or a new set (always, without versions).
  saveAs: "version" | "set";
};

export type Live = RefObject<LiveState>;

// A survey of the character's height in every frame (size.py), as the size route answers it.
export type Survey = Schema<"SizeSurvey">;
