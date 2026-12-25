// Every frame the user touches, held per folder for the session, and the
// history that got each one where it is. A stage switch remounts the
// component, not this: the maps are module state on purpose. A new save
// upstream writes other frames into the same folder, so what is held is
// dropped when the folder's revision moves on.
//
// A frame record is built here (makeFrame) from the model: its source and
// layer stack (model/layers.ts) and the ops that got it there
// (model/history.ts); the tools that produce the ops live in tools/. The
// tool settings, kept the same way, are settings.ts's.
//
// The hand work is also kept on the server as it changes (work.py): a frame's
// `kept` is the version last sent, and a reload picks the work up again as one
// "kept work" op over the frame as opened. The ops before it are not kept.
//
// The set's layer layout (model/layout.ts) is the entry's `layout`: every frame
// held is laid out by it, and it is kept on the server with the work.

import { ServerError, getBlob } from "../api.js";
import { queryValues } from "../../../lib/api.js";
import { movedPast } from "../../../lib/looks.js";
import { routes } from "./routes.js";
import { imageDataOf } from "./pixels.js";
import { KINDS, layerData, layerOf, setSource, workOf } from "./model/layers.js";
import { conform, defaultLayout, layoutWire } from "./model/layout.js";
import { canRedo, canUndo, jumpTo, recordSwap, startHistory } from "./model/history.js";
import type { Marks } from "./anchors.js";
import type { Frame, FrameWork, HeldFrames, Layout, Pixels } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

// The lane (stages/build/lane.ts) reads these from here, as it always has.
export { bgKnobs, recallSettings } from "./settings.js";

// One folder's entry: its frames, whether what is saved is what is on screen, the revision it was
// read at, the set's marks (anchors.ts; `anchored` says the server had a file, so emptying them
// all still sends the empty set that takes it away), the layout, and what the editor keeps on it.
export type EditStore = {
  frames: HeldFrames;
  saved: boolean;
  revision: string | undefined;
  anchors: Marks | null;
  anchored: boolean;
  layout: Layout;
  // The hand work picked up from the server once (keptwork.ts), and when it was last kept.
  restored?: boolean;
  keptAt?: string | null;
  // The colour the selection's mismatch rule kept out (selecting.ts), for the panel.
  outline?: string | null;
  // The marks' own undo and redo (placing.ts).
  anchorHistory?: Marks[];
  anchorRedo?: Marks[];
};
export type MarkStack = "anchorHistory" | "anchorRedo";

const STORE = new Map<string, EditStore>();
const MAX_FOLDERS = 3;
const LOADING = new Map<string, Promise<Frame>>();

// `revision` is the stage's (see chain.py): left out, the folder's current entry.
export function storeFor(folder: string, revision?: string): EditStore {
  let entry = STORE.get(folder);
  if (!entry || (revision !== undefined && entry.revision !== revision)) {
    entry = { frames: new Map(), saved: false, revision, anchors: null, anchored: false, layout: defaultLayout() };
  }
  // Most recently used last, and only the last few folders kept: every frame held is
  // about thirteen bytes a pixel, and sets that are no longer being edited are not worth it.
  STORE.delete(folder);
  STORE.set(folder, entry);
  while (STORE.size > MAX_FOLDERS) STORE.delete(STORE.keys().next().value!); // the map is not empty here
  return entry;
}

// ---- loading ---------------------------------------------------------------

// A frame record: its original pixels, its source (the original, or what a source operation made
// of it) and layer stack (model/layers.ts), its history (model/history.ts), a version every finished
// op bumps and `kept`, the version last kept on the server.
function makeFrame(index: number, image: ImageData, layout: Layout): Frame {
  const orig = new Uint8ClampedArray(image.data);
  // `origSize` is the original's, which a reset goes back to after a turn grew or swapped the size.
  const origSize = { width: image.width, height: image.height };
  const frame: Frame = {
    index, width: image.width, height: image.height, orig, origSize, source: orig.slice(), sourceOp: null, layers: [],
    active: null, ops: [], cursor: 0, version: 0, kept: 0, thumb: null,
  };
  conform(frame, layout);
  startHistory(frame);
  return frame;
}

export async function ensureLoaded(folder: string, index: number): Promise<Frame> {
  const store = storeFor(folder);
  const held = store.frames.get(index);
  if (held) return held;
  const key = folder + " " + store.revision + " " + index;
  let pending = LOADING.get(key);
  if (!pending) {
    pending = routes
      .source(index, store.revision)
      .then(imageDataOf)
      .then((image: ImageData) => {
        const frame = makeFrame(index, image, store.layout);
        // A load that outlived its revision is not this one's frame.
        if (storeFor(folder) === store) store.frames.set(index, frame);
        return frame;
      })
      .finally(() => LOADING.delete(key));
    LOADING.set(key, pending);
  }
  return pending;
}

// A load refused because the page is moving to another set or version: its frames are gone from
// here with it, so nobody is told. Another tab's change is said, as this page does not follow it.
export const isLeftBehind = (error: unknown, revision: string | undefined): boolean =>
  error instanceof ServerError && error.code === "conflict.stale" && movedPast(revision);

// ---- history ---------------------------------------------------------------

export { canRedo, canUndo, jumpTo };

// Whether the frame carries hand work: a step made on it, unless the last one took it all off.
export function touched(frame: Frame | null | undefined): boolean {
  if (!frame || frame.cursor <= 1) return false;
  const last = frame.ops[frame.cursor - 1];
  return !(last.type === "swap" && last.bare);
}

