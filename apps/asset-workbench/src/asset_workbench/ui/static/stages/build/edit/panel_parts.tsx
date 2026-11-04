// What the panel's tabs (panel.tsx and its panel_*.tsx tabs) share: a slider row, a tab's body
// under its scope row, a caption, and a time as a clock says it.

import type { ComponentChildren, JSX } from "preact";
import { ScopeRow } from "../../../ui/panel_tabs.js";
import { Slider } from "./slider.js";
import { numberOf } from "./inputs.js";

// The head of a tab that acts on frames (ui/panel_tabs ScopeRow): what it acts on.
export type Scope = {
  label: string;
  lead?: string;
  value: string;
  options: ReadonlyArray<Segment>;
  onChange: (value: string) => void;
};

type RangeProps = {
  label: string;
  title?: string;
  min: number | string;
  max: number | string;
  value: number;
  unit?: string;
  onInput: (value: number) => void;
};

// One labelled slider on one row: the label, the track, the value; `onInput` gets the number.
export function Range({ onInput, ...rest }: RangeProps): JSX.Element {
  return <Slider layout="row" {...rest} onInput={(e) => onInput(numberOf(e))} />;
}

type BodyProps = { scope?: Scope | null; className?: string; children?: ComponentChildren };

// A tab's body, with its scope row over it when it acts on frames.
export function Body({ scope = null, className = "", children }: BodyProps): JSX.Element {
  return (
    <>
      {scope && <ScopeRow {...scope} />}
      <div class={"panel-body" + (className ? " " + className : "")}>{children}</div>
    </>
  );
}

type CapProps = { children?: ComponentChildren };

// A small caption over a group of knobs.
export function Cap({ children }: CapProps): JSX.Element {
  return <div class="tab-cap">{children}</div>;
}

export const clock = (at: string | number | null | undefined): string =>
  (at ? new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "");
