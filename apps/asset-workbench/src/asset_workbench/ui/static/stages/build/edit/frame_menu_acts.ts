// What the right-click menus' items do (frame_menus.ts opens the menus and answers them with
// these): the frame's, a filmstrip tile's and a mark's, and copying a frame as a PNG.

import { getBlob } from "../api.js";
import { routes } from "./routes.js";
import { fullRect } from "./pixels.js";
import { composite } from "./model/layers.js";
import * as marks from "./anchors.js";
import type { MarkKind, Marks } from "./anchors.js";
import * as sel from "./select.js";
import { resetFrame } from "./store.js";
import { SPECS } from "./model/transform.js";
import type { CanvasActs, TileActs } from "./menus.js";
import type { MarkActs } from "./mark_menu.js";
import type { MenusEnv } from "./frame_menus.js";
import type { Frame } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

// The frame on show.
export const shownFrame = (env: MenusEnv): Frame | undefined => env.store.frames.get(env.live.current.active);

export function canvasActs(env: MenusEnv): CanvasActs {
  const { live, pickSelection, setSettings } = env;
  const late = env.late;
  return {
    useColour: (colour) => setSettings({ colour }),
    keyOut: (colour) => {
      const patch = { mode: "colour", colour };
      env.setBg(patch);
      env.removeBackground(patch);
    },
    selectColour: (px, contiguous) =>
      pickSelection((f) => sel.wandSelection(f, px.x, px.y, live.current.settings.tolerance, contiguous), "replace"),
    selectSprite: () => pickSelection((f) => sel.opaqueSelection(f), "replace"),
    selectEdge: () => pickSelection((f) => sel.selectBy(f, { ...live.current.settings.select, mode: "band", width: 1 }).selection, "replace"),
    onSelection: env.onSelection,
    invert: env.invertSelection,
    deselect: env.dropSelection,
    undo: env.undo,
    redo: env.redo,
    actualSize: () => env.actualSize(shownFrame(env)),
    fit: () => env.fit(shownFrame(env)),
    toggleGrid: () => setSettings({ pixelGrid: !live.current.settings.pixelGrid }),
    // The transform's (transforming.ts): as its keys do it; "turn by…" on `indices`, on the
    // checked (`checkedOnes`), or as the keys would.
    transform: (spec) => late().transforming.byKey(spec),
    turnBy: (indices, checkedOnes = false) => late().askTurn({ indices: checkedOnes ? [...live.current.checked] : indices }),
    turnEvery: () => late().askTurn({ every: true }),
  };
}

// A marks change as one step of the marks' own undo.
const changeMarks = (env: MenusEnv, change: (held: Marks) => Marks): void => {
  env.snapshot();
  env.setHeld(change(env.currentMarks()));
};

// The filmstrip's.
export function tileActs(env: MenusEnv): TileActs {
  const { live } = env;
  const late = env.late;
  return {
    toggleChecked: (index) => late().toggleChecked(index),
    checkFrom: (index) => env.setChecked((was) => new Set([...was, ...live.current.frames.map((f) => f.index).filter((i) => i >= index)])),
    checkAll: env.checkAll,
    uncheckAll: () => env.setChecked(new Set()),
    copyAnchors: (from, to) => changeMarks(env, (held) => marks.copyFrom(held, from, to)),
    clearAnchors: (index) => changeMarks(env, (held) => marks.clearKind(held, "all", [index])),
    removeOn: (index) => env.removeBackground({}, [index]),
    resetOn: (indices) => {
      const held = indices.map((index) => env.store.frames.get(index)).filter((f): f is Frame => !!f);
      held.forEach(resetFrame);
      if (held.length) env.finishOps(held);
    },
    // A flip of the checked or of one tile.
    flipChecked: () => late().transforming.apply(SPECS.flipX, "frame", [...live.current.checked]),
    flipOn: (index) => late().transforming.apply(SPECS.flipX, "frame", [index]),
    turnBy: (indices, checkedOnes = false) => late().askTurn({ indices: checkedOnes ? [...live.current.checked] : indices }),
    cropFrom: env.onDerive ? (index) => late().askCrop({ frame: index }) : null,
    copyPng: (index) => copyPng(env, index),
    askRemove: (indices) => late().askRemove(indices),
  };
}

// A mark's.
export function markActs(env: MenusEnv): MarkActs {
  const { live } = env;
  return {
    copyMark: ({ kind, name, value }, indices) => {
      const active = live.current.active;
      changeMarks(env, (held) => marks.place(held, (indices || env.frameIndices()).filter((i) => i !== active), kind, value, name));
    },
    setMark: ({ kind, name }, value) => changeMarks(env, (held) => marks.place(held, [live.current.active], kind, value, name)),
    convex: (kind: MarkKind) => env.anchorActs.makeConvex(kind),
    deleteMark: ({ kind, name }) => changeMarks(env, (held) => marks.clear(held, [live.current.active], kind, name)),
  };
}

// A held frame as it shows, as a PNG.
async function pngOf(f: Frame): Promise<Blob> {
  const c = document.createElement("canvas");
  c.width = f.width;
  c.height = f.height;
  const g = c.getContext("2d")!; // a fresh canvas always gives a 2d context
  const out = g.createImageData(f.width, f.height);
  composite(f, out, fullRect(f));
  g.putImageData(out, 0, 0);
  return (await new Promise<Blob | null>((done) => c.toBlob(done, "image/png"))) as Blob; // null only for an empty canvas, which the clipboard then refuses
}

// A frame as it shows, on the clipboard as a PNG; the server's copy of one not opened yet.
export async function copyPng(env: MenusEnv, index: number): Promise<void> {
  try {
    const f = env.store.frames.get(index);
    const blob = f ? await pngOf(f) : await getBlob(routes.sourceUrl(index, null, env.store.revision));
    await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
    env.showBanner.done(t("copied frame {n} as a PNG", { n: index + 1 }));
  } catch (error) {
    env.showBanner.error(t("could not copy the frame: {why}", { why: (error as Error).message || String(error) })); // the clipboard refuses with a DOMException
  }
}
