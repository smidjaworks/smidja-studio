// Drawing on the board (board drawing canvas 2026-10-29, B + D + S): the pen lives in the dock,
// which turns into its bar while it is held (PenBar); what is drawn is a thing of the kind `ink`
// (kinds.tsx), one per pen session: a stroke joins the drawing being made when it lands near it,
// else starts another. A drawing keeps its strokes as points inside its own box (`vw` × `vh`, an
// SVG viewBox), so it moves, groups and relates like any thing and a resize scales it.
//
// How strokes are thinned, cut, put into drawings and rubbed out, and how they go over the wire,
// is ink_model.ts's; this module draws them and holds the pen's bar.

import type { JSX } from "preact";
import { Segmented } from "../../ui/toggles.js";
import { ColorBox } from "../../ui/color_box.js";
import { keyOf } from "../../lib/keymap.js";
import { IconBrush, IconEraser, IconHighlighter, IconPencil } from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";
import { t, tw, w } from "../../lib/i18n.js";
import type { InkItem, Pen, Stroke as StrokeData } from "./model.js";

// ---- what is drawn ----

// A stroke's path, smoothed through the midpoints of its points.
export function pathOf(points: ReadonlyArray<number>): string {
  if (points.length < 4) return `M${points[0]} ${points[1]}l0.01 0`;
  let path = `M${points[0]} ${points[1]}`;
  for (let i = 2; i < points.length - 2; i += 2) {
    path += `Q${points[i]} ${points[i + 1]} ${(points[i] + points[i + 2]) / 2} ${(points[i + 1] + points[i + 3]) / 2}`;
  }
  return path + `L${points[points.length - 2]} ${points[points.length - 1]}`;
}

const lookOf = (stroke: StrokeData) => ({
  stroke: stroke.colour,
  "stroke-width": stroke.size,
  "stroke-opacity": stroke.pen === "highlighter" ? 0.35 : 1,
  "stroke-linecap": stroke.pen === "highlighter" ? "butt" : "round",
} as const);

type StrokeProps = { stroke: StrokeData };

// One stroke: a path, or, with a pen tablet's pressure, a segment for each step at its width.
export function Stroke({ stroke }: StrokeProps): JSX.Element {
  const look = lookOf(stroke);
  const pressure = stroke.pressure;
  if (!pressure) return <path d={pathOf(stroke.points)} fill="none" stroke-linejoin="round" {...look} />;
  const points = stroke.points;
  const segments: JSX.Element[] = [];
  for (let i = 0; i < points.length - 2; i += 2) {
    const at = (pressure[i / 2] + pressure[i / 2 + 1]) / 2;
    segments.push(<line key={i} x1={points[i]} y1={points[i + 1]} x2={points[i + 2]} y2={points[i + 3]} {...look}
      stroke-width={stroke.size * (0.3 + 1.4 * at)} stroke-linecap="round" />);
  }
  return <g>{segments}</g>;
}

// Highlighters under the rest, each group in the order drawn.
const ordered = (strokes: ReadonlyArray<StrokeData>): StrokeData[] =>
  [...strokes.filter((s) => s.pen === "highlighter"), ...strokes.filter((s) => s.pen !== "highlighter")];

type InkProps = { item: InkItem };

// What is drawn in a drawing's frame.
export function Ink({ item }: InkProps): JSX.Element {
  return (
    <svg class="bd-ink-art" viewBox={`0 0 ${item.vw} ${item.vh}`} preserveAspectRatio="none" aria-hidden="true">
      {ordered(item.strokes).map((stroke, i) => <Stroke key={i} stroke={stroke} />)}
    </svg>
  );
}

// ---- the pen's bar ----

export type PenTool = Pen | "eraser";
// The pen while it is held: its tool, colour and width (0-2); `into` the drawing its strokes go to
// (`forced` when chosen with *draw into*, else while they land near it), or null.
export type PenState = { tool: PenTool; colour: string; size: number; into: string | null; forced: boolean };
export type PenPatch = Partial<Pick<PenState, "tool" | "colour" | "size">>;

type Tool = { value: PenTool; icon: (props: IconProps) => JSX.Element; label: string; key: string };

const TOOLS: Tool[] = [
  { value: "pen", icon: IconPencil, label: w("pen"), key: "pen" },
  { value: "marker", icon: IconBrush, label: w("marker"), key: "marker" },
  { value: "highlighter", icon: IconHighlighter, label: w("highlighter"), key: "highlighter" },
  { value: "eraser", icon: IconEraser, label: w("eraser"), key: "eraser" },
];
const tipOf = (label: string, id: string): string => {
  const key = keyOf("board.pen", id);
  return key ? `${label} · ${key}` : label;
};

// A width's dot, `px` across.
export function PenDot({ px }: { px: number }): JSX.Element {
  return <span class="bd-pen-dot" style={`width:${px}px;height:${px}px`}></span>;
}

// The three widths, each drawn as its dot.
export const widthOptions = (): Segment[] => ([[0, t("thin")], [1, t("medium")], [2, t("thick")]] as const)
  .map(([value, title], i) => ({ value, title, label: <PenDot px={4 + i * 4} /> }));

type PenBarProps = { pen: PenState; colours: () => string[]; onPen: (patch: PenPatch) => void; onDone: () => void };

// The dock while the pen is held: the tool, its colour (the board's colours beside the picker),
// its width, and *done*. `onPen(patch)` changes the pen.
export function PenBar({ pen, colours, onPen, onDone }: PenBarProps): JSX.Element {
  const isErasing = pen.tool === "eraser";
  return (
    <div class="bd-dock bd-pen-bar" role="toolbar" aria-label={t("the pen")}>
      <Segmented label={t("draw with")} value={pen.tool} onChange={(tool: PenTool) => onPen({ tool })}
        options={TOOLS.map((o) => ({ value: o.value, title: tipOf(tw(o.label), o.key), label: <o.icon size="md" /> }))} />
      <span class="bd-dock-rule"></span>
      <ColorBox label={t("the pen's colour")} value={pen.colour} onInput={(e) => onPen({ colour: e.currentTarget.value })}
        palette={colours} paletteLabel={t("on this board")} disabled={isErasing} />
      <Segmented label={t("width")} value={pen.size} onChange={(size: number) => onPen({ size })} disabled={isErasing}
        options={widthOptions()} />
      <span class="bd-dock-rule"></span>
      <button type="button" class="bd-tool" title={t("put the pen down · esc")} onClick={onDone}>{t("done")}</button>
    </div>
  );
}
