// A row of tabs over one panel at a time: for a dialog whose parts are different things, where
// .fseg (two to four views of the same thing) would be the wrong shape. Left and right move
// between the tabs, as a tablist does. `tabs` is [[id, label, marked?]]; a marked tab shows a dot.
// `vertical` stands them in a column (a settings side list): up and down move, and a string in
// `tabs` is a group's head over the tabs after it. In a row, the string "|" is a thin rule between
// groups of tabs (the catalog's things, views and setup).

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";

type Tab = readonly [id: string, label: Children, marked?: boolean];

// The rule between groups in a row of tabs.
export const SEP = "|";

type TabsProps = {
  label: string;
  tabs: ReadonlyArray<Tab | string>;
  value: string;
  onChange: (id: string) => void;
  className?: string;
  vertical?: boolean;
};

export function Tabs({ label, tabs, value, onChange, className = "", vertical = false }: TabsProps): JSX.Element {
  const ids = tabs.flatMap((tab) => (typeof tab === "string" ? [] : [tab[0]]));
  const move = (e: KeyboardEvent, id: string) => {
    const on = vertical ? ["ArrowDown", "ArrowUp"] : ["ArrowRight", "ArrowLeft"];
    const step = e.key === on[0] ? 1 : e.key === on[1] ? -1 : 0;
    if (!step) return;
    e.preventDefault();
    const next = ids[(ids.indexOf(id) + step + ids.length) % ids.length];
    onChange(next);
    const strip = (e.currentTarget as HTMLElement).parentElement;
    strip?.querySelector<HTMLElement>(`[data-tab="${next}"]`)?.focus();
  };
  return (
    <div class={"tabstrip" + (vertical ? " vertical" : "") + (className ? " " + className : "")} role="tablist"
      aria-label={label} aria-orientation={vertical ? "vertical" : undefined}>
      {tabs.map((tab, at) => typeof tab === "string"
        ? (tab === SEP && !vertical
          ? <span key={"sep:" + at} class="tabstrip-sep" role="presentation"></span>
          : <span key={"head:" + tab} class="tabstrip-head" role="presentation">{tab}</span>)
        : <TabButton key={tab[0]} tab={tab} on={tab[0] === value} onPick={onChange} onKeyDown={move} />)}
    </div>
  );
}

type TabButtonProps = {
  tab: Tab;
  on: boolean;
  onPick: (id: string) => void;
  onKeyDown: (e: KeyboardEvent, id: string) => void;
};

function TabButton({ tab: [id, label, marked], on, onPick, onKeyDown }: TabButtonProps): JSX.Element {
  return (
    <button type="button" role="tab" data-tab={id} class={"tabstrip-tab" + (on ? " on" : "")} aria-selected={on}
      tabindex={on ? 0 : -1} onClick={() => onPick(id)} onKeyDown={(e) => onKeyDown(e, id)}>
      {label}{marked && <span class="tabstrip-dot" title={t("unsaved changes")}></span>}
    </button>
  );
}
