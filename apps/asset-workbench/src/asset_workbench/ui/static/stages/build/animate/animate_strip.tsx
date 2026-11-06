// The sheet strip under animate's player: every frame of the sheet, in or out of the animation,
// its own in the order it plays them. What a click means is the `mode` over the strip (sheet
// canvas, R2). "frames": clicking a frame puts it in or takes it out, an included frame's stepper
// sets how many times it plays where it stands, and an included frame drags to play elsewhere
// (`reorder`, positions in `base`). "runs": the steppers hide, a click starts a run and a second
// one ends it (`onPick`), and a click on a run's outline selects it. Either way shift-click picks a
// stretch (a dashed outline) and right-click offers to make it a run; a run is an outline round its
// tiles with the tile's ×N badge, and the selected one has the clip player's drag ends.

import type { JSX, RefObject } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "../../../vendor/hooks.module.js";
import { IconMinus, IconPlus, IconRepeat } from "../../../ui/icons.js";
import * as api from "../api.js";
import { runLabel, stripOrder } from "./animate_model.js";
import type { Picking, Repeats, Run, Seam } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";
import { Thumb } from "../../../shared/thumb.js";

type Where = { x: number; y: number };
// A run's outline (or the frames being picked, `run` -1) over the tiles, in the strip's pixels.
type Box = { key: string; run: number; left: number; width: number };
type RunEnd = "from" | "to";
type ReorderItem = { className: string; props: Record<string, any> };
export type StripReorder = { item: (at: number) => ReorderItem; held: number | null; over: number | null };

// The tile playing now scrolled to, along the strip only: the page itself stays put, and a menu
// open over it (which closes on a scroll) stays open. And where each run (and the frames being
// picked) sits over the tiles, measured once they are laid out.
function useStripBoxes(strip: RefObject<HTMLDivElement | null>, now: number, runs: Run[], picking: Picking | null): Box[] {
  const [boxes, setBoxes] = useState<Box[]>([]);
  useEffect(() => {
    const el = strip.current;
    const tile = el && el.querySelector<HTMLElement>(".tile.now");
    if (!el || !tile) return;
    const left = tile.offsetLeft - 8;
    const right = tile.offsetLeft + tile.offsetWidth + 8;
    if (left < el.scrollLeft) el.scrollLeft = left;
    else if (right > el.scrollLeft + el.clientWidth) el.scrollLeft = right - el.clientWidth;
  }, [now]);
  useLayoutEffect(() => {
    const el = strip.current;
    if (!el) return;
    const spans = runs.map((r, i) => ({ key: `run-${r.from}`, run: i, from: r.from, to: r.to }));
    if (picking) spans.push({ key: "picking", run: -1, from: picking.from, to: picking.to });
    const next: Box[] = [];
    for (const span of spans) {
      const a = el.querySelector<HTMLElement>(`.tile[data-src="${span.from}"]`);
      const b = el.querySelector<HTMLElement>(`.tile[data-src="${span.to}"]`);
      if (!a || !b) continue;
      const left = Math.min(a.offsetLeft, b.offsetLeft);
      const right = Math.max(a.offsetLeft + a.offsetWidth, b.offsetLeft + b.offsetWidth);
      next.push({ key: span.key, run: span.run, left, width: right - left });
    }
    setBoxes((old) => (JSON.stringify(old) === JSON.stringify(next) ? old : next));
  });
  return boxes;
}

// The included frame nearest the pointer, for a run's end being dragged.
function nearest(strip: HTMLElement, x: number): number | null {
  let best: { d: number; src: number } | null = null;
  for (const tile of strip.querySelectorAll<HTMLElement>(".tile.in")) {
    const r = tile.getBoundingClientRect();
    const d = Math.abs(r.left + r.width / 2 - x);
    if (!best || d < best.d) best = { d, src: Number(tile.dataset.src) };
  }
  return best && best.src;
}

