// A rail on the window's right edge that is closed until asked for (history, jobs): unpinned it is
// the shared Drawer over the page, under the title bar (`.rail-layer` places it), with a scrim that
// closes it; pinned (the `PinButton` in its head) it is a column beside the page (`.rail.docked`).
// Escape is its holder's to hear (`escape={false}`: the shell keymap closes it, app/activity.ts).
// Opened, it takes the focus, so the keyboard works at once. `actions` sit in its head before the
// pin (the jobs bar's *open as a page*).

import type { ComponentChildren, JSX } from "preact";
import { t } from "../lib/i18n.js";
import { Drawer } from "./drawer.js";
import { IconX } from "./icons.js";
import { PinButton } from "./pin_button.js";

// The rail's own words: its title, what a screen reader calls it, and its close and pin buttons.
export type RailWords = { title: string; label: string; close: string; pin: string; unpin: string };

type RailProps = {
  words: RailWords;
  pinned: boolean;
  // Unpinned only: whether the drawer shows (it slides away as this turns false).
  open?: boolean;
  count?: ComponentChildren;
  actions?: ComponentChildren;
  className?: string;
  onPin: () => void;
  onClose: () => void;
  children?: ComponentChildren;
};

export function Rail({ words, pinned, open = true, count = null, actions = null, className = "", onPin, onClose, children }: RailProps): JSX.Element | null {
  const head = <><span class="rail-title">{words.title}</span>{count}</>;
  const pin = <PinButton isPinned={pinned} onPin={onPin} title={pinned ? t("unpin: show it only when opened") : t("pin beside the page")}
    label={pinned ? words.unpin : words.pin} />;
  const classes = className ? " " + className : "";
  if (!pinned) {
    return (
      <Drawer open={open} scrim scrimCloses escape={false} autoFocus closeLabel={words.close} className={"rail rail-drawer" + classes}
        label={words.label} title={head} actions={<>{actions}{pin}</>} onClose={onClose}>
        {children}
      </Drawer>
    );
  }
  return (
    <aside class={"rail docked" + classes} aria-label={words.label}>
      <div class="rail-head">
        {head}
        <span class="grow"></span>
        {actions}
        {pin}
        <button type="button" class="icon-btn" title={words.close} aria-label={words.close} onClick={onClose}><IconX size="md" /></button>
      </div>
      {children}
    </aside>
  );
}
