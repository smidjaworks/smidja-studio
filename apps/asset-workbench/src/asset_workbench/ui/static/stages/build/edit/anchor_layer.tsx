// The marks of one frame drawn over it (anchors.ts holds them): the boxes in their shapes, the
// pivot, the named points, a box or polygon still being made, and a chip naming each. The wrap
// that holds it is the frame at `zoom`, so the svg takes the frame's pixels as its coordinates.

import type { JSX } from "preact";
import { boundsOf, shapeOf, withShape } from "./anchor_shapes.js";
import type { MarkBox, MarkEntry } from "./anchors.js";
import { t, tn, tw } from "../../../lib/i18n.js";

type ShapeElProps = { value: MarkBox; cls: string };

// A box of any shape as svg, in the frame's pixels. A capsule's ends are half-circles of its
// narrower side; a polygon is its corners.
function ShapeEl({ value, cls }: ShapeElProps): JSX.Element {
  if (Array.isArray(value)) {
    return <rect class={"mark-box " + cls} x={value[0]} y={value[1]} width={value[2]} height={value[3]} />;
  }
  if ("points" in value) {
    return <polygon class={"mark-box " + cls} points={value.points.map((q) => q.join(",")).join(" ")} />;
  }
  const [x, y, w, h] = value.box;
  if (value.shape === "ellipse") {
    return <ellipse class={"mark-box " + cls} cx={x + w / 2} cy={y + h / 2} rx={w / 2} ry={h / 2} />;
  }
  const r = Math.min(w, h) / 2;
  return <rect class={"mark-box " + cls} x={x} y={y} width={w} height={h} rx={r} ry={r} />;
}

const label = (kind: string, value: MarkBox): string => {
  const shape = shapeOf(value);
  const b = boundsOf(value);
  if (!Array.isArray(value) && "points" in value) return `${tw(kind)} · ${t("polygon")} · ${t("{n} pts", { n: value.points.length })}`;
  return `${tw(kind)}${shape === "rect" ? "" : " " + tw(shape)} ${b[2]}×${b[3]}`;
};

const path = (list: number[][]): string => list.map((q) => q.join(",")).join(" ");

function Cross({ at, cls }: { at: number[]; cls: string }): JSX.Element {
  return (
    <g class={"mark-cross " + cls}>
      <path d={`M${at[0]} ${at[1] - 3.5}V${at[1] + 3.5}M${at[0] - 3.5} ${at[1]}H${at[0] + 3.5}`} />
      <circle cx={at[0]} cy={at[1]} r="1.6" />
    </g>
  );
}

function Handle({ q, zoom, first = false }: { q: number[]; zoom: number; first?: boolean }): JSX.Element {
  return <rect class={"mark-handle" + (first ? " first" : "")} x={q[0] - 3.5 / zoom} y={q[1] - 3.5 / zoom} width={7 / zoom} height={7 / zoom} />;
}

// What is being drawn: `draft` a box being dragged, `corners` the polygon being clicked (with the
// pointer's `cursor`), `lasso` the loop being drawn and `pending` the shape a lasso became.
type Drafts = {
  draft: number[] | null;
  draftKind: string;
  draftShape?: string;
  corners: number[][] | null;
  cursor: number[] | null;
  lasso: number[][] | null;
  pending: { shape: "polygon"; points: number[][] } | null;
};

type AnchorLayerProps = Drafts & { entry: MarkEntry; width: number; height: number; zoom: number; selected: string };

function CornersDrawn({ corners, cursor, draftKind, zoom }: Pick<Drafts, "cursor" | "draftKind"> & { corners: number[][]; zoom: number }): JSX.Element {
  const ring = corners.length >= 3;
  return (
    <>
      <polyline class={"mark-box open " + (draftKind === "hitbox" ? "hit" : "hurt")} points={path(cursor ? [...corners, cursor] : corners)} />
      {corners.map((q, i) => <Handle key={i} q={q} zoom={zoom} first={i === 0 && ring} />)}
      {ring && <circle class="mark-ring" cx={corners[0][0]} cy={corners[0][1]} r={9 / zoom} />}
    </>
  );
}