// What a tile says it does, by the mode and whether it is in.
function tileTitle(src: number, inside: boolean, picksRuns: boolean, picking: Picking | null, times: number): string {
  const n = src + 1;
  if (!inside) return picksRuns ? t("frame {n}: not in the animation", { n }) : t("frame {n}: click to put it in", { n });
  if (picksRuns) {
    return picking ? t("frame {n}: click to end the run here", { n }) : t("frame {n}: click to start a run here", { n });
  }
  return t("frame {n}: in the animation, plays {times}× (click to take it out, drag to play it elsewhere, shift-click to pick a run)", { n, times });
}

type StripTileProps = {
  src: number;
  inside: boolean;
  now: boolean;
  times: number;
  steppers: boolean;
  title: string;
  it: ReorderItem;
  tabbable: boolean;
  v: string;
  onClick: (event: MouseEvent) => void;
  onContextMenu: (event: MouseEvent) => void;
  onCount: (times: number) => void;
};

// One frame of the sheet: its picture, its ×N, its number, and − / + while it is in.
function StripTile({ src, inside, now, times, steppers, title, it, tabbable, v, onClick, onContextMenu, onCount }: StripTileProps): JSX.Element {
  return (
    <div data-src={src} tabindex={tabbable ? 0 : undefined}
      class={"tile" + (inside ? " in" : " out") + (now ? " now" : "") + it.className}
      title={title}
      {...it.props}
      onClick={onClick}
      onContextMenu={onContextMenu}>
      <Thumb draggable={false} alt={"frame " + (src + 1)}
        src={api.animate.thumbUrl(src, 96, v)} />
      {inside && times > 1 ? <span class="times">×{times}</span> : null}
      <div class="bar">
        {steppers
          ? <button type="button" class="step-btn" title={t("play this frame less often")} aria-label={t("less often")} disabled={times <= 1}
              onClick={(event) => { event.stopPropagation(); onCount(times - 1); }}><IconMinus size="xs" /></button>
          : null}
        <span class="src">{src + 1}</span>
        {steppers
          ? <button type="button" class="step-btn" title={t("play this frame more often")} aria-label={t("more often")}
              onClick={(event) => { event.stopPropagation(); onCount(times + 1); }}><IconPlus size="xs" /></button>
          : null}
      </div>
    </div>
  );
}

// Where the loop jumps back to its first frame.
function SeamMark({ seam, title }: { seam: Seam; title: string }): JSX.Element {
  return (
    <div class="seam-mark" title={title}>
      <span>{t("seam")}</span><span>{seam.from + 1} → {seam.to + 1}</span>
    </div>
  );
}

// A run's ×N badge: the frames too while it is the one chosen.
function RunBadge({ run, on }: { run: Run; on: boolean }): JSX.Element {
  const label = runLabel(run.from, run.to);
  if (run.times === 0) return <><IconRepeat size="xs" />{on ? ` ${label}` : ""} {t("until the game says")}</>;
  return <>{on ? `${label} ×${run.times}` : `×${run.times}`}</>;
}

type RunBoxProps = {
  box: Box;
  run: Run | null;
  on: boolean;
  picksRuns: boolean;
  onSelectRun: (from: number) => void;
  onMenu: (src: number, where: Where) => void;
  onDragEnd: (end: RunEnd) => void;
};

// A run's outline round its tiles (or the frames being picked, dashed), and the chosen one's ends.
// Picking runs, a run's outline takes the click: it selects the run, or lets go of the one selected.
function RunBox({ box, run, on, picksRuns, onSelectRun, onMenu, onDragEnd }: RunBoxProps): JSX.Element {
  const ends: RunEnd[] = on ? ["from", "to"] : [];
  return (
    <>
      <div class={"strip-run" + (!run ? " picking" : on ? " on" : "")}
        style={`left: ${box.left - 4}px; width: ${box.width + 8}px`}
        onClick={run && picksRuns ? (e) => { if (e.target === e.currentTarget) onSelectRun(run.from); } : undefined}
        onContextMenu={run && picksRuns ? (e) => { e.preventDefault(); onMenu(run.from, { x: e.clientX, y: e.clientY }); } : undefined}
        title={run && picksRuns ? (on ? t("the run chosen: click to let go") : t("click to choose this run")) : undefined}>
        {run && <button type="button" class="times" aria-pressed={on}
          title={run.times === 0 ? t("plays until the game says: click to set it") : t("plays {n} times: click to set it", { n: run.times })}
          onClick={() => onSelectRun(run.from)}><RunBadge run={run} on={on} /></button>}
      </div>
      {ends.map((end) => <span key={`${box.key}-${end}`} class="strip-run-end"
        style={`left: ${end === "from" ? box.left - 4 : box.left + box.width + 4}px`}
        title={end === "from" ? t("drag: where the run starts") : t("drag: where the run ends")}
        onPointerDown={(e) => {
          e.preventDefault();
          (e.currentTarget.parentElement as HTMLElement).setPointerCapture(e.pointerId);
          onDragEnd(end);
        }}></span>)}
    </>
  );
}

