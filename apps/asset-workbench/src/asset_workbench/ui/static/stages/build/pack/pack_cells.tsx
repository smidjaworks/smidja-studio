// The frame pictures put in another order on the sheet itself (sheet canvas 2026-11-03, F2a): a
// cell of the sheet preview drags, and lands *before* the cell it is dropped on, so it works in
// every layout (a grid places it there; a packed sheet packs again in the new order). The drag is
// useReorder's (ui/reorder.tsx, `before`): the cell held is lifted (`.pack-cell.held`), the accent
// line is drawn at the near edge of the one it lands before, and what follows the pointer is the
// frame itself (`.pack-cell-ghost`). A frame moves among its own set's frames only: the sets keep
// their places, which the sets list orders. The order is the page's to send (`frame_order`, a
// set's file names in order); the files keep their names, and a save moves every saved animation
// with its pictures (pack.py, carried_animations).

import type { JSX, RefObject } from "preact";
import { moved } from "../../../lib/collections.js";
import { useReorder } from "../../../ui/reorder.js";
import { IconX } from "../../../ui/icons.js";
import { IconButton } from "../../../ui/icon_button.js";
import { t } from "../../../lib/i18n.js";

type Box = { x: number; y: number; w: number; h: number };
type Frame = Box & { file: string };
type Cell = Box & { n: number };
type Span = { set: string | null; first: number; count: number; order?: string[]; left_out?: string[] };
type Sheet = { width: number; height: number; layout: string; columns?: number };
export type Layout = { sheet?: Sheet; frames?: Frame[]; sets?: Span[] } | null;

type PackCellsOptions = {
  layout: Layout;
  cells: Cell[];
  imgRef: RefObject<HTMLImageElement | null>;
  onOrder: (set: string | null, files: string[]) => void;
  // A frame taken off the sheet: its set and file name (the file stays in the set).
  onLeaveOut: (set: string | null, file: string) => void;
  disabled?: boolean;
};

// `leftOut`: how many frames are off the sheet, which the line offers to bring back.
type PackCells = { overlay: JSX.Element | null; line: JSX.Element | null; ordered: boolean; leftOut: number };

const pct = (part: number, whole: number) => `${(part / whole) * 100}%`;
const boxStyle = (box: Box, sheet: Sheet) =>
  `left: ${pct(box.x, sheet.width)}; top: ${pct(box.y, sheet.height)}; width: ${pct(box.w, sheet.width)}; height: ${pct(box.h, sheet.height)}`;

// The frame cut out of the preview, as the picture a drag carries.
function lift(event: DragEvent, img: HTMLImageElement | null, sheet: Sheet | undefined, frame: Frame | undefined): void {
  if (!event.dataTransfer || !img || !img.naturalWidth || !sheet || !frame) return;
  const scale = img.naturalWidth / sheet.width;
  const shown = img.getBoundingClientRect().width / sheet.width;
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(frame.w * shown));
  canvas.height = Math.max(1, Math.round(frame.h * shown));
  canvas.getContext("2d")?.drawImage(img, frame.x * scale, frame.y * scale, frame.w * scale, frame.h * scale, 0, 0, canvas.width, canvas.height);
  const ghost = document.createElement("div");
  ghost.className = "pack-cell-ghost";
  ghost.appendChild(canvas);
  document.body.appendChild(ghost);
  event.dataTransfer.setDragImage(ghost, canvas.width / 2, canvas.height / 2);
  setTimeout(() => ghost.remove(), 0);
}