// ---- what actions do to a frame ---------------------------------------

// The server's keyed version of the frame becomes its source.
export function applyKey(frame: Frame, keyed: ImageData, knobs: Record<string, string | number | boolean>): void {
  const label = knobs.method && knobs.method !== "smooth" ? t("remove background ({method})", { method: String(knobs.method) }) : t("remove background");
  recordSwap(frame, label, (f) => setSource(f, new Uint8ClampedArray(keyed.data), { op: "remove-background", knobs }));
}

// Back to the original pixels, as one undoable op.
export function resetFrame(frame: Frame): void {
  recordSwap(frame, t("undo its hand work"), (f) => {
    if (f.width !== f.origSize.width || f.height !== f.origSize.height) {
      Object.assign(f, f.origSize, { selection: null, selectionCount: 0, selectionPath: "" });
    }
    setSource(f, f.orig.slice(), null);
    for (const layer of f.layers) layer.data = KINDS[layer.kind].initial(f);
  }, true);
}

type KeptEntry = Schema<"FrameWork">;
type KeptLayer = Schema<"LayerWork"> & { data: Pixels };

const decode = async (url: string): Promise<ImageData> => imageDataOf(await getBlob(url));

// The source the kept work names: a turned frame's picture (at its own size), or the key again.
async function keptSource(frame: Frame, entry: KeptEntry, revision: string | undefined): Promise<{ turned: ImageData | null; source: Pixels | null }> {
  const turned = entry.source && entry.source.op === "transform" ? await decode(entry.source.png!) : null; // a turn is kept with its picture
  if (turned) return { turned, source: new Uint8ClampedArray(turned.data) };
  if (!entry.source) return { turned: null, source: null };
  return { turned: null, source: new Uint8ClampedArray((await imageDataOf(await routes.keyedAt(frame.index, queryValues(entry.source.knobs), revision))).data) };
}

// The kept work laid on `f` (inside its one recorded swap).
function layKept(f: Frame, entry: KeptEntry, turned: ImageData | null, source: Pixels | null, layers: KeptLayer[]): void {
  if (turned) {
    Object.assign(f, { width: turned.width, height: turned.height });
    setSource(f, source!, { op: "transform" }); // a turned frame's source is its picture
    for (const layer of f.layers) if (!KINDS[layer.kind].followsSource) layer.data = KINDS[layer.kind].initial(f);
  } else if (source && entry.source) setSource(f, source, entry.source);
  for (const kept of layers) {
    const layer = layerOf(f, kept.id);
    if (layer && layer.kind === kept.kind) layer.data = kept.data;
  }
}

// The work kept on the server for this frame, laid over it as one op, so undoing it is the frame
// as it opened. `entry` is the server's {source, layers}, as workOf sends them; a layer the set's
// layout no longer has is left out, as the server leaves it out of a save. `revision` is the
// store's: a key asked of another set by now is refused, and nothing is laid.
export async function restoreFrame(frame: Frame, entry: KeptEntry, revision: string | undefined): Promise<void> {
  // A turned frame's source is the picture the page sent (model/transform.ts), at its own size.
  const { turned, source } = await keptSource(frame, entry, revision);
  const layers = await Promise.all((entry.layers || []).map(async (l) => ({ ...l, data: layerData(l.kind, await decode(l.png)) })));
  recordSwap(frame, t("kept work"), (f) => layKept(f, entry, turned, source, layers));
  frame.version++;
  frame.kept = frame.version;
}

// ---- what goes up on save -----------------------------------------------

// The frame's work as the server takes it (model/layers.ts workOf): read off the pixels, not the
// ops in force: the history is capped, so an old erase can have left it while its op is long gone,
// and undoing back to the start must still send nothing. Null when nothing was done to the frame.
// The size preview sends the whole set's hand work after every change, so what one frame came to
// is kept until its version moves on (every finished op bumps it).
function exportFrame(frame: Frame): FrameWork | null {
  if (frame.exported && frame.exported.version === frame.version) return frame.exported.entry;
  const entry = workOf(frame);
  frame.exported = { version: frame.version, entry };
  return entry;
}

type DirtyWork = {
  frames: Record<number, FrameWork | null>;
  versions: Map<Frame, number>;
  layout: Schema<"EditLayout"> | null;
  layoutVersion: number;
};

// The frames changed since they were last kept, as the work route takes them: null for one whose
// work is all undone. `versions` is what each was at, to mark kept once the server has them;
// `layout` is the set's when it changed since it was kept (else null), at `layoutVersion`.
export function dirtyWork(store: EditStore): DirtyWork {
  const frames: Record<number, FrameWork | null> = {};
  const versions = new Map<Frame, number>();
  store.frames.forEach((frame, index) => {
    if (frame.version === frame.kept) return;
    frames[index] = exportFrame(frame);
    versions.set(frame, frame.version);
  });
  const { layout } = store;
  const moved = layout.version !== layout.kept;
  return { frames, versions, layout: moved ? layoutWire(layout) : null, layoutVersion: layout.version };
}

// Every touched frame in the store, by index, as the save route wants it. The server lays these
// over the work it keeps, so a frame whose work is all undone goes blank until that is kept too.
export function exportStore(store: EditStore): Record<number, FrameWork> {
  const payload: Record<number, FrameWork> = {};
  store.frames.forEach((frame, index) => {
    const entry = exportFrame(frame);
    if (entry) payload[index] = entry;
    else if (frame.version !== frame.kept) payload[index] = { source: null, layers: [] };
  });
  return payload;
}
