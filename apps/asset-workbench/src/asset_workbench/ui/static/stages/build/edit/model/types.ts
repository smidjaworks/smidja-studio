// The shapes the edit model works on, named once: a frame record (store.ts makes it), its layers
// (layers.ts), the ops of its history (history.ts) and the set's layer layout (layout.ts). The
// arithmetic is in those modules; this holds only the types they and the editor share.

export type Rect = { x: number; y: number; w: number; h: number };
export type { Point } from "../../../../lib/pointer.js";
export type Size = { width: number; height: number };
export type Pixels = Uint8ClampedArray<ArrayBuffer>;

// What a layer is, as the schema names it: `mask` (its alpha replaces what is under it) or `pixels`.
export type LayerKindName = Schema<"LayerWork">["kind"];

// A layer of a frame: `data` holds its kind's `channels` bytes a pixel.
export type Layer = { id: string; kind: LayerKindName; data: Pixels; visible: boolean; opacity: number };

// What made the frame's source, null for the original: the key's knobs, or a turn (whose picture
// goes up as `png`, model/layers.ts sourceWire).
export type SourceOp = { op: "remove-background" | "transform"; knobs?: Record<string, unknown>; png?: string };

// The whole frame as it was, for a swap: its size too, which a transform changes.
export type Snapshot = { width: number; height: number; source: Pixels; sourceOp: SourceOp | null; layers: Record<string, Pixels> };

export type Side = "before" | "after";

type OpBase = { label: string; seq: number; at: number; group?: number };
export type OpenOp = OpBase & { type: "open" };
export type PatchOp = OpBase & { type: "patch"; rect: Rect; layers: Record<string, { before: Pixels; after: Pixels }> };
export type SwapOp = OpBase & { type: "swap"; before: Snapshot; after: Snapshot; bare?: boolean };
export type TransformOp = OpBase & {
  type: "transform";
  group: number;
  before: Snapshot;
  after: Snapshot;
  also: ((frame: Frame, side: Side) => void) | null;
};
export type FrameOp = OpenOp | PatchOp | SwapOp | TransformOp;

// An op as a change hands it in: the history numbers and times it.
type WithoutStamp<T> = T extends unknown ? Omit<T, "seq" | "at"> : never;
export type NewOp = WithoutStamp<FrameOp>;

// What a frame's work came to the last time it was read off its pixels (store.ts exportFrame).
export type FrameWork = { source: SourceOp | null; layers: LayerWire[] };
export type LayerWire = Schema<"LayerWork">;

// A frame record: its original pixels, its source and layer stack, its history, a version every
// finished op bumps and `kept`, the version last kept on the server. The selection (select.ts
// hold) and a few caches ride on it.
export type Frame = {
  index: number;
  width: number;
  height: number;
  orig: Pixels;
  origSize: Size;
  source: Pixels;
  sourceOp: SourceOp | null;
  layers: Layer[];
  active: string | null;
  ops: FrameOp[];
  cursor: number;
  version: number;
  kept: number;
  thumb: string | null;
  selection?: Uint8Array | null;
  selectionCount?: number;
  selectionPath?: string;
  exported?: { version: number; entry: FrameWork | null };
  painted?: { key: string; ids: Set<string> };
  opaqueSource?: boolean;
};

// The frames of a set held in memory, by index.
export type HeldFrames = Map<number, Frame>;

// A layer kind: how many bytes a pixel, how it starts, whether it is untouched, and how one of its
// pixels is laid over what is under it (`px`, changed in place) at opacity `o`.
export type LayerKind = {
  channels: number;
  followsSource: boolean;
  initial: (frame: Frame) => Pixels;
  isDefault: (frame: Frame, layer: Layer) => boolean;
  over: (px: number[], layer: Pick<Layer, "data">, i: number, j: number, o: number) => void;
};

// The set's layer layout (layout.ts): one slot per layer every frame has, bottom first.
export type Slot = { id: string; kind: LayerKindName; name: string; visible: boolean; opacity: number };
export type SlotProps = Partial<Pick<Slot, "name" | "visible" | "opacity">>;

// `time` is when it was done; an add's, a remove's and a merge's `at` is where their layer sits.
// `undoneAt` is the count when it was last taken back: any frame's step after that drops its redo.
type LayoutOpBase = { label: string; seq: number; time: number; undoneAt?: number };
export type MergedData = { upper: Pixels; lowerBefore: Pixels; lowerAfter: Pixels };
export type AddOp = LayoutOpBase & { type: "add" | "remove"; slot: Slot; at: number; data: Map<number, Pixels> | null };
export type PropsOp = LayoutOpBase & { type: "props"; id: string; before: SlotProps; after: SlotProps };
export type MoveOp = LayoutOpBase & { type: "move"; from: number; to: number };
export type MergeOp = LayoutOpBase & { type: "merge"; upper: Slot; at: number; lower: string; data: Map<number, MergedData>;
  // While it is taken back: what puts each frame's steps as they were on the merged layer (merge.ts).
  restore?: (() => void)[] };
export type LayoutOp = AddOp | PropsOp | MoveOp | MergeOp;
// An op before doLayout numbers and times it.
type Unstamped<T> = T extends unknown ? Omit<T, "seq" | "time"> : never;
export type NewLayoutOp = Unstamped<LayoutOp>;

export type Layout = {
  layers: Slot[];
  active: string | null;
  ops: LayoutOp[];
  cursor: number;
  version: number;
  kept: number;
};
