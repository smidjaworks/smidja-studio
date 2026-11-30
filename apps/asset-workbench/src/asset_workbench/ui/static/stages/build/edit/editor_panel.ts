// The panel's tabs' props as the edit stage hands them (panel.tsx draws them): each tab's knobs and
// actions, the dots of the tabs holding something live, and the save foot.

import { routes } from "./routes.js";
import { bgKnobs } from "./settings.js";
import { APPLY, countOf } from "./anchors.js";
import { touched } from "./store.js";
import { setSteps } from "./set_steps.js";
import { recolourHere } from "./colour_acts.js";
import { batchOf, canStep, cleanedOf, compareKeyOf, frameScope, jumpAt, opaqueSource, thumbOf } from "./editor_derived.js";
import type { Editor } from "./editor.js";
import type { PanelDots, PanelFoot, PanelParts } from "./panel.js";
import type { BackgroundTabProps } from "./panel_background.js";
import type { SelectionTabProps } from "./panel_selection.js";
import type { AnchorsTabProps } from "./panel_anchors.js";
import type { FramesTabProps } from "./panel_frames.js";
import type { VersionsTabProps } from "./panel_versions.js";
import { t, tw } from "../../../lib/i18n.js";
import { folderName } from "../../../lib/format.js";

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
    palette: pointer.framePalette, sample: e.sample, scope: frameScope(e),
    onTogglePreview: () => e.setBgPreview((p) => !p),
    comparing: e.comparing, onToggleCompare: () => e.setComparing((c) => !c),
    onRemove: () => actions.removeBackground(),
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
    outline: e.store.outline || null, target: batchOf(e).target, hasFrame: !!frame, scope: frameScope(e),
    colour: settings.colour, setColour: (colour) => setSettings({ colour }), palette: pointer.framePalette, sample: e.sample,
    onSelect: selecting.selectNow, onInvert: selecting.invertSelection, onNone: selecting.dropSelection, onAct: selecting.onSelection,
    frame: frame || null, frameKey: frame ? `${e.active}:${frame.version}` : "",
  };
}

function anchorsPart(e: Editor): AnchorsTabProps {
  const { settings, frame, frames, checked } = e;
  return {
    held: e.held, active: e.active, size: frame ? { width: frame.width, height: frame.height } : null, anchors: settings.anchors,
    setAnchors: e.setAnchors, act: e.work.placing.anchorActs, frameCount: frames.length, MenuButton: e.MenuButton,
    scope: {
      label: t("place marks on"), lead: t("on"), value: settings.anchors.apply,
      options: APPLY.map(([key, text]) => [key, key === "checked" ? t("checked {n}", { n: checked.size }) : key === "all" ? t("all {n}", { n: frames.length }) : tw(text)]),
      onChange: (apply) => e.setAnchors({ apply }),
    },
  };
}

function framesPart(e: Editor): FramesTabProps {
  const { frames, checked, setChecked } = e;
  const cleaned = cleanedOf(e.store);
  return {
    frames, cleaned, checked, active: e.active, thumbOf: (index) => thumbOf(e.store, index), onToggle: e.work.toggleChecked,
    onCheckAll: e.work.pointer.checkAll, onCheckNone: () => setChecked(new Set()),
    onCheckUncleaned: () => setChecked(new Set(frames.map((f) => f.index).filter((i) => !cleaned.has(i)))),
    onResetChecked: () => [...checked].forEach((i) => e.work.menus.menuActs.resetOn(i)),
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

export function panelParts(e: Editor): PanelParts {
  const { settings, frames, busy } = e;
  const { selecting, actions, menus } = e.work;
  return {
    background: backgroundPart(e),
    selection: selectionPart(e),
    colours: {
      colours: e.colours, busy, frameCount: frames.length, makesSets: !!e.onRecolour, isSampling: e.sampling,
      palette: e.work.pointer.framePalette, sample: e.sample, onHere: () => { recolourHere(e); }, onNewSet: () => e.setRecolouring(true),
    },
    size: {
      resize: settings.resize, setResize: e.setResize, info: e.isResizeReady ? e.resizeInfo : null, frameCount: frames.length,
      derives: !!e.onDerive, ready: e.isResizeReady, busy, onResize: actions.resizeSet, thumb: thumbOf(e.store, e.active),
      next: e.version ? e.version.next : null,
      onNewSet: e.onDerive ? () => e.setNewSetAsk({ body: actions.resizeAsked(), name: newSetName(e, sizeSuffix(e)) }) : null,
      onCrop: e.onDerive ? () => e.setCropAsk({ frame: e.active }) : null,
      MenuButton: e.MenuButton || null,
    },
    anchors: anchorsPart(e),
    frames: framesPart(e),
    versions: versionsPart(e),
    history: {
      frame: e.frame, onJump: menus.jumpHistory, steps: setSteps(e.store), onJumpAt: (targets) => jumpAt(e, targets),
      onUndo: selecting.undo, onRedo: selecting.redo, canUndo: canStep(e, -1), canRedo: canStep(e, 1),
    },
  };
}

export function panelDots(e: Editor): PanelDots {
  const { frame } = e;
  return {
    selection: frame && frame.selection ? ["info", t("pixels selected on this frame")] : null,
    colours: e.colours.paint ? ["info", t("a look is in hand: the canvas shows it, the frames are as they were")] : null,
    anchors: frame && countOf(e.held, "all", e.active) === 0 ? ["warn", t("this frame has no anchors")] : null,
  };
}

export function panelFoot(e: Editor): PanelFoot {
  return {
    canReset: touched(e.frame), onReset: e.work.selecting.reset, busy: e.busy, saved: e.saved, keep: e.kept.keep,
    onSaveAndContinue: e.work.menus.saveAndContinue, choice: e.saveChoice, MenuButton: e.MenuButton || null,
  };
}
