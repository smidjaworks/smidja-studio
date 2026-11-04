// A handful of exclusive choices: a Segmented (the shared control), captioned on its own row
// when it has a label, as the panel's rows are.

import type { JSX } from "preact";
import { Segmented } from "../../../ui/toggles.js";

type PillsProps<T> = { label?: string; value: T; options: ReadonlyArray<Segment>; onPick: (value: T) => void };

export function Pills<T>({ label, value, options, onPick }: PillsProps<T>): JSX.Element {
  const pills = <Segmented className="pills" label={label || ""} value={value} options={options} onChange={onPick} />;
  return label
    ? <div class="knob-row pill-row"><span class="row-label">{label}</span>{pills}</div>
    : pills;
}
