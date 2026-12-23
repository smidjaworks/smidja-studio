// The bar of keyboard shortcuts pinned under a grid or a view. `scope` draws the keymap's actions
// of that scope as they are bound now (lib/keymap.js; `only` picks and orders them by id);
// `lead` and `keys` are [[key, what]] drawn before and after them (a gesture: "dbl-click", "drag").
// `className` adds to `.key-hints` (the compare view un-pins it). `dock` (a selection bar) floats
// just above the bar, out of the flow, so showing it moves no tile.

import type { ComponentChildren, JSX } from "preact";
import { classes } from "../lib/format.js";
import { hintsFor, useKeymapVersion } from "../lib/keymap.js";
import { useKnob } from "../lib/knobs.js";
import { t, tw } from "../lib/i18n.js";

type KeyHint = [ComponentChildren, ComponentChildren];

// A list's words are said where they are drawn; what is drawn already stays as it is.
const said = (part: ComponentChildren): ComponentChildren => (typeof part === "string" ? tw(part) : part);

type KeyHintsProps = {
  keys?: ReadonlyArray<KeyHint>;
  scope?: string | null;
  only?: ReadonlyArray<string> | null;
  lead?: ReadonlyArray<KeyHint>;
  className?: string;
  dock?: ComponentChildren;
};

export function KeyHints({ keys = [], scope = null, only = null, lead = [], className = "", dock }: KeyHintsProps): JSX.Element | null {
  useKeymapVersion();
  // Settings › behaviour can turn the hints off; the bar then only carries its dock.
  const isShown = useKnob("shell", "hints", true);
  if (!isShown && !dock) return null;
  const hints: KeyHint[] = isShown ? [...lead, ...(scope ? hintsFor(scope, only) : []), ...keys] : [];
  return (
    <div class={classes("key-hints", !isShown && "quiet", className)} aria-label={t("keyboard shortcuts")}>
      {hints.map(([key, what], at) => <span key={at}><kbd>{said(key)}</kbd> {said(what)}</span>)}
      {dock && <div class="bulk-dock">{dock}</div>}
    </div>
  );
}
