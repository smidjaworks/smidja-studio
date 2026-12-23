// What the panel's tabs (panel.tsx and its panel_*.tsx tabs) share: a slider row, a tab's body
// under its scope row, a caption, the guide's line for a chosen option, and a time as a clock says it.

import type { ComponentChildren, JSX } from "preact";
import { ScopeRow } from "../../../ui/panel_tabs.js";
import { Slider } from "../../../ui/slider.js";
import { IconChevronRight } from "../../../ui/icons.js";
import { numberOf } from "./inputs.js";
import { Pills } from "./pills.js";
import { classes } from "../../../lib/format.js";
import { useHelpLine } from "../../../lib/guide_help.js";
import { openGuide } from "../../../lib/guide_link.js";
import type { GuideSection } from "../../../lib/guide_link.js";
import { t, tw } from "../../../lib/i18n.js";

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
      <div class={classes("panel-body", className)}>{children}</div>
    </>
  );
}

// A tab's own act, in sight at the tab's foot while its knobs scroll under it; tonal, the page's one
// filled button being the save.
export function TabFoot({ children }: { children?: ComponentChildren }): JSX.Element {
  return <div class="tab-foot pinned">{children}</div>;
}

type FoldMoreProps = { isOpen: boolean; what: string; onToggle: () => void };

// The button over the knobs seldom touched, which it names, so nothing is out of sight unsaid.
export function FoldMore({ isOpen, what, onToggle }: FoldMoreProps): JSX.Element {
  return (
    <button type="button" class="fold-more" aria-expanded={isOpen} title={what} onClick={onToggle}>
      <span class="fold-chev" aria-hidden="true"><IconChevronRight size="xs" /></span>{isOpen ? t("less") : t("more · {what}", { what })}
    </button>
  );
}

type GridKnobsProps = { grid: string; cell: number; onChange: (patch: { grid?: string; cell?: number }) => void };

// The art's own pixel grid, found or counted by the person: background's and the strays'.
export function GridKnobs({ grid, cell, onChange }: GridKnobsProps): JSX.Element {
  return (
    <>
      <Pills label={t("pixel grid")} value={grid} options={[["off", t("off")], ["auto", t("auto")], ["size", t("size")]]} onPick={(next) => onChange({ grid: next })} />
      {grid === "size" && <Range label={t("cell")} unit="px" title={t("how many pixels one art pixel spans")} min="2" max="64" value={cell}
        onInput={(next) => onChange({ cell: next })} />}
    </>
  );
}

// The chosen option's line from the guide, under its tiles, and a link to the rest of its section
// (background's method, selection's rule): the words are the guide's, never the code's.
export function GuideLine({ section }: { section: GuideSection }): JSX.Element {
  const line = tw(useHelpLine(section));
  return (
    <div>
      <p class="panel-hint">{line}</p>
      <button type="button" class="btn text small" onClick={() => openGuide(section)}>{t("read more in the guide →")}</button>
    </div>
  );
}

// A small caption over a group of knobs (ui/panel_tabs.tsx TabCap).
export { TabCap as Cap } from "../../../ui/panel_tabs.js";

export const clock = (at: string | number | null | undefined): string =>
  (at ? new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "");