type SheetStripProps = {
  count: number;
  base: number[];
  repeats: Repeats;
  now: number;
  mode: string;
  onToggle: (src: number) => void;
  onPick: (src: number) => void;
  onCount: (src: number, times: number) => void;
  seam: Seam | null;
  seamAfter: number | null;
  runs: Run[];
  picking: Picking | null;
  selected: number | null;
  onShiftPick: (src: number) => void;
  onMenu: (src: number, where: Where) => void;
  onSelectRun: (from: number) => void;
  onDragEnd: (run: number, end: RunEnd, src: number) => void;
  reorder: StripReorder | null;
  v: string;
};

export function SheetStrip({ count, base, repeats, now, mode, onToggle, onPick, onCount, seam, seamAfter, runs, picking, selected,
  onShiftPick, onMenu, onSelectRun, onDragEnd, reorder, v }: SheetStripProps): JSX.Element {
  const picksRuns = mode === "runs";
  const strip = useRef<HTMLDivElement | null>(null);
  const boxes = useStripBoxes(strip, now, runs, picking);
  const [dragging, setDragging] = useState<{ run: number; end: RunEnd } | null>(null);
  const countOf = (src: number) => repeats[src] || 1;
  const order = stripOrder(base, count);
  return (
    <div class={"strip sheet-strip" + (runs.length || picking ? " has-runs" : "") + (picksRuns ? " picks-runs" : "")} ref={strip}
      role="group" aria-label={t("the sheet's frames")}
      onPointerMove={(e) => {
        if (!dragging || !(e.buttons & 1) || !strip.current) return;
        const src = nearest(strip.current, e.clientX);
        if (src !== null) onDragEnd(dragging.run, dragging.end, src);
      }}
      onPointerUp={() => setDragging(null)}>
      {order.map((src) => {
        const inside = base.includes(src);
        const it = inside && reorder ? reorder.item(base.indexOf(src)) : { className: "", props: {} };
        return (
          <>
            <StripTile key={src} src={src} inside={inside} now={src === now} times={countOf(src)} steppers={inside && !picksRuns}
              title={tileTitle(src, inside, picksRuns, picking, countOf(src))} it={it} tabbable={inside && !!reorder} v={v}
              onClick={(e) => (e.shiftKey ? onShiftPick(src) : picksRuns ? onPick(src) : onToggle(src))}
              onContextMenu={(e) => { if (!inside) return; e.preventDefault(); onMenu(src, { x: e.clientX, y: e.clientY }); }}
              onCount={(times) => onCount(src, times)} />
            {seam && seamAfter === src && <SeamMark seam={seam} title={t("the loop jumps here, back to its first frame")} />}
          </>
        );
      })}
      {seam && seamAfter == null && <SeamMark seam={seam} title={t("the loop jumps here, back to the first frame")} />}
      {boxes.map((box) => {
        const run = box.run >= 0 ? runs[box.run] : null;
        return <RunBox key={box.key} box={box} run={run} on={!!run && run.from === selected} picksRuns={picksRuns}
          onSelectRun={onSelectRun} onMenu={onMenu} onDragEnd={(end) => setDragging({ run: box.run, end })} />;
      })}
    </div>
  );
}
