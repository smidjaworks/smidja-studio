// The anchors tab's parts under its list (panel_anchors.tsx is the tab): the fields of the selected
// mark, a new point's name, and the "+ add" and "clear" menus' items.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { NumberField, TextField } from "../../../ui/fields.js";
import { Pills } from "./pills.js";
import { SHAPES, boundsOf, countOf, inWords, isConvex, shapeOf, withShape } from "./anchors.js";
import type { BoxKind, ClearScope, MarkBox, MarkEntry, Marks } from "./anchors.js";
import type { AnchorActs } from "./placing_acts.js";
import type { AnchorSettings } from "./settings.js";
import type { Size } from "./model/types.js";
import { t, tw } from "../../../lib/i18n.js";

const BOX_SHAPES = SHAPES.filter(([key]) => key === "rect" || key === "ellipse" || key === "capsule");

type MarkFieldsProps = { fields: string[]; value: number[]; onChange: (value: number[]) => void };

// A pair or quad of whole numbers on one mark of the active frame, two on a line so each is read
// whole. `fields` names them in order.
function MarkFields({ fields, value, onChange }: MarkFieldsProps): JSX.Element {
  const typed = (i: number, text: string) => {
    const n = Math.round(Number(text));
    if (text === "" || Number.isNaN(n)) return;
    const next = [...value];
    next[i] = n;
    onChange(next);
  };
  return (
    <div class="mark-fields">
      {fields.map((name, i) => <NumberField key={name} label={name} min="0" value={value[i]}
        onInput={(e) => typed(i, e.currentTarget.value)} />)}
    </div>
  );
}

type InspectorProps = { entry: MarkEntry; anchors: AnchorSettings; act: AnchorActs };

function PointFields({ entry, anchors, act }: InspectorProps): JSX.Element {
  const at = (entry.points || {})[anchors.point];
  if (!at) {
    return <p class="panel-hint">{anchors.point ? t("{point} is not on this frame: click the canvas to place it", { point: anchors.point }) : t("name a point above, then click the canvas")}</p>;
  }
  return (
    <div class="mark-block stack gap-4"><div class="cap">{t("point · {name}", { name: anchors.point })}</div>
      <MarkFields fields={["x", "y"]} value={at} onChange={(v) => act.set("point", v, anchors.point)} /></div>
  );
}

type BoxFieldsProps = { kind: BoxKind; value: MarkBox; act: AnchorActs };

// A box's shape and its four numbers, or an outline's corners and "make convex".
function BoxFields({ kind, value, act }: BoxFieldsProps): JSX.Element {
  const shape = shapeOf(value);
  const b = boundsOf(value);
  if (!Array.isArray(value) && value.shape === "polygon") {
    return (
      <div class="mark-block stack gap-4"><div class="cap">{t("{kind} · outline", { kind: tw(kind) })}</div>
        <p class="panel-hint">{t("{n} corners inside {width}×{height} at {x}, {y}. Drag a corner on the canvas.",
          { n: value.points.length, width: b[2], height: b[3], x: b[0], y: b[1] })}</p>
        <div class="mark-head">
          <button type="button" class="btn tonal small" disabled={isConvex(value.points)}
            title={t("replace the outline by its convex hull, for an engine or a physics body that wants one")}
            onClick={() => act.makeConvex(kind)}>{t("make convex")}</button>
        </div></div>
    );
  }
  return (
    <div class="mark-block stack gap-4"><div class="cap">{kind}</div>
      <Pills label={t("shape")} value={shape} options={inWords(BOX_SHAPES)} onPick={(next) => act.set(kind, withShape(next, boundsOf(value)))} />
      <MarkFields fields={["x", "y", "w", "h"]} value={b} onChange={(v) => act.set(kind, withShape(shape, v))} /></div>
  );
}

// The fields of the selected mark.
export function MarkInspector({ entry, anchors, act }: InspectorProps): JSX.Element {
  const kind = anchors.place;
  if (kind === "point") return <PointFields entry={entry} anchors={anchors} act={act} />;
  const value = entry[kind];
  if (!value) {
    return <p class="panel-hint">{kind === "pivot" && anchors.follow ? t("no pivot here; one is saved on the feet") : t("no {kind} on this frame: click or drag on the canvas", { kind: tw(kind) })}</p>;
  }
  if (kind === "pivot") {
    return (
      <div class="mark-block stack gap-4"><div class="cap">{t("pivot")}</div>
        <MarkFields fields={["x", "y"]} value={value as number[]} onChange={(v) => act.set("pivot", v)} /></div> // a pivot is [x, y]
    );
  }
  return <BoxFields kind={kind} value={value} act={act} />;
}

type PointAdderProps = { taken: string[]; onAdd: (name: string) => void };

export function PointAdder({ taken, onAdd }: PointAdderProps): JSX.Element {
  const [name, setName] = useState("");
  const clean = name.trim().toLowerCase();
  const isOk = /^[a-z][a-z0-9_-]{0,23}$/.test(clean) && !taken.includes(clean);
  const add = () => { if (isOk) { onAdd(clean); setName(""); } };
  return (
    <div class="point-add" onKeyDown={(e) => e.key === "Enter" && add()}>
      <TextField label={t("new point")} placeholder={t("hand")} value={name} onInput={(e) => setName(e.currentTarget.value)} />
      <button type="button" class="btn tonal small" disabled={!isOk} onClick={add}>{t("+ point")}</button>
    </div>
  );
}

const line = (id: string, label: string, n: number, extra: { danger?: boolean } = {}): MenuItem =>
  ({ id, label, desc: String(n), disabled: n === 0, ...extra });

// What each line of the clear menu would take, so nothing is guessed.
export function clearItems(held: Marks, active: number, entry: MarkEntry, anchors: AnchorSettings): MenuItem[] {
  const everywhere = (kind: ClearScope) => countOf(held, kind);
  const picked = anchors.place === "point" ? (entry.points || {})[anchors.point] : entry[anchors.place];
  return [
    line("selected", t("the selected {what}", { what: anchors.place === "point" ? anchors.point || t("point") : tw(anchors.place) }), picked ? 1 : 0),
    line("frame", t("every mark on this frame"), countOf(held, "all", active)),
    "divider",
    line("hurtbox", t("all hurtboxes"), everywhere("hurtbox")),
    line("hitbox", t("all hitboxes"), everywhere("hitbox")),
    line("points", t("all points"), everywhere("points")),
    line("pivot", t("all pivots"), everywhere("pivot")),
    "divider",
    line("everything", t("everything, every frame"), everywhere("all"), { danger: true }),
  ];
}

export function clearPicked(act: AnchorActs, id: string): void {
  if (id === "selected") act.deleteMark(false);
  else if (id === "frame") act.clearScope("all", true);
  else act.clearScope(id === "everything" ? "all" : (id as ClearScope), false); // the menu's other ids are clear scopes
}

// What the frame lacks: a pivot or box once placed is greyed; a point is named first.
export function addItems(entry: MarkEntry, size: Size | null): MenuItem[] {
  return [
    { id: "pivot", label: t("pivot"), desc: t("on the feet"), disabled: !!entry.pivot || !size },
    { id: "hurtbox", label: t("hurtbox"), desc: t("where it can be hit"), disabled: !!entry.hurtbox || !size },
    { id: "hitbox", label: t("hitbox"), desc: t("where it hits"), disabled: !!entry.hitbox || !size },
    "divider",
    { id: "point", label: t("point…"), desc: t("name it, then click the canvas") },
  ];
}