function MarksDrawn({ entry, draft, draftKind, draftShape = "rect", corners, cursor, lasso, pending, width, height, zoom, selected }: AnchorLayerProps): JSX.Element {
  const picked = selected === "hurtbox" ? entry.hurtbox : selected === "hitbox" ? entry.hitbox : null;
  const draftValue = draft && withShape(draftShape, draft);
  const draftCls = (draftKind === "hitbox" ? "hit" : "hurt") + " draft";
  return (
    <svg class="anchor-layer" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-label={t("anchors of this frame")}>
      {entry.hurtbox && <ShapeEl value={entry.hurtbox} cls={"hurt" + (selected === "hurtbox" ? " on" : "")} />}
      {entry.hitbox && <ShapeEl value={entry.hitbox} cls={"hit" + (selected === "hitbox" ? " on" : "")} />}
      {draftValue && <ShapeEl value={draftValue} cls={draftCls} />}
      {picked && !Array.isArray(picked) && "points" in picked && picked.points.map((q, i) => <Handle key={i} q={q} zoom={zoom} />)}
      {corners && corners.length > 0 && <CornersDrawn corners={corners} cursor={cursor} draftKind={draftKind} zoom={zoom} />}
      {lasso && lasso.length > 1 && <polyline class="mark-lasso" points={path(lasso)} />}
      {pending && (
        <>
          <ShapeEl value={pending} cls={draftCls} />
          {pending.points.map((q, i) => <Handle key={i} q={q} zoom={zoom} />)}
        </>
      )}
      {entry.pivot && <Cross key="pivot" at={entry.pivot} cls={"pivot" + (selected === "pivot" ? " on" : "")} />}
      {Object.entries(entry.points || {}).map(([name, at]) => (
        <g class={"mark-point" + (selected === "point:" + name ? " on" : "")} key={name}>
          <path d={`M${at[0]} ${at[1] - 3}L${at[0] + 3} ${at[1]}L${at[0]} ${at[1] + 3}L${at[0] - 3} ${at[1]}Z`} />
        </g>
      ))}
    </svg>
  );
}

function MarkChips({ entry, draft, corners, zoom }: Pick<AnchorLayerProps, "entry" | "draft" | "corners" | "zoom">): JSX.Element {
  const at = (x: number, y: number) => `left:${x * zoom}px;top:${y * zoom}px`;
  const ring = !!corners && corners.length >= 3;
  return (
    <div class="anchor-chips">
      {entry.hurtbox && <span class="size-chip ok mark-chip" style={at(boundsOf(entry.hurtbox)[0], boundsOf(entry.hurtbox)[1])}>{label("hurtbox", entry.hurtbox)}</span>}
      {entry.hitbox && <span class="size-chip warn mark-chip" style={at(boundsOf(entry.hitbox)[0], boundsOf(entry.hitbox)[1])}>{label("hitbox", entry.hitbox)}</span>}
      {draft && <span class="size-chip mark-chip" style={at(draft[0], draft[1])}>{draft[2]}×{draft[3]}</span>}
      {corners && corners.length > 0 && (
        <span class="size-chip warn mark-chip" style={at(corners[0][0], corners[0][1])}>{ring ? t("click the ring to close") : tn(corners.length, "{n} point", "{n} points")}</span>
      )}
      {entry.pivot && <span class="size-chip mark-chip below" style={at(entry.pivot[0], entry.pivot[1])}>{t("pivot {x}, {y}", { x: entry.pivot[0], y: entry.pivot[1] })}</span>}
      {Object.entries(entry.points || {}).map(([name, p]) => (
        <span key={name} class="size-chip warn mark-chip side" style={at(p[0], p[1])}>{name} {p[0]}, {p[1]}</span>
      ))}
    </div>
  );
}

// The marks of one frame, drawn over it, and their chips.
export function AnchorLayer(props: AnchorLayerProps): JSX.Element {
  return (
    <>
      <MarksDrawn {...props} />
      <MarkChips entry={props.entry} draft={props.draft} corners={props.corners} zoom={props.zoom} />
    </>
  );
}
