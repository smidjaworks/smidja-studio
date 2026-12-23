// The canvas tool (canvas 2026-12-23, A): the set's canvas made larger or cut by hand. A drag on an
// edge or a corner pulls it (alt: the opposite one too), a drag inside moves the canvas over the
// picture; Enter sets it on every frame, Esc drops it. Its numbers are the size tab's (panel_canvas.tsx),
// its work canvas_sizing.ts's, reached through `ctx.canvas`.

import type { JSX } from "preact";
import { t, tn, w } from "../../../../lib/i18n.js";
import { sizeText } from "../../../../lib/format.js";
import { IconCanvas } from "../../../../ui/icons.js";
import { draggedSides, gripAt } from "../model/canvas.js";
import type { Room } from "../model/canvas.js";
import { inWords } from "../anchors.js";
import { Pills } from "../pills.js";
import type { CanvasSettings } from "../settings.js";
import type { CanvasBar, Tool, ToolOptionsProps } from "./types.js";

// How near an edge a press takes hold of it, in screen pixels.
const REACH = 8;
const SNAPS: [string, string][] = [["off", w("off")], ["8", "8"], ["16", "16"], ["32", "32"]];

function RoomPills({ canvas }: { canvas: CanvasBar }): JSX.Element {
  const { room, backdrop, setRoom } = canvas.sizing;
  return (
    <>
      <span class="option-label">{t("new room")}</span>
      <Pills<Room> value={room} onPick={setRoom} options={[
        { value: "clear", label: t("see-through"), title: t("nothing there; for frames whose background is already out") },
        { value: "backdrop", label: t("backdrop"), disabled: !backdrop, title: backdrop ? t("the colour at the frame's edge") : t("this frame's edge is see-through") },
      ]} />
    </>
  );
}

function CanvasOptions({ settings, setSettings, canvas }: ToolOptionsProps): JSX.Element | null {
  if (!canvas) return null;
  const { size, isPending, frameCount, cancel } = canvas.sizing;
  const set = (patch: Partial<CanvasSettings>) => setSettings({ canvas: patch });
  const to = sizeText(size.width, size.height);
  return (
    <>
      <span class="option-label" title={t("a dragged side ends on a multiple of this")}>{t("sides land on")}</span>
      <Pills value={settings.canvas.snap} options={inWords(SNAPS)} onPick={(snap) => set({ snap })} />
      <RoomPills canvas={canvas} />
      {isPending && (
        <>
          <span class="vsep"></span>
          <span class="canvas-to">{canvas.from} → {to}</span>
          <button type="button" class="btn tonal small" disabled={canvas.busy} onClick={canvas.apply}>
            {frameCount > 1 ? tn(frameCount, "set the canvas on {n} frame", "set the canvas on {n} frames") : t("set the canvas")}</button>
          <button type="button" class="btn text small" onClick={cancel}>{t("cancel")}</button>
        </>
      )}
    </>
  );
}

const canvas: Tool = {
  id: "canvas",
  label: w("canvas size"),
  Icon: IconCanvas,
  hint: w("canvas size: drag an edge out for room, in to cut; alt moves both sides"),
  viewClass: "canvasing",
  Options: CanvasOptions,
  down(ctx, event, p) {
    const frame = ctx.doc.frame();
    if (!frame) return null;
    const from = ctx.canvas.sides();
    const grip = gripAt(frame, from, p.x, p.y, REACH / ctx.view.zoom());
    if (!grip) return null;
    ctx.view.capture(event);
    return {
      move(sample) {
        const q = ctx.view.pixelAt(sample);
        const snap = Number(ctx.settings.get().canvas.snap) || 0;
        ctx.canvas.setSides(draggedSides(frame, from, grip, q.x - p.x, q.y - p.y, snap, sample.altKey));
      },
      end() {},
    };
  },
  onKey(ctx, event, key) {
    if ((key !== "enter" && key !== "escape") || !ctx.canvas.pending()) return false;
    event.preventDefault();
    if (key === "enter") ctx.canvas.apply();
    else ctx.canvas.cancel();
    return true;
  },
};

export default canvas;
