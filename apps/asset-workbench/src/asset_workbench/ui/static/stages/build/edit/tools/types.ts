// What a tool is and what it is given (tools/index.ts says what each field is for): the record a
// tool file exports, the `ctx` the editor hands it, and the props of its part of the options bar.

import type { ComponentChildren, ComponentType } from "preact";
import type { IconProps } from "../../../../ui/icons.js";
import type { Sampler } from "../../../../ui/color_box.js";
import type { How } from "../model/mask.js";
import type { Role } from "../model/layers.js";
import type { Session } from "../model/session.js";
import type { Spec } from "../model/transform.js";
import type { Sides } from "../model/canvas.js";
import type { CanvasSizing } from "../canvas_sizing.js";
import type { Frame, Point } from "../model/types.js";
import type { NearbyShades } from "../pixels.js";
import type { EditSettings, SettingsPatch } from "../settings.js";
import type { Marks } from "../anchors.js";
import type { MarkStack } from "../store.js";
import type { AnchorActs } from "../placing_acts.js";

// What a press starts: it follows the drag (`move`, with each pointer sample; every coalesced one
// when `coalesced`) and ends once.
export type Gesture = { move: (sample: PointerEvent) => void; end: () => void; coalesced?: boolean };

// A pixel as the frame shows it: where, how opaque, its colour.
export type PixelColour = { x: number; y: number; alpha: number; hex: string };

// A colour picker's pipette, armed or dropped (ColorBox onSample).
export type OnSample = (sampler: Sampler | null) => void;

// The transform tool's part of the options bar: the angle typed or dragged and its actions (index.tsx's).
export type TransformBar = {
  text: string;
  setText: (text: string) => void;
  pending: boolean;
  run: (spec: Spec) => void;
  apply: () => void;
  cancel: () => void;
};

// The canvas tool's part of it: what waits, the size it starts from, and setting it on every frame.
export type CanvasBar = { sizing: CanvasSizing; from: string; busy: boolean; apply: () => void };

export type AnchorsCtx = {
  start: (event: PointerEvent, p: Point) => Gesture | null;
  corners: () => number[][] | null;
  loop: () => number[][] | null;
  history: (which: MarkStack) => Marks[];
  rubber: (p: Point) => void;
  dropDraft: () => void;
  dropCorner: () => void;
  closePolygon: (list: number[][]) => void;
  acceptLoop: () => void;
  nudge: (dx: number, dy: number) => boolean;
  stepMarks: (from: MarkStack, to: MarkStack) => boolean;
  acts: AnchorActs;
};

export type ToolCtx = {
  doc: {
    frame: () => Frame | undefined;
    targets: () => Frame[];
    edit: (frames: Frame[], roles: Role[]) => Session;
    commit: (session: Session, label: string) => void;
  };
  view: {
    pixelAt: (event: { clientX: number; clientY: number }) => Point;
    colourAt: (p: Point) => PixelColour | null;
    capture: (event: PointerEvent) => void;
    startPan: (event: PointerEvent) => Gesture;
    zoom: () => number;
  };
  settings: { get: () => EditSettings; set: (patch: SettingsPatch) => void };
  selection: {
    pick: (pick: (frame: Frame) => Uint8Array, how: How) => void;
    nudge: (dx: number, dy: number) => boolean;
    loop: (points: number[][] | null) => void;
  };
  anchors: AnchorsCtx;
  transform: {
    angle: () => number;
    setAngle: (angle: number) => void;
    centre: () => Point | null;
    pending: () => boolean;
    apply: () => void;
    cancel: () => void;
  };
  canvas: { sides: () => Sides; setSides: (sides: Sides) => void; pending: () => boolean; apply: () => void; cancel: () => void };
};

export type ToolOptionsProps = {
  tool: Tool;
  settings: EditSettings;
  setSettings: (patch: SettingsPatch) => void;
  palette: () => string[];
  sample: OnSample | null;
  shades: NearbyShades | null;
  transform: TransformBar | null;
  canvas: CanvasBar | null;
  children?: ComponentChildren;
};

export type Tool = {
  id: string;
  label: string;
  Icon: ComponentType<IconProps>;
  hint: string;
  sep?: boolean;
  cursor?: "brush" | "pixel";
  cursorSide?: (settings: EditSettings) => number;
  alt?: string;
  viewClass?: string;
  withoutFrame?: boolean;
  // A brush's: what a stamp does (tools/paint.ts brushFor).
  action?: string;
  Options?: ComponentType<ToolOptionsProps>;
  // `p` is null only for a tool that acts `withoutFrame`, which reads no pixel.
  down: (ctx: ToolCtx, event: PointerEvent, p: Point) => Gesture | null | void;
  rightDown?: (ctx: ToolCtx, event: PointerEvent, p: Point) => Gesture | null | void;
  hover?: (ctx: ToolCtx, p: Point) => void;
  onKey?: (ctx: ToolCtx, event: KeyboardEvent, key: string) => boolean;
  history?: { can: (ctx: ToolCtx, dir: number) => boolean; step: (ctx: ToolCtx, dir: number) => boolean };
};
