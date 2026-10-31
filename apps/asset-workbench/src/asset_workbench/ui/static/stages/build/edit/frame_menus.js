"use strict";

// The right-click menus as the editor opens and answers them (their items are menus.js), the save/n// and its continue, copying a frame as a PNG and stepping through frames and the history.

import * as api from "../api.js";
import { fullRect } from "./pixels.js";
import { composite } from "./model/layers.js";
import * as marks from "./anchors.js";
import * as sel from "./select.js";
import {
  canRedo,
  canUndo,
  exportStore,
  jumpTo,
  resetFrame,
  resizeKnobs,
  touched,
} from "./store.js";
import { canvasMenu, markAt, markMenu, tileMenu } from "./menus.js";
import { SPECS } from "./model/transform.js";

function pct(share) {
  return `${Math.round(share * 100)}%`;
}

export function makeMenus(env) {
  const { active, actualSize, anchorActs, busy, canvas, checkAll, checked, colourAt, ctx, currentMarks, dropSelection, effectiveTool, finishOps, fit, frame, frameIndices, frames, held, invertSelection, keepWork, live, onContinue, onDerive, onSaved, onSelection, pickSelection, redo, removeBackground, saved, setActive, setAnchors, setBg, setBusy, setChecked, setHeld, setMenu, setSaved, setSettings, settings, showBanner, snapshot, stage, store, survey, surveyed, undo } = env;
  const late = env.late;

  const menuActs = {
    useColour: (colour) => setSettings({ colour }),
    keyOut: (colour) => {
      const patch = { mode: "colour", colour };
      setBg(patch);
      removeBackground(patch);
    },
    selectColour: (px, contiguous) =>
      pickSelection((f) => sel.wandSelection(f, px.x, px.y, live.current.settings.tolerance, contiguous), "replace"),
    selectSprite: () => pickSelection((f) => sel.opaqueSelection(f), "replace"),
    selectEdge: () => pickSelection((f) => sel.selectBy(f, { ...live.current.settings.select, mode: "band", width: 1 }).selection, "replace"),
    onSelection,
    invert: invertSelection,
    deselect: dropSelection,
    undo,
    redo,
    actualSize: () => actualSize(store.frames.get(live.current.active)),
    fit: () => fit(store.frames.get(live.current.active)),
    toggleGrid: () => setSettings({ pixelGrid: !live.current.settings.pixelGrid }),
    // The filmstrip's
    toggleChecked: (index) => late().toggleChecked(index),
    checkFrom: (index) => setChecked((was) => new Set([...was, ...live.current.frames.map((f) => f.index).filter((i) => i >= index)])),
    checkAll,
    copyAnchors: (from, to) => {
      snapshot();
      setHeld(marks.copyFrom(currentMarks(), from, to));
    },
    clearAnchors: (index) => {
      snapshot();
      setHeld(marks.clearKind(currentMarks(), "all", [index]));
    },
    removeOn: (index) => removeBackground({}, [index]),
    // The transform's (transforming.js): as its keys do it; a flip of the checked or of one tile;
    // "turn by…" on `indices`, on the checked (`checkedOnes`), or as the keys would.
    transform: (spec) => late().transforming.byKey(spec),
    flipChecked: () => late().transforming.apply(SPECS.flipX, "frame", [...live.current.checked]),
    flipOn: (index) => late().transforming.apply(SPECS.flipX, "frame", [index]),
    turnBy: (indices, checkedOnes = false) => late().askTurn({ indices: checkedOnes ? [...live.current.checked] : indices }),
    turnEvery: () => late().askTurn({ every: true }),
    resetOn: (index) => {
      const f = store.frames.get(index);
      if (!f) return;
      resetFrame(f);
      finishOps([f]);
    },
    copyPng: (index) => copyPng(index),
    // A mark's
    copyMark: ({ kind, name, value }, indices) => {
      const a = live.current.active;
      snapshot();
      setHeld(marks.place(currentMarks(), (indices || frameIndices()).filter((i) => i !== a), kind, value, name));
    },
    setMark: ({ kind, name }, value) => {
      snapshot();
      setHeld(marks.place(currentMarks(), [live.current.active], kind, value, name));
    },
    convex: (kind) => anchorActs.makeConvex(kind),
    deleteMark: ({ kind, name }) => {
      snapshot();
      setHeld(marks.clear(currentMarks(), [live.current.active], kind, name));
    },
  };

  // A right click on the frame: the menu of the mark under it while the marks show, else the frame's.
  function openFrameMenu(right) {
    const at = { x: right.x, y: right.y };
    const { settings: s, active: a } = live.current;
    if (right.p && (effectiveTool() === "anchors" || s.section === "anchors")) {
      const mark = markAt(marks.entryOf(currentMarks(), a), right.p, live.current.zoom);
      if (mark) {
        setAnchors(mark.kind === "point" ? { place: "point", point: mark.name } : { place: mark.kind });
        setMenu({ on: "mark", at, mark });
        return;
      }
    }
    setMenu({ on: "canvas", at, px: right.p ? colourAt(right.p) : null });
  }

  // A frame as it shows, on the clipboard as a PNG; the server's copy of one not opened yet.
  async function copyPng(index) {
    try {
      const f = store.frames.get(index);
      let blob;
      if (f) {
        const c = document.createElement("canvas");
        c.width = f.width;
        c.height = f.height;
        const g = c.getContext("2d");
        const out = g.createImageData(f.width, f.height);
        composite(f, out, fullRect(f));
        g.putImageData(out, 0, 0);
        blob = await new Promise((done) => c.toBlob(done, "image/png"));
      } else {
        blob = await (await fetch(api.edit.sourceUrl(index, null, store.revision))).blob();
      }
      await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
      showBanner.done(`copied frame ${index + 1} as a PNG`);
    } catch (error) {
      showBanner.error("could not copy the frame: " + (error.message || error));
    }
  }

  function menuProps(m) {
    const a = live.current.active;
    if (m.on === "tile") {
      const held = currentMarks();
      return tileMenu({
        index: m.index, count: frames.length, checked: checked.has(m.index),
        carries: !!held.frames[m.index], hasPrevious: !!held.frames[m.index - 1],
        touched: touched(store.frames.get(m.index)), busy, checkedCount: checked.size,
      }, menuActs);
    }
    if (m.on === "mark") {
      const s = surveyed(a);
      return markMenu({
        mark: m.mark, index: a, count: frames.length,
        checkedOthers: [...checked].filter((i) => i !== a).sort((x, y) => x - y),
        foot: s ? s.foot + 1 : null,
      }, menuActs);
    }
    const f = store.frames.get(a);
    const s = live.current.settings;
    return canvasMenu({
      px: m.px, selected: !!(f && f.selection), keyed: s.bg.method !== "checker" && s.bg.method !== "outline",
      colour: s.colour, canUndo: canUndo(f) || (!!late().chosenTool.history && late().chosenTool.history.can(ctx, -1)),
      canRedo: canRedo(f) || (!!late().chosenTool.history && late().chosenTool.history.can(ctx, 1)), grid: s.pixelGrid, hasFrame: !!f,
    }, menuActs);
  }

  function jumpHistory(cursor) {
    if (!frame) return;
    jumpTo(frame, cursor);
    finishOps([frame]);
  }

  function stepFrame(delta) {
    const n = live.current.frames.length;
    if (!n) return;
    setActive((a) => (a + delta + n) % n);
  }

  async function save() {
    setBusy(true);
    try {
      await keepWork();
      const size = onDerive ? null : resizeKnobs(live.current.settings.resize);
      const withMarks = !marks.isEmpty(held) || store.anchored;
      const anchorBody = withMarks ? marks.toServer(held, survey, live.current.settings.anchors.follow) : null;
      const data = await api.edit.save(exportStore(store), size, stage.revision, anchorBody);
      store.anchored = !marks.isEmpty(held);
      const sized = data.resize ? `, at ${data.resize.to[0]}×${data.resize.to[1]} (${data.resize.resample_used})` : "";
      showBanner.done(
        `written to ${data.output} (${data.written} images, ${data.keyed} keyed, ` +
          `${data.edited} edited by hand, ${pct(data.cleared)} cleared${sized})` +
          (data.resize && data.resize.note ? `. ${data.resize.note}` : "")
      );
      store.saved = true;
      setSaved(true);
      if (onSaved) onSaved();
      return true;
    } catch (error) {
      showBanner.error(error);
      return false;
    } finally {
      setBusy(false);
    }
  }

  // One button, two presses: the first saves and says what was written,
  // the second moves on -- a re-save would only be refused anyway.
  async function saveAndContinue() {
    if (saved) {
      if (onContinue) onContinue();
    } else {
      await save();
    }
  }

  return { menuActs, openFrameMenu, copyPng, menuProps, jumpHistory, stepFrame, save, saveAndContinue };
}
