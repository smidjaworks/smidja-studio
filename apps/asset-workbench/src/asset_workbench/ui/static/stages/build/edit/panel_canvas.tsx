// The size tab's *canvas* half (canvas 2026-12-23, A): the canvas typed, as a size and as what each
// side gains, where the picture stays put, and the two sizes asked for most. It writes what the canvas
// tool holds (canvas_sizing.ts); nothing changes until that is set.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { AnchorGrid } from "../../../ui/anchor_grid.js";
import { NumberField, number } from "../../../ui/fields.js";
import { TabFoot } from "./panel_parts.js";
import type { CanvasSizing } from "./canvas_sizing.js";
import { LONGEST, allRound, madeSquare, sideLimits, withLength, withSide } from "./model/canvas.js";
import type { Axis, Side } from "./model/canvas.js";
import type { CanvasSettings } from "./settings.js";
import type { Size } from "./model/types.js";
import { t, tn, tw, w } from "../../../lib/i18n.js";

export type CanvasPart = {
  sizing: CanvasSizing; frame: Size | null; anchor: string; setCanvas: (patch: Partial<CanvasSettings>) => void;
  busy: boolean; onApply: () => void;
};

// Where the picture stays as a typed size adds or takes: the grid's cells, row by row.
const CELLS: Record<number, { value: string; label: string }> = Object.fromEntries([
  w("top left"), w("top edge"), w("top right"), w("left edge"), w("centre"), w("right edge"), w("bottom left"), w("feet"), w("bottom right"),
].map((label, cell) => [cell, { value: String(cell), label }]));
const ACROSS = [w("the left edge stays"), w("shared left and right"), w("the right edge stays")];
const DOWN = [w("the top stays"), w("shared above and below"), w("the feet stay")];
const SIDES: [Side, string][] = [
  ["left", w("left edge")], ["right", w("right edge")], ["top", w("top edge")], ["bottom", w("bottom edge")],
];

const hold = (at: number): number => at / 2;

type WholeProps = { label: string; value: number; min: number; max: number; onValue: (value: number) => void };

// A whole number kept as typed until it is one inside its limits: "-" on the way to "-20" stays.
function WholeField({ label, value, min, max, onValue }: WholeProps): JSX.Element {
  const [typed, setTyped] = useState<{ text: string; of: number } | null>(null);
  const handleInput = (text: string) => {
    const n = number(text);
    const isGood = n !== null && Number.isInteger(n) && n >= min && n <= max;
    setTyped({ text, of: isGood ? n : value });
    if (isGood && n !== value) onValue(n);
  };
  return <NumberField label={label} unit="px" min={min} max={max} value={typed && typed.of === value ? typed.text : String(value)}
    onInput={(e) => handleInput(e.currentTarget.value)} />;
}

type KnobsProps = { part: CanvasPart; frame: Size };

function LengthFields({ part, frame }: KnobsProps): JSX.Element {
  const { sides, size, put } = part.sizing;
  const cell = Number(part.anchor);
  const setLength = (axis: Axis, at: number) => (length: number) => put(withLength(frame, sides, axis, length, hold(at)));
  return (
    <>
      <div class="pair">
        <WholeField label={t("width")} min={1} max={LONGEST} value={size.width} onValue={setLength("x", cell % 3)} />
        <WholeField label={t("height")} min={1} max={LONGEST} value={size.height} onValue={setLength("y", Math.floor(cell / 3))} />
      </div>
      <div class="knob-row pill-row"><span class="row-label">{t("anchor")}</span>
        <AnchorGrid label={t("anchor")} value={part.anchor} onChange={(anchor) => part.setCanvas({ anchor })}
          options={Object.fromEntries(Object.entries(CELLS).map(([at, option]) => [at, { ...option, label: tw(option.label) }]))}
          caption={`${tw(ACROSS[cell % 3])}; ${tw(DOWN[Math.floor(cell / 3)])}`} />
      </div>
    </>
  );
}

function SideFields({ part, frame }: KnobsProps): JSX.Element {
  const { sides, put } = part.sizing;
  const cell = Number(part.anchor);
  return (
    <>
      <div class="canvas-sides">
        {SIDES.map(([side, words]) => <WholeField key={side} label={tw(words)} value={sides[side]} {...sideLimits(frame, sides, side)}
          onValue={(gain) => put(withSide(frame, sides, side, gain))} />)}
      </div>
      <div class="pair">
        <button type="button" class="btn tonal small" onClick={() => put(allRound(frame, sides, 16))}>{t("+16 all round")}</button>
        <button type="button" class="btn tonal small" onClick={() => put(madeSquare(frame, sides, hold(cell % 3), hold(Math.floor(cell / 3))))}>{t("make it square")}</button>
      </div>
    </>
  );
}

// Enter in a field sets the canvas and Esc drops it, as they do on the picture.
function fieldKeys(part: CanvasPart): (event: KeyboardEvent) => void {
  return (event) => {
    if (!(event.target instanceof HTMLInputElement) || !part.sizing.isPending) return;
    if (event.key !== "Enter" && event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    if (event.key === "Enter") part.onApply();
    else part.sizing.cancel();
  };
}

export function CanvasKnobs({ part }: { part: CanvasPart }): JSX.Element | null {
  const { frame, sizing } = part;
  if (!frame) return null;
  const { isPending, frameCount } = sizing;
  return (
    <div class="canvas-knobs" onKeyDown={fieldKeys(part)}>
      <LengthFields part={part} frame={frame} />
      <SideFields part={part} frame={frame} />
      <p class="panel-hint">{t("Nothing is scaled: a side adds room, or cuts when it is below 0.")}{" "}
        {frameCount > 1 && t("A set has one size, so it lands on all {n} frames.", { n: frameCount })}</p>
      {isPending &&
        <TabFoot>
          <button type="button" class="btn tonal" disabled={part.busy} onClick={part.onApply}>
            {frameCount > 1 ? tn(frameCount, "set the canvas on {n} frame", "set the canvas on {n} frames") : t("set the canvas")}</button>
        </TabFoot>}
    </div>
  );
}
