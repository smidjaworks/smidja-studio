// The right-click menus as the editor opens and answers them (their items are menus.tsx, what the
// items do frame_menu_acts.ts), the save and its continue, and stepping through frames and the history.

import { routes } from "./routes.js";
import type { Made } from "./routes.js";
import * as marks from "./anchors.js";
import type { Marks } from "./anchors.js";
import type * as sel from "./select.js";
import { canRedo, canUndo, exportStore, jumpTo, touched } from "./store.js";
import { resizeKnobs } from "./settings.js";
import type { EditStore } from "./store.js";
import { canvasMenu, tileMenu } from "./menus.js";
import type { CanvasActs, EditMenu, TileActs } from "./menus.js";
import { markAt, markMenu } from "./mark_menu.js";
import type { Mark, MarkActs } from "./mark_menu.js";
import { canvasActs, copyPng, markActs, shownFrame, tileActs } from "./frame_menu_acts.js";
import type { AnchorActs } from "./placing_acts.js";
import type { Measured } from "./anchors.js";
import type { PixelColour, Tool, ToolCtx } from "./tools/index.js";
import type { AnchorSettings, BgSettings, SettingsPatch } from "./settings.js";
import type { SelectionAct } from "./selecting.js";
import type { Transforming } from "./transforming.js";
import type { CropAsk } from "./crop_model.js";
import type { RightPress } from "./pointer.js";
import type { Toaster } from "../../../ui/banner.js";
import type { Live, Survey } from "./live.js";
import type { Frame, Point, Size } from "./model/types.js";
import { t } from "../../../lib/i18n.js";
import { replacedText, trimVersions, trimmedText } from "../version_keep.js";
import { removalNumber, removalOf, removeFrames } from "./remove_frames.js";
import type { SetVersionNumbers } from "./save_choice.js";

// The right-click menu up: where, and what it is on.
export type MenuAsk =
  | { on: "canvas"; at: Point; px: PixelColour | null }
  | { on: "tile"; at: Point; index: number }
  | { on: "mark"; at: Point; mark: Mark }
  | { on: "layer"; at: Point; id: string };

// The "turn by…" dialog asked for: on `indices` (null: as the keys would), or on `every` frame.
export type TurnAsk = { indices?: number[] | null; every?: boolean };

export type MenusEnv = {
  actualSize: (frame: Size | null | undefined) => void;
  anchorActs: AnchorActs;
  busy: boolean;
  checkAll: () => void;
  checked: Set<number>;
  colourAt: (p: Point) => PixelColour | null;
  ctx: ToolCtx;
  currentMarks: () => Marks;
  dropSelection: () => void;
  effectiveTool: () => string;
  finishOps: (frames: Frame[]) => void;
  fit: (frame: Size | null | undefined) => void;
  frame: Frame | null;
  frameIndices: () => number[];
  frames: { index: number }[];
  held: Marks;
  invertSelection: () => void;
  keepWork: () => Promise<void>;
  live: Live;
  onContinue?: (() => void) | null;
  onDerive?: unknown;
  onSaved?: (() => void) | null;
  onSelection: (kind: SelectionAct) => void;
  pickSelection: (pick: (frame: Frame) => Uint8Array, how: sel.How) => void;
  redo: () => void;
  removeBackground: (patch?: Partial<BgSettings>, only?: number[] | null) => Promise<void>;
  saved: boolean;
  setActive: StateSetter<number>;
  setAnchors: (patch: Partial<AnchorSettings>) => void;
  setBg: (patch: Partial<BgSettings>) => void;
  setBusy: StateSetter<boolean>;
  setChecked: StateSetter<Set<number>>;
  setHeld: (next: Marks) => void;
  setMenu: StateSetter<MenuAsk | null>;
  setSaved: StateSetter<boolean>;
  setSettings: (patch: SettingsPatch) => void;
  showBanner: Toaster;
  snapshot: () => void;
  stage: { revision: string };
  store: EditStore;
  survey: Survey | null;
  surveyed: (index: number) => Measured | null;
  undo: () => void;
  // Made after this, reached at call time.
  late: () => {
    chosenTool: Tool; toggleChecked: (index: number) => void; transforming: Transforming; askTurn: (ask: TurnAsk) => void;
    askCrop: (ask: CropAsk) => void;
    askRemove: (indices: number[]) => void;
  };
  // The open set's version numbers and versions, from a host that keeps versions (a removal saves one).
  version?: SetVersionNumbers | null;
  versions?: Answer<"getVersions"> | null;
};

export type MenuActs = CanvasActs & TileActs & MarkActs;

export type Menus = {
  menuActs: MenuActs;
  openFrameMenu: (press: RightPress) => void;
  copyPng: (index: number) => Promise<void>;
  menuProps: (menu: MenuAsk) => EditMenu;
  jumpHistory: (cursor: number) => void;
  stepFrame: (delta: number) => void;
  // `made`: what the page laid on the frames for this save, which the version says (the background tab).
  save: (made?: Made | null) => Promise<boolean>;
  saveAndContinue: () => Promise<void>;
  // Frames taken out of the set as its next version (remove_frames.ts); a refusal is thrown.
  removeFrames: (indices: number[]) => Promise<void>;
};

const pct = (share: number): string => `${Math.round(share * 100)}%`;

// A right click on the frame: the menu of the mark under it while the marks show, else the frame's.
function openFrameMenu(env: MenusEnv, right: RightPress): void {
  const { live } = env;
  const at = { x: right.x, y: right.y };
  if (right.p && (env.effectiveTool() === "anchors" || live.current.marksShown)) {
    const mark = markAt(marks.entryOf(env.currentMarks(), live.current.active), right.p, live.current.zoom);
    if (mark) {
      env.setAnchors(mark.kind === "point" ? { place: "point", point: mark.name } : { place: mark.kind });
      env.setMenu({ on: "mark", at, mark });
      return;
    }
  }
  env.setMenu({ on: "canvas", at, px: right.p ? env.colourAt(right.p) : null });
}