// `layout` is the atlas the page was answered (frames in sheet order, `sets` where each set's sit),
// `cells` the grid's cells when the sheet is a grid; `onOrder(set, files)` hears a set's frames in
// their new order. Answers the cells drawn over the preview and the line said above it.
export function usePackCells({ layout, cells, imgRef, onOrder, onLeaveOut, disabled = false }: PackCellsOptions): PackCells {
  const sheet = layout?.sheet;
  const frames = layout?.frames || [];
  const spans = layout?.sets || [];
  const count = frames.length;
  const spanOf = (i: number): Span =>
    spans.find((s) => i >= s.first && i < s.first + s.count) || { set: null, first: 0, count };
  // A frame lands before another of its own set's, or after its set's last (the next set's first
  // place, or the place after the sheet's last frame when its set is last).
  const canDrop = (from: number, at: number) => {
    const span = spanOf(from);
    return at >= span.first && at <= span.first + span.count && (at < count || span.first + span.count === count);
  };
  const move = (from: number, to: number) => {
    const span = spanOf(from);
    const files = frames.slice(span.first, span.first + span.count).map((f) => f.file);
    onOrder(span.set, moved(files, from - span.first, to - span.first));
  };
  const reorder = useReorder(move, {
    count, axis: "x", before: true, canDrop, disabled: disabled || count < 2,
    onLift: (event: DragEvent, at: number) => lift(event, imgRef.current, sheet, frames[at]),
  });
  const leftOut = spans.reduce((sum, s) => sum + (s.left_out || []).length, 0);
  if (!sheet || count < 2 || disabled) return { overlay: null, line: null, ordered: false, leftOut };
  // A set's last frame on the sheet stays: a set is on it with a frame at least.
  const leaveOut = (at: number) => { const span = spanOf(at); if (span.count > 1) onLeaveOut(span.set, frames[at].file); };
  const canLeave = (at: number) => spanOf(at).count > 1;
  const overlay = <CellsOverlay sheet={sheet} cells={cells} frames={frames} reorder={reorder} leave={{ can: canLeave, out: leaveOut }} />;
  return { overlay, line: orderLine(reorder.held, reorder.over, count), ordered: spans.some((s) => s.order), leftOut };
}

type Reorder = ReturnType<typeof useReorder>;
type Leave = { can: (at: number) => boolean; out: (at: number) => void };
type CellsOverlayProps = { sheet: Sheet; cells: Cell[]; frames: Frame[]; reorder: Reorder; leave: Leave };

// A grid's cells in order, the frame in each, and the first empty one as the place after the
// last; a packed sheet's frames where they were packed.
function CellsOverlay({ sheet, cells, frames, reorder, leave }: CellsOverlayProps): JSX.Element {
  const count = frames.length;
  const isGrid = sheet.layout === "grid" && cells.length > 0;
  const targets = isGrid
    ? cells.slice(0, count + (cells.length > count ? 1 : 0)).map((c, i) => ({ at: i, box: c as Box, n: c.n }))
    : frames.map((f, i) => ({ at: i, box: f as Box, n: i + 1 }));
  const isNumbered = isGrid && (sheet.columns ?? 0) <= 16;
  return (
    <div class={"pack-grid movable" + (isGrid ? "" : " boxes")} role="list" aria-label={t("the sheet's frames, in their order")}>
      {targets.map(({ at, box, n }) => {
        const it = reorder.item(at);
        const frame = at < count ? frames[at] : null;
        const onKeyDown = (event: KeyboardEvent) => {
          if (frame && (event.key === "Delete" || event.key === "Backspace") && leave.can(at)) { event.preventDefault(); leave.out(at); return; }
          if (it.props.onKeyDown) it.props.onKeyDown(event);
        };
        return (
          <span key={n} role="listitem" class={"pack-cell" + (frame ? "" : " empty") + it.className}
            tabindex={frame ? 0 : undefined} style={boxStyle(box, sheet)} {...it.props} onKeyDown={onKeyDown}
            title={frame ? t("frame {n} · {file}: drag it before another, or alt+arrow; delete takes it off the sheet", { n: at + 1, file: frame.file }) : t("drop here to put a frame last")}
            aria-label={frame ? t("frame {n}, {file}", { n: at + 1, file: frame.file }) : t("after the last frame")}>
            {isNumbered && <span class="pack-cell-n">{n}</span>}
            {frame && leave.can(at) && <IconButton icon={IconX} size="xs" className="pack-cell-x" draggable={false}
              label={t("take frame {n} off the sheet", { n: at + 1 })} hint={t("take it off the sheet; the frame stays in its set")}
              onClick={(event) => { event.stopPropagation(); leave.out(at); }} />}
          </span>
        );
      })}
    </div>
  );
}

// The line above the preview: where the frame held would land, or how to move one.
function orderLine(held: number | null, over: number | null, count: number): JSX.Element {
  const where = held === null || over === null || over === held ? null
    : over >= count ? t("last")
    : over === held + 1 ? null
    : over === 0 ? t("first")
    : t("between {a} and {b}", { a: over, b: over + 1 });
  return held !== null
    ? <span><b class="mono">{t("frame {n}", { n: held + 1 })}</b>{where ? ` → ${where}` : ""} · {t("drop to move it on the sheet; the files keep their names, saved animations follow their frames")}</span>
    : <span>{t("drag a frame on the sheet to put it before another · the files keep their names, saved animations follow their frames")}</span>;
}
