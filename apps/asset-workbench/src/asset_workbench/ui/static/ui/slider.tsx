// One slider for every range of the build steps and of the colour work (shared/colour_panel.tsx),
// with its value read back beside it.

import type { JSX, TargetedEvent } from "preact";

// What a slider's input hears: the native range's input event.
export type SliderInput = (event: TargetedEvent<HTMLInputElement, Event>) => void;

type SliderProps = {
  label: string;
  title?: string;
  min: number | string;
  max: number | string;
  step?: number | string;
  value: number | string;
  unit?: string;
  onInput: SliderInput;
  layout?: "knob" | "option" | "row" | "track";
};

// A slider with its value, in one of the three rows it sits in: `knob` (pick's knob row),
// `option` (the edit options bar, the value in a chip) and `row` (a panel row: label, track,
// value); or `track`, the range alone, named by `label`, for a control that says its value
// itself (VolumeControl). `onInput` gets the input event, as a native range's does.
export function Slider({ label, title, min, max, step, value, unit = "", onInput, layout = "knob" }: SliderProps): JSX.Element {
  const track = <input type="range" min={min} max={max} step={step} value={value} aria-label={label} onInput={onInput} />;
  if (layout === "track") return track;
  if (layout === "row") {
    return (
      <label class="knob-row" title={title}>
        <span class="row-label">{label}</span>{track}<b class="row-value">{value}{unit}</b>
      </label>
    );
  }
  if (layout === "option") {
    return <label class="option" title={title}>{label}{track}<ValueChip>{value}{unit}</ValueChip></label>;
  }
  return <label class="knob" title={title}>{label}{track}<span class="value">{value}{unit}</span></label>;
}

type ValueChipProps = { children: Children };

// A value read back in a chip, as the edit options bar shows a slider's.
export function ValueChip({ children }: ValueChipProps): JSX.Element {
  return <span class="value-chip">{children}</span>;
}
