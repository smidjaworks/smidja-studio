// The panel's tabs' props as the edit stage hands them (panel.tsx draws them): each tab's knobs and
// actions, the dots of the tabs holding something live, and the save foot.

import { routes } from "./routes.js";
import { bgKnobs } from "./settings.js";
import { countOf, marked } from "./anchors.js";
import { setSteps } from "./set_steps.js";
import { recolourHere } from "./colour_acts.js";
import { batchOf, compareKeyOf, frameScope, jumpAt, keyBackdrop, opaqueSource, thumbOf } from "./editor_derived.js";
import type { Editor } from "./editor.js";
import type { PanelDots, PanelFoot, PanelParts } from "./panel.js";
import type { BackgroundTabProps } from "./panel_background.js";
import type { SelectionTabProps } from "./panel_selection.js";
import type { AnchorsTabProps } from "./panel_anchors.js";
import type { StraysTabProps } from "./panel_strays.js";
import type { CanvasPart } from "./panel_canvas.js";
import type { Scope } from "./panel_parts.js";
import type { VersionsTabProps } from "./panel_versions.js";
import { t } from "../../../lib/i18n.js";
import { folderName, sizeText } from "../../../lib/format.js";

// The name "save as a new set…" offers: the set's, then what the take did (`fox-nobg`).
export function newSetName(e: Editor, suffix: string): string {
  const set = e.version ? e.version.set : folderName(e.folder);
  return `${set}-${suffix}`;
}

// A resize's suffix, as the server names a set it makes: its side, or both sides.
function sizeSuffix(e: Editor): string {
  const info = e.isResizeReady ? e.resizeInfo : null;
  if (e.settings.resize.preset === "art") return "art";
  if (!info || !info.to) return "resized";
  const [width, height] = info.to;
  return width === height ? String(width) : `${width}x${height}`;
}

function backgroundPart(e: Editor): BackgroundTabProps {
  const { settings, setSettings, frame, busy, active } = e;
  const { pointer, actions } = e.work;
  const knobs = bgKnobs(settings.bg);
  return {
    bg: settings.bg, setBg: e.setBg, busy, hasFrame: !!frame, target: batchOf(e).target, bgPreview: e.bgPreview, derives: !!e.onDerive,
    palette: pointer.framePalette, sample: e.sample,
    onTogglePreview: () => e.setBgPreview((p) => !p),
    comparing: e.comparing, onToggleCompare: () => e.setComparing((c) => !c),
    onRemove: () => actions.removeBackground(),
    backdrop: frame ? keyBackdrop(frame) : null,
    more: settings.moreKnobs, onToggleMore: () => setSettings({ moreKnobs: !settings.moreKnobs }),
    keyed: frame && !busy && opaqueSource(frame) ? (method) => routes.keyed(active, bgKnobs({ ...settings.bg, method, grid: "off" }), e.stage.revision) : null,
    thumbKey: `${active}:${!!frame}:${compareKeyOf(settings)}`,
    askRefused: frame && !busy ? () => routes.methodsRefused(active, String(knobs.color), Number(knobs.border), e.stage.revision) : null,
    refusedKey: `${active}:${!!frame}:${knobs.color}:${knobs.border}`,
    version: e.onDerive && e.version ? e.version : null,
    onNewSet: e.onDerive ? () => e.setNewSetAsk({ body: actions.removalAsked(), name: newSetName(e, "nobg") }) : null,
    MenuButton: e.MenuButton || null,
  };
}

function selectionPart(e: Editor): SelectionTabProps {
  const { settings, setSettings, frame } = e;
  const { selecting, pointer } = e.work;
  return {
    select: settings.select, setSelect: e.setSelect, how: settings.selectHow, setHow: (selectHow) => setSettings({ selectHow }),
    count: frame ? frame.selectionCount || 0 : 0, active: e.active,
    outline: e.store.outline || null, target: batchOf(e).target, hasFrame: !!frame,
    colour: settings.colour, setColour: (colour) => setSettings({ colour }), palette: pointer.framePalette, sample: e.sample,
    onSelect: selecting.selectNow, onInvert: selecting.invertSelection, onNone: selecting.dropSelection, onAct: selecting.onSelection,
    frame: frame || null, frameKey: frame ? `${e.active}:${frame.version}` : "",
  };
}