function canvasMenuOf(env: MenusEnv, px: PixelColour | null, acts: MenuActs): EditMenu {
  const f = shownFrame(env);
  const set = env.live.current.settings;
  const own = env.late().chosenTool.history;
  return canvasMenu({
    px, selected: !!(f && f.selection), keyed: set.bg.method !== "checker" && set.bg.method !== "outline",
    colour: set.colour, canUndo: canUndo(f) || (!!own && own.can(env.ctx, -1)),
    canRedo: canRedo(f) || (!!own && own.can(env.ctx, 1)), grid: set.pixelGrid, hasFrame: !!f,
  }, acts);
}

// The version a removal saves, or null where the host keeps none (a frame is not removed there).
const removalSaves = (env: MenusEnv): number | null =>
  (env.onDerive && env.version ? removalNumber(env.versions, env.version.next) : null);

function menuProps(env: MenusEnv, menu: MenuAsk, acts: MenuActs): EditMenu {
  const active = env.live.current.active;
  const { checked } = env;
  if (menu.on === "tile") {
    const held = env.currentMarks();
    return tileMenu({
      index: menu.index, count: env.frames.length, checked: checked.has(menu.index),
      carries: !!held.frames[menu.index], hasPrevious: !!held.frames[menu.index - 1],
      touched: touched(env.store.frames.get(menu.index)), busy: env.busy, checkedCount: checked.size,
      checkedFrames: removalOf(menu.index, checked), saves: removalSaves(env),
    }, acts);
  }
  if (menu.on === "mark") {
    const measured = env.surveyed(active);
    return markMenu({
      mark: menu.mark, index: active, count: env.frames.length,
      checkedOthers: [...checked].filter((i) => i !== active).sort((x, y) => x - y),
      foot: measured ? measured.foot + 1 : null,
    }, acts);
  }
  return canvasMenuOf(env, menu.on === "canvas" ? menu.px : null, acts);
}

// What the save wrote, as the banner says it.
function savedText(data: Answer<"saveCutouts">): string {
  const resize = data.resize;
  const to = resize ? resize.to! : []; // a resize says the size it saved at
  const words = { output: data.output, n: data.written, keyed: data.keyed, edited: data.edited, cleared: pct(data.cleared) };
  const text = resize
    ? t("written to {output} ({n} images, {keyed} keyed, {edited} edited by hand, {cleared} cleared, at {size} ({resample}))",
      { ...words, size: `${to[0]}×${to[1]}`, resample: resize.resample_used })
    : t("written to {output} ({n} images, {keyed} keyed, {edited} edited by hand, {cleared} cleared)", words);
  return text + (resize && resize.note ? `. ${resize.note}` : "");
}

// The toast after a save: what was written (or the version made), what its `replace` came to, and
// how many older versions the keep-the-newest switch removed (version_keep.ts).
function savedLine(data: Answer<"saveCutouts">, made: Made | null, trimmed: number): string {
  const head = made ? t("background removed, saved as v{n}", { n: data.version.n })
    : data.replaced ? t("saved v{n}", { n: data.version.n }) : savedText(data);
  return [head, data.replaced ? replacedText(data.replaced) : "", trimmedText(trimmed)].filter(Boolean).join(" · ");
}

async function save(env: MenusEnv, made: Made | null = null): Promise<boolean> {
  const { live, store, held } = env;
  env.setBusy(true);
  try {
    await env.keepWork();
    const size = env.onDerive ? null : resizeKnobs(live.current.settings.resize);
    const withMarks = !marks.isEmpty(held) || store.anchored;
    const anchorBody = withMarks ? marks.toServer(held, env.survey, live.current.settings.anchors.follow) : null;
    // A host that keeps versions: the save replaces the current when the "…" says so (3A).
    const replace = !!env.onDerive && live.current.replace;
    const data: Answer<"saveCutouts"> = await routes.save(exportStore(store), size, env.stage.revision, anchorBody, made, replace);
    store.anchored = !marks.isEmpty(held);
    const trimmed = env.onDerive ? await trimVersions() : 0;
    env.showBanner.done(savedLine(data, made, trimmed));
    store.saved = true;
    env.setSaved(true);
    if (env.onSaved) env.onSaved();
    return true;
  } catch (error) {
    env.showBanner.error(error as Error); // whatever the save throws is shown as it is
    return false;
  } finally {
    env.setBusy(false);
  }
}

export function makeMenus(env: MenusEnv): Menus {
  const { frame, live } = env;
  const menuActs: MenuActs = { ...canvasActs(env), ...tileActs(env), ...markActs(env) };
  return {
    menuActs,
    openFrameMenu: (right) => openFrameMenu(env, right),
    copyPng: (index) => copyPng(env, index),
    menuProps: (menu) => menuProps(env, menu, menuActs),
    jumpHistory: (cursor) => {
      if (!frame) return;
      jumpTo(frame, cursor);
      env.finishOps([frame]);
    },
    stepFrame: (delta) => {
      const n = live.current.frames.length;
      if (!n) return;
      env.setActive((a) => (a + delta + n) % n);
    },
    save: (made) => save(env, made),
    removeFrames: (indices) => removeFrames(env, indices),
    // One button, two presses: the first saves and says what was written,
    // the second moves on -- a re-save would only be refused anyway.
    saveAndContinue: async () => {
      if (env.saved) {
        if (env.onContinue) env.onContinue();
      } else {
        await save(env);
      }
    },
  };
}
