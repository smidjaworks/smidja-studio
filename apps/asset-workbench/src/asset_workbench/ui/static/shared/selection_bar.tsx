// The bar a selection brings up, and the red "remove N…" every one of them ends with.

import type { ComponentChildren, JSX } from "preact";
import { IconButton } from "../ui/icon_button.js";
import { IconX } from "../ui/icons.js";
import { t } from "../lib/i18n.js";

type SelectionBarProps = {
  count: number;
  label: string;
  onClear: () => void;
  under?: ComponentChildren;
  // Before the count: the pictures selected.
  lead?: ComponentChildren;
  children?: ComponentChildren;
};

// Floats over the grid, docked above the key hints, so no tile moves. The count (its x clears the
// selection), then the caller's actions in one row; `under` goes beneath that row. `label` names
// what is selected ("selected images").
export function SelectionBar({ count, label, onClear, under = null, lead = null, children }: SelectionBarProps): JSX.Element {
  return <div class="bulk" role="group" aria-label={label}>
    <div class="bulk-row">
      {lead}
      <span class="bulk-count">{t("{n} selected", { n: count })}
        <IconButton icon={IconX} size="sm" label={t("deselect")} hint={t("deselect (esc)")} onClick={onClear} /></span>
      {children}
    </div>
    {under}
  </div>;
}

type RemoveSelectedProps = { count: number; onClick: () => void };

// The last thing in every selection bar (canvas 2026-10-23, 4A): a line, then a red
// "remove N…" that asks before anything goes.
export function RemoveSelected({ count, onClick }: RemoveSelectedProps): JSX.Element {
  return <><span class="bulk-rule" aria-hidden="true"></span>
    <button type="button" class="btn text danger small" onClick={onClick}>{t("remove {n}…", { n: count })}</button></>;
}
