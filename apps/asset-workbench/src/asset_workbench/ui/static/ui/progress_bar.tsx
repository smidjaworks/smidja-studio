// The page's thin progress bar: filled to a percent, or a sliding third while how far is not known
// (`percent` null). Its colours are the place's (--bar-fill, --bar-track; style.css).

import type { JSX } from "preact";
import { classes } from "../lib/format.js";

type ProgressBarProps = { percent: number | null; label: string; className?: string };

// Spans, so it can stand in a line of text or on a card's picture.
export function ProgressBar({ percent, label, className = "" }: ProgressBarProps): JSX.Element {
  const isKnown = percent !== null;
  return (
    <span class={classes("progress-bar", className)} role="progressbar" aria-label={label}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={isKnown ? percent : undefined}>
      <span class={isKnown ? undefined : "indeterminate"} style={isKnown ? `width: ${percent}%` : undefined}></span>
    </span>
  );
}