// Only where the host makes takes of the set: a clean is its next version.
function straysPart(e: Editor): StraysTabProps | null {
  if (!e.onDerive) return null;
  const { settings, setSettings, strays } = e;
  const { pointer, actions } = e.work;
  const { target, batchCount } = batchOf(e);
  return {
    strays, settings: settings.strays, setStrays: (patch) => setSettings({ strays: patch }), busy: e.busy,
    target, frameCount: batchCount, palette: pointer.framePalette, sample: e.sample,
    next: e.version ? e.version.next : null, onClean: () => { void actions.cleanStrays(strays.keep); },
    onNewSet: () => e.setNewSetAsk({ body: actions.cleanAsked(strays.keep), name: newSetName(e, "clean") }),
    MenuButton: e.MenuButton || null,
  };
}

function anchorsPart(e: Editor): AnchorsTabProps {
  const { settings, frame, frames } = e;
  return {
    held: e.held, active: e.active, size: frame ? { width: frame.width, height: frame.height } : null, anchors: settings.anchors,
    setAnchors: e.setAnchors, act: e.work.placing.anchorActs, frameCount: frames.length, MenuButton: e.MenuButton,
  };
}

// The versions tab: the host's versions, its switch (the hand work kept first, as the set bar's does)
// and its remove dialog (3B).
function versionsPart(e: Editor): VersionsTabProps {
  const { onVersion, onRemoveVersions } = e;
  return {
    held: e.versions || null, set: e.version ? e.version.set : null, busy: e.busy,
    onMakeCurrent: onVersion ? (n) => { e.kept.keepWork().then(() => onVersion(n)).catch(e.showBanner.error); } : null,
    onRemove: onRemoveVersions || null,
  };
}

// The size tab's canvas half, while the canvas tool is in hand.
function canvasPart(e: Editor): CanvasPart | null {
  if (!e.sizing.isOn) return null;
  return {
    sizing: e.sizing, frame: e.frame, anchor: e.settings.canvas.anchor, setCanvas: (canvas) => e.setSettings({ canvas }),
    busy: e.busy, onApply: e.work.applyCanvas,
  };
}

export function panelParts(e: Editor): PanelParts {
  const { settings, setSettings, frame, frames, busy } = e;
  const { actions, menus } = e.work;
  return {
    background: backgroundPart(e),
    strays: straysPart(e),
    selection: selectionPart(e),
    colours: {
      colours: e.colours, busy, frameCount: frames.length, makesSets: !!e.onRecolour, isSampling: e.sampling,
      palette: e.work.pointer.framePalette, sample: e.sample, onHere: () => { recolourHere(e); }, onNewSet: () => e.setRecolouring(true),
    },
    size: {
      source: frame ? sizeText(frame.width, frame.height) : "", resize: settings.resize, setResize: e.setResize,
      info: e.isResizeReady ? e.resizeInfo : null, frameCount: frames.length,
      derives: !!e.onDerive, ready: e.isResizeReady, busy, onResize: actions.resizeSet, thumb: thumbOf(e.store, e.active),
      next: e.version ? e.version.next : null,
      onNewSet: e.onDerive ? () => e.setNewSetAsk({ body: actions.resizeAsked(), name: newSetName(e, sizeSuffix(e)) }) : null,
      onCrop: e.onDerive ? () => e.setCropAsk({ frame: e.active }) : null,
      MenuButton: e.MenuButton || null,
      canvas: canvasPart(e), onHalf: (half) => setSettings({ tool: half === "canvas" ? "canvas" : "hand" }),
    },
    anchors: anchorsPart(e),
    versions: versionsPart(e),
    history: {
      frame: e.frame, onJump: menus.jumpHistory, steps: setSteps(e.store), onJumpAt: (targets) => jumpAt(e, targets),
    },
  };
}

// The *work on* row over the docks; none with a single frame.
export const panelScope = (e: Editor): Scope | null => (e.single || e.frames.length < 2 ? null : frameScope(e));

export function panelDots(e: Editor): PanelDots {
  const { frame } = e;
  return {
    selection: frame && frame.selection ? ["info", t("pixels selected on this frame")] : null,
    colours: e.colours.paint ? ["info", t("a look is in hand: the canvas shows it, the frames are as they were")] : null,
    // Only a set that has some: one that uses no anchors is not missing any.
    anchors: frame && marked(e.held) > 0 && countOf(e.held, "all", e.active) === 0 ? ["warn", t("this frame has no anchors")] : null,
  };
}

export function panelFoot(e: Editor): PanelFoot {
  return {
    busy: e.busy, saved: e.saved, keep: e.kept.keep, onSave: () => { void e.work.menus.save(); },
    onSheet: () => { if (e.onContinue) e.onContinue(); }, onSaveAndSheet: () => { void e.work.menus.saveAndSheet(); },
    onNewSet: e.onDerive ? () => e.setNewSetAsk({ body: { op: "edit" }, name: newSetName(e, "edit") }) : null,
    choice: e.saveChoice, MenuButton: e.MenuButton || null,
  };
}
