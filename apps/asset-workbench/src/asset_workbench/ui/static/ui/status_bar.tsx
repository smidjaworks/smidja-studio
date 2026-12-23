// The bar across the window's foot (desktop look canvas 2026-12-04, T5), in the window and in a
// browser: on the left a line of words (the place's count and selection), on the right its items,
// each a small button with an optional dot before its words. What the items are is the caller's
// (app/status_bar_items.ts holds them as a list), so a new one is a line there, never a change
// here. A press hands the item and its button to `onItem`, which opens what it opens.

import type { JSX } from "preact";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";

// A dot's colour: answers, behind or held, does not answer, news, not known yet.
export type StatusBarTone = "ok" | "warn" | "danger" | "info" | "unknown";

export type StatusBarItem = {
  id: string;
  text: string;
  tone?: StatusBarTone;
  // the button's name when its words alone would not say enough ("ComfyUI · this PC" is enough)
  label?: string;
  title?: string;
  // open or not, for an item that opens a panel; left out for one that opens nothing over itself
  isOpen?: boolean;
};

type StatusBarProps = {
  line: string;
  items: ReadonlyArray<StatusBarItem>;
  onItem: (item: StatusBarItem, button: HTMLButtonElement) => void;
};

export function StatusBar({ line, items, onItem }: StatusBarProps): JSX.Element {
  return (
    <footer class="status-bar" aria-label={t("status bar")}>
      <span class="status-bar-line">{line}</span>
      <span class="grow"></span>
      {items.map((item) => (
        <button key={item.id} type="button" class={classes("status-bar-item", item.tone)}
          aria-label={item.label} title={item.title} aria-expanded={item.isOpen}
          aria-haspopup={item.isOpen === undefined ? undefined : "dialog"}
          onClick={(event) => onItem(item, event.currentTarget)}>
          {item.tone && <span class="status-dot" aria-hidden="true"></span>}
          {item.text}
        </button>
      ))}
    </footer>
  );
}
