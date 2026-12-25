// What the edit stage does as it renders: load the set and the frames it works on, draw the frame
// on the canvas, ask the server for the set at its saved size and for the character's heights, and
// open the normalise dialog when it is asked for.

import { useEffect, useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { remember, remembered } from "../stage_hooks.js";
import { routes } from "./routes.js";
import * as marks from "./anchors.js";
import { fullRect, unionRect } from "./pixels.js";
import { composite } from "./model/layers.js";
import { slotOf } from "./model/layout.js";
import { ensureLoaded, exportStore, isLeftBehind } from "./store.js";
import { normaliseKnobs } from "./settings.js";
import type { ResizeKnobs } from "./settings.js";
import type { EditorState } from "./editor_state.js";
import type { Frame, Rect, Size } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

// The set's frames and its marks, read once.
export function useSetLoad(s: EditorState): void {
  useEffect(() => {
    routes
      .frames()
      .then((data) => {
        if (!s.store.anchors) {
          s.store.anchors = marks.fromServer(data.anchors, data.frames);
          s.store.anchored = !marks.isEmpty(s.store.anchors);
        }
        s.setFrames(data.frames);
      })
      .catch((error: Error) => s.showBanner.error(error));
  }, []);
}

// The active frame: load it, fit it the first time its size is seen, once the frames are listed:
// before that the filmstrip has no height and the picture would run under it. A partial batch is
// kept, so the scope row's "checked" can put it back after "this frame". Checked frames are stroke
// targets, so they have to be in memory.
export function useFramesLoad(s: EditorState, fit: (frame: Size) => void): void {
  const { folder, active, checked, frames } = s;
  const tellUnlessLeft = (error: Error) => { if (!isLeftBehind(error, s.store.revision)) s.showBanner.error(error); };
  useEffect(() => {
    let cancelled = false;
    ensureLoaded(folder, active)
      .then((loaded) => {
        if (cancelled) return;
        const size = loaded.width + "x" + loaded.height;
        if (frames.length && s.fitted.current !== size) {
          s.fitted.current = size;
          fit(loaded);
        }
        s.bump();
      })
      .catch(tellUnlessLeft);
    return () => {
      cancelled = true;
    };
  }, [folder, active, frames.length > 0]);
  useEffect(() => {
    if (checked.size > 0 && checked.size < frames.length) s.lastChecked.current = checked;
  }, [checked, frames.length]);
  useEffect(() => {
    checked.forEach((index) => {
      ensureLoaded(folder, index).then(s.bump).catch(tellUnlessLeft);
    });
  }, [checked]);
}

// The layer drawn on its own: the one soloed (alt+click its eye), else none.
function shownAlone(s: EditorState): string | null {
  const { solo: alone } = s.live.current;
  return alone && slotOf(s.store.layout, alone) ? alone : null;
}

// The picture as it goes to the canvas: with what is laid over it (recolour's preview), unless a
// layer is shown on its own.
function shownPicture(s: EditorState, rect: Rect): ImageData {
  const display = s.display.current!; // drawn into just before
  return s.over.current && !shownAlone(s) ? s.over.current(display, rect) : display;
}

// The rect waiting to be drawn, drawn at the next frame.
function flushDraw(s: EditorState): void {
  s.raf.current = 0;
  const rect = s.dirty.current;
  s.dirty.current = null;
  const f = s.store.frames.get(s.live.current.active);
  if (!rect || !f || !s.display.current || !s.canvas.current) return;
  composite(f, s.display.current, rect, { only: shownAlone(s) });
  s.canvas.current.getContext("2d")!.putImageData(shownPicture(s, rect), 0, 0, rect.x, rect.y, rect.w, rect.h); // a canvas always gives a 2d context
}

export function markDirty(s: EditorState, rect: Rect): void {
  s.dirty.current = unionRect(s.dirty.current, rect);
  if (!s.raf.current) s.raf.current = requestAnimationFrame(() => flushDraw(s));
}

// Draw the whole active frame whenever something other than a stroke
// changed it; strokes draw their own dirty rects as they go. Closing
// compare mounts a fresh canvas, which needs drawing too. `overStamp` changes with what is laid
// over the picture.
export function useCanvasDraw(s: EditorState, frame: Frame | null, showSaved: boolean, overStamp: string): void {
  useLayoutEffect(() => {
    const canvas = s.canvas.current;
    if (!frame || !canvas) return;
    if (canvas.width !== frame.width || canvas.height !== frame.height) {
      canvas.width = frame.width;
      canvas.height = frame.height;
    }
    const ctx = canvas.getContext("2d")!; // a canvas always gives a 2d context
    s.display.current = ctx.createImageData(frame.width, frame.height);
    composite(frame, s.display.current, fullRect(frame), { only: shownAlone(s) });
    ctx.putImageData(shownPicture(s, fullRect(frame)), 0, 0);
  }, [frame, frame && frame.version, s.solo, s.comparing, showSaved, s.tick, overStamp]);
}

// A frame whose size changes under the canvas (a turn, its undo, a grown set) keeps its middle
// where it was on screen.
export function useKeepCentre(s: EditorState, frame: Frame | null): void {
  const shownSize = useRef<{ active: number; w: number; h: number } | null>(null);
  const { active, zoom } = s;
  useLayoutEffect(() => {
    if (!frame) return;
    const was = shownSize.current;
    shownSize.current = { active, w: frame.width, h: frame.height };
    if (!was || was.active !== active || (was.w === frame.width && was.h === frame.height)) return;
    s.setPan((p) => ({ x: p.x - ((frame.width - was.w) * zoom) / 2, y: p.y - ((frame.height - was.h) * zoom) / 2 }));
  }, [frame, frame && frame.width, frame && frame.height, active]);
}

// How long the work rests before the server is asked what it would be sized to, and measures it.
const RESIZE_WAIT_MS = 400;
const SURVEY_WAIT_MS = 600;

// The set as the save would size it, for the readout and the saved-size view.
// The trim box and the grid are the whole set's, so the hand work goes up with
// it; after a pause, since a stroke or a typed size comes in bursts. Not while busy, as the
// survey below; a look the page has moved past is aborted, so its answer is never asked for.
export function useResizePreview(s: EditorState, resizeNow: ResizeKnobs | null, isReady: boolean): Answer<"previewResize"> | null {
  const [resizeInfo, setResizeInfo] = useState<Answer<"previewResize"> | null>(null);
  useEffect(() => {
    if (!isReady || !s.frames.length) {
      setResizeInfo(null);
      return undefined;
    }
    if (s.busy) return undefined;
    const look = new AbortController();
    const timer = setTimeout(() => {
      routes
        .resized(s.active, exportStore(s.store), resizeNow, s.stage.revision, look.signal)
        .then((answer) => !look.signal.aborted && setResizeInfo(answer))
        .catch((error: Error) => {
          if (look.signal.aborted) return;
          setResizeInfo(null);
          s.showBanner.error(error);
        });
    }, RESIZE_WAIT_MS);
    return () => {
      look.abort();
      clearTimeout(timer);
    };
  }, [JSON.stringify(resizeNow), s.active, s.frames.length, s.tick, s.busy]);
  return resizeInfo;
}

// The character in every frame. The hand work goes up with it, since the silhouette is what
// the cut leaves; the server measures a frame once per state of its work, so only what was
// touched since the last look costs anything. After a pause, as a stroke comes in bursts.
// Not while busy: a set being made from this one changes the frames under the look, and the
// server refuses a look at the old revision (a 409), so one still on its way is aborted. A change
// the page does not see coming (another version, set or game chosen) waits for it (lib/looks.ts).
export function useSizeSurvey(s: EditorState): void {
  const { settings, standing = null } = s;
  const characterKey = JSON.stringify(normaliseKnobs(settings.character, {}, standing));
  useEffect(() => {
    if (!s.frames.length || !s.measure || s.busy) return undefined;
    const look = new AbortController();
    const timer = setTimeout(() => {
      routes
        .size(exportStore(s.store), normaliseKnobs(settings.character, {}, standing), s.stage.revision, look.signal)
        .then((answer) => !look.signal.aborted && s.setSurvey(answer))
        .catch((error: Error) => !look.signal.aborted && s.showBanner.error(error));
    }, SURVEY_WAIT_MS);
    return () => {
      look.abort();
      clearTimeout(timer);
    };
  }, [characterKey, s.frames.length, s.tick, s.measure, s.busy]);
}

// Picks saved with "normalise on save" come here once, to the dialog for them; and the set bar's
// "character size…".
export function useNormaliseAsk(s: EditorState): void {
  const { Normalise, onDerive, survey, sizeAsk = 0 } = s;
  useEffect(() => {
    if (!Normalise || !onDerive || !survey || !survey.flagged.length) return;
    if (!remembered("size.arm", { armed: false }).armed) return;
    remember("size.arm", { armed: false });
    s.setNormalising(true);
  }, [survey]);
  useEffect(() => {
    if (!sizeAsk) return;
    if (!s.measure) s.showBanner.error(t("character size is off for this set; turn on measure the character in the filmstrip's menu"));
    else if (Normalise && onDerive) s.setNormalising(true);
  }, [sizeAsk]);
}
