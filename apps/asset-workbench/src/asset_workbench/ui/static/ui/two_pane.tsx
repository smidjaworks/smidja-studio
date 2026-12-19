// A tool's or a picker's body in two panes (approved 2026-12-19, "Dialogs, one set"): what you look
// at on the left, scrolling on its own; what you decide in a 320 px column on the right, in the
// order it is decided. A control that only changes what the left shows (S M L, a filter, a view)
// sits on the left, in its top bar. A picture stands on a stage (`DialogStage`), as large as the
// dialog allows, with a strip or a table of the frames under it.
//
// Put it in a `Dialog size="tool"` (1120: a tool, or a picker of pictures) or `size="chooser"`
// (880: a picker of words), both one height, so the panes scroll and the head and foot stay:
//
//   <TwoPane
//     main={<><PaneBar>…S M L…</PaneBar><PaneScroll>…the grid…</PaneScroll></>}
//     side={<><Captioned …/>…</>} />
//
// `main` is a column: a `PaneBar` (its caption and the view's controls), then a `PaneScroll` that
// takes the room left and scrolls, or a `DialogStage` and a strip under it. The side column scrolls
// on its own past its height.

import type { ComponentChildren, JSX } from "preact";

type TwoPaneProps = { main: ComponentChildren; side: ComponentChildren; label?: string };

export function TwoPane({ main, side, label }: TwoPaneProps): JSX.Element {
  return (
    <div class="dialog-body two-pane">
      <div class="two-pane-main" role={label ? "region" : undefined} aria-label={label}>{main}</div>
      <div class="two-pane-side">{side}</div>
    </div>
  );
}

// The left pane's top line: what it shows, then `.grow`, then the view's own controls.
export function PaneBar({ children }: { children?: ComponentChildren }): JSX.Element {
  return <div class="pane-bar">{children}</div>;
}

// What scrolls in the left pane (a grid, a list, a table); it takes the room the bar leaves.
export function PaneScroll({ children }: { children?: ComponentChildren }): JSX.Element {
  return <div class="pane-scroll">{children}</div>;
}

// A picture on a stage: the input's ground, centred, as large as the pane allows.
export function DialogStage({ children }: { children?: ComponentChildren }): JSX.Element {
  return <div class="dialog-stage">{children}</div>;
}
