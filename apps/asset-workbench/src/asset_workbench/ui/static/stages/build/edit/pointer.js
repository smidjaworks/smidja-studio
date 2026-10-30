"use strict";

// The pointer on the canvas: which frame pixel it is over, what a press, a drag and a lift do with
// the tool in hand (or the hand, a right press, a pipette), the wheel's zoom, the readout chip, and
// what follows an op: new thumbs, a fresh draw and the kept work sent a moment later (keepSoon).

import { thumbOf, topColours } from "./pixels.js";
import { toolById } from "./tools/index.js";

export function makePointer(env) {
  const { active, bump, canvas, checked, cursorEl, dirty, display, effectiveTool, gesture, keepSoon, live, raf, readoutEl, readoutSwatch, readoutText, rightPress, sample, sampler, setChecked, setHover, setPan, setSaved, showBanner, store, viewport, zoomBy } = env;
  const late = env.late;

  const viewportPoint = (event) => {
    const r = viewport.current.getBoundingClientRect();
    return { x: event.clientX - r.left, y: event.clientY - r.top };
  };

  const pixelAt = (event) => {
    const r = canvas.current.getBoundingClientRect();
    const f = store.frames.get(live.current.active);
    return {
      x: ((event.clientX - r.left) / r.width) * f.width,
      y: ((event.clientY - r.top) / r.height) * f.height,
    };
  };

  // The frames a stroke or a key lands on: the active one and every
  // checked one that is loaded and the same size.
  const targetFrames = () => {
    const { active: a, checked: c } = live.current;
    const first = store.frames.get(a);
    if (!first) return [];
    const list = [first];
    c.forEach((index) => {
      const f = store.frames.get(index);
      if (f && f !== first && f.width === first.width && f.height === first.height) list.push(f);
    });
    return list;
  };

  // Read through `live`, so the keys' handler (bound once) checks the frames there are now.
  const checkAll = () => setChecked(new Set(live.current.frames.map((f) => f.index)));

  const targetIndices = () => {
    const { active: a, checked: c } = live.current;
    return [a, ...[...c].filter((i) => i !== a)];
  };

  // After an op landed on some frames: new thumbs, a fresh full draw. What was
  // saved no longer says what is on the canvas, so the button saves again.
  // The work is kept a moment later, so a burst of strokes is one send.
  const finishOps = (touchedFrames) => {
    if (store.saved) {
      store.saved = false;
      setSaved(false);
    }
    touchedFrames.forEach((f) => {
      f.version++;
      f.thumb = thumbOf(f);
    });
    keepSoon();
    if (raf.current) {
      cancelAnimationFrame(raf.current);
      raf.current = 0;
      dirty.current = null;
    }
    bump();
  };

  // The colour of the pixel under the pointer as the frame shows it; null off the frame or where
  // nothing is drawn.
  function colourAt(p) {
    const f = store.frames.get(live.current.active);
    const x = Math.floor(p.x);
    const y = Math.floor(p.y);
    if (!f || !display.current || x < 0 || y < 0 || x >= f.width || y >= f.height) return null;
    const j = (y * f.width + x) * 4;
    const d = display.current.data;
    return { x, y, alpha: d[j + 3], hex: "#" + [d[j], d[j + 1], d[j + 2]].map((v) => Math.round(v).toString(16).padStart(2, "0")).join("") };
  }

  // The chip in the corner: which pixel the pointer is on and what colour it is.
  function readPixel(event) {
    if (!readoutEl.current || !canvas.current) return;
    const at = colourAt(pixelAt(event));
    readoutEl.current.style.visibility = at ? "visible" : "hidden";
    if (!at) return;
    // The picker's shades follow the pointer; they stay where it left when it goes to the bar.
    if (effectiveTool() === "picker") setHover((was) => (was && was.x === at.x && was.y === at.y ? was : { x: at.x, y: at.y }));
    readoutSwatch.current.style.background = at.alpha ? at.hex : "transparent";
    readoutText.current.textContent = `x ${at.x} · y ${at.y} · ${at.alpha ? at.hex.slice(1) : "clear"}`;
  }

  // The frame's own colours, read as a colour picker opens.
  const framePalette = () => topColours(display.current);

  const capture = (event) => viewport.current.setPointerCapture(event.pointerId);

  // A pan: the gesture the hand returns, and the middle button's under any tool.
  const startPan = (event) => {
    const from = viewportPoint(event);
    const pan0 = live.current.pan;
    capture(event);
    return {
      move(sample) {
        const p = viewportPoint(sample);
        setPan({ x: pan0.x + (p.x - from.x), y: pan0.y + (p.y - from.y) });
      },
      end() {},
    };
  };

  const onPointerDown = (event) => {
    // The middle button pans under any tool, as in Figma.
    if (event.button === 1) {
      event.preventDefault();
      gesture.current = startPan(event);
      return;
    }
    const tool = toolById(effectiveTool());
    const loaded = !!store.frames.get(live.current.active);
    const p = loaded && canvas.current ? pixelAt(event) : null;
    if (event.button === 2) {
      rightPress.current = { x: event.clientX, y: event.clientY, p, tool, event };
      capture(event);
      return;
    }
    if (event.button !== 0) return;
    if (sampler.current) {
      takeSample(event, p);
      return;
    }
    if (!p && !tool.withoutFrame) return;
    gesture.current = tool.down(late().ctx, event, p) || null;
  };

  // A click with a colour picker's pipette armed: the pixel's colour, if it has one. No mousedown
  // follows, so the picker keeps the focus and stays open; a see-through pixel keeps it armed (the
  // press goes no further, where the picker would hear it as a press elsewhere), off the frame gives up.
  function takeSample(event, p) {
    event.preventDefault();
    const at = p && colourAt(p);
    if (at && at.alpha) {
      sampler.current.take(at.hex);
      sample(null);
    } else if (at) {
      event.stopPropagation();
      showBanner.error("that pixel is see-through; click one with a colour, or esc");
    } else {
      sampler.current.cancel();
      sample(null);
    }
  }

  const onPointerMove = (event) => {
    readPixel(event);
    const tool = toolById(effectiveTool());
    const loaded = canvas.current && store.frames.get(live.current.active);
    const right = rightPress.current;
    if (right && Math.hypot(event.clientX - right.x, event.clientY - right.y) > 3) {
      // Moved: no menu. The tool's right drag starts where the press was.
      rightPress.current = null;
      if (right.tool.rightDown && right.p) {
        gesture.current = right.tool.rightDown(late().ctx, right.event, right.p) || null;
      }
    }
    if (sampler.current && loaded && !gesture.current) {
      const at = colourAt(pixelAt(event));
      if (at && at.alpha) sampler.current.preview(at.hex);
    }
    if (cursorEl.current) {
      const p = viewportPoint(event);
      const now = live.current;
      if (tool.cursor === "pixel") {
        // The square follows the pixel the pointer is on, not the pointer.
        if (loaded) {
          const at = pixelAt(event);
          const reach = (tool.cursorSide(now.settings) - 1) >> 1;
          cursorEl.current.style.left = now.pan.x + (Math.floor(at.x) - reach) * now.zoom + "px";
          cursorEl.current.style.top = now.pan.y + (Math.floor(at.y) - reach) * now.zoom + "px";
        }
      } else {
        cursorEl.current.style.left = p.x + "px";
        cursorEl.current.style.top = p.y + "px";
      }
    }
    const going = gesture.current;
    if (going) {
      const samples = going.coalesced && event.getCoalescedEvents ? event.getCoalescedEvents() : [];
      for (const sample of samples.length ? samples : [event]) going.move(sample);
      return;
    }
    if (tool.hover && loaded) tool.hover(late().ctx, pixelAt(event));
  };

  // Up, cancelled or capture lost (which follows an up): the gesture ends once. A right press let
  // go where it was is the frame's menu.
  const onPointerUp = (event) => {
    const right = rightPress.current;
    rightPress.current = null;
    if (right && event && event.type === "pointerup") late().openFrameMenu(right);
    const going = gesture.current;
    gesture.current = null;
    if (going) going.end();
  };

  const onWheel = (event) => {
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 1.25 : 0.8, viewportPoint(event));
  };

  return { viewportPoint, pixelAt, targetFrames, checkAll, targetIndices, finishOps, colourAt, readPixel, framePalette, capture, startPan, onPointerDown, takeSample, onPointerMove, onPointerUp, onWheel };
}
