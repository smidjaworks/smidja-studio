// The small parts of ColorBox's picker (ui/color_box.tsx): a slider with its number, the
// saturation x value square, a row of colour chips to take one from, and the saved palettes.

import type { JSX } from "preact";
import { t, tw } from "../lib/i18n.js";
import type { SavedPalette } from "../lib/saved_palettes.js";
import { NumberField, number } from "./fields.js";
import { clamp } from "../lib/format.js";
import { arrowStep, dragOn, hsvHex } from "./color_model.js";
import type { Hsv, Slider } from "./color_model.js";

type ColorTrackProps = { slider: Slider };

function ColorTrack({ slider }: ColorTrackProps): JSX.Element {
  const { name, value, max, background, onChange } = slider;
  const handleKeyDown = (event: KeyboardEvent) => {
    const step = arrowStep(event);
    if (step) onChange(clamp(value + step[0] + step[1], 0, max));
  };
  return (
    <div class="color-track" style={{ background }} role="slider" tabindex={0} aria-label={tw(name)}
      aria-valuemin={0} aria-valuemax={max} aria-valuenow={Math.round(value)}
      onPointerDown={(event) => dragOn(event, (x) => onChange(x * max))} onKeyDown={handleKeyDown}>
      <span class="color-knob" style={{ left: `${(value / max) * 100}%` }}></span>
    </div>
  );
}

// A slider and its number, which takes a typed value as well.
export function ColorSliderRow({ slider }: { slider: Slider }): JSX.Element {
  const { short, name, value, max, onChange } = slider;
  return (
    <div class="color-row">
      <ColorTrack slider={slider} />
      <NumberField label={short} title={tw(name)} value={String(Math.round(value))} min="0" max={max} stepper={false} size="sm"
        onInput={(event) => { const typed = number(event.currentTarget.value); if (typed !== null) onChange(clamp(typed, 0, max)); }} />
    </div>
  );
}

type ColorChipsProps = { colours: string[]; names?: ReadonlyArray<string | undefined>; onPick: (colour: string) => void };

// `names` are the colours' own (coat, outline), said with the hex.
export function ColorChips({ colours, names = [], onPick }: ColorChipsProps): JSX.Element {
  return (
    <div class="color-chips">
      {colours.map((colour, at) => (
        <button type="button" key={at + colour} class="color-chip" style={{ background: colour }}
          title={names[at] ? `${names[at]} ${colour}` : colour} aria-label={colour} onClick={() => onPick(colour)}></button>
      ))}
    </div>
  );
}

// The palettes kept for every game (lib/saved_palettes.ts), each its name over its colours.
export function ColorPalettes({ palettes, onPick }: { palettes: ReadonlyArray<SavedPalette>; onPick: (colour: string) => void }): JSX.Element {
  return (
    <div class="color-saved" role="group" aria-label={t("saved palettes")}>
      <span class="color-caption">{t("saved palettes")}</span>
      {palettes.map((palette) => (
        <div key={palette.id} class="color-saved-one stack gap-4" role="group" aria-label={palette.name}>
          <span class="color-caption color-saved-name one-line">{palette.name}</span>
          <ColorChips colours={palette.colours.map((colour) => colour.hex)} names={palette.colours.map((colour) => colour.name)} onPick={onPick} />
        </div>
      ))}
    </div>
  );
}

// The saturation x value square, its hue the picker's.
export function ColorSquare({ hsv, onChange }: { hsv: Hsv; onChange: (change: Partial<Hsv>) => void }): JSX.Element {
  const handleKeyDown = (event: KeyboardEvent) => {
    const step = arrowStep(event);
    if (step) onChange({ s: clamp(hsv.s + step[0], 0, 100), v: clamp(hsv.v + step[1], 0, 100) });
  };
  return (
    <div class="color-square" role="slider" tabindex={0} aria-label={t("saturation and value")}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(hsv.s)}
      aria-valuetext={t("saturation {s}, value {v}", { s: Math.round(hsv.s), v: Math.round(hsv.v) })}
      style={{ background: `linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, ${hsvHex({ h: hsv.h, s: 100, v: 100 })})` }}
      onPointerDown={(event) => dragOn(event, (x, y) => onChange({ s: x * 100, v: (1 - y) * 100 }))} onKeyDown={handleKeyDown}>
      <span class="color-knob" style={{ left: `${hsv.s}%`, top: `${100 - hsv.v}%` }}></span>
    </div>
  );
}
