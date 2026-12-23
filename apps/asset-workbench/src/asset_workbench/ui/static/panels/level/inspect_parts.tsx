// What the level's inspectors share (inspectors.tsx, tile_inspector.tsx, play.tsx, budget.tsx): the
// head, a thing's place, and a typed number taken only once it is one, and in range.

import type { ComponentChildren, JSX } from "preact";
import { NumberField } from "../../ui/fields.js";
import type { Point, Range } from "./model.js";

// A number typed into a field, or null while it is not one yet.
export const typed = (text: string): number | null => (String(text).trim() === "" || Number.isNaN(Number(text)) ? null : Number(text));

// A field's number handed to `set` while it is one and in range: the server refuses the others, so
// a half-typed one is not saved.
export const rangedNumber = ([min, max]: Range, set: (value: number) => void): InputHandler => (e) => {
  const value = typed(e.currentTarget.value);
  if (value !== null && value >= min && value <= max) set(value);
};

type InspectHeadProps = { name: ComponentChildren; hint: ComponentChildren };

export function InspectHead({ name, hint }: InspectHeadProps): JSX.Element {
  return <div class="stack gap-2"><b>{name}</b><span class="hint">{hint}</span></div>;
}

type PlaceFieldsProps = { thing: Point; onChange: (patch: Partial<Point>) => void };

// Where a sprite, a prop or a marker stands, in game pixels.
export function PlaceFields({ thing, onChange }: PlaceFieldsProps): JSX.Element {
  const field = (key: "x" | "y"): JSX.Element => (
    <NumberField label={key} unit="px" min={0} value={String(thing[key])}
      onInput={(e) => { const value = typed(e.currentTarget.value); if (value !== null) onChange({ [key]: value }); }} />
  );
  return <div class="lv-form-row">{field("x")}{field("y")}</div>;
}
