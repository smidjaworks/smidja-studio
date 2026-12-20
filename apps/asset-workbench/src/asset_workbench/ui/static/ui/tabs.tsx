// A row of tabs over one panel at a time: for a dialog whose parts are different things, where
// .fseg (two to four views of the same thing) would be the wrong shape. Left and right move
// between the tabs, as a tablist does. `tabs` is [[id, label, marked?]]; a marked tab shows a dot.
// `vertical` stands them in a column (a settings side list): up and down move, and a string in
// `tabs` is a group's head over the tabs after it. The string "|" is a thin rule between groups
// of tabs (the catalog's things, views and setup), in a row or a column.
//
// `panel` is the id of the region the tabs show (`usePanelId`); the element that holds the shown
// tab's part spreads `tabPanel(panel, value)`, so the selected tab controls it and it is named by
// that tab. Where the part is no one element (siblings, a fragment), `TabPanel` holds it in a box
// that takes no place of its own (`.tab-panel`, display: contents):
//
//   const panel = usePanelId();
//   <Tabs label=… tabs=… value={tab} onChange={setTab} panel={panel} />
//   <div class="body" {...tabPanel(panel, tab)}>…</div>   or   <TabPanel panel={panel} value={tab}>…</TabPanel>

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { nextId } from "./anchored_list.js";
import { rovingKeys, tabStop } from "./roving.js";
import { classes } from "../lib/format.js";

type Tab = readonly [id: string, label: Children, marked?: boolean];

// The rule between groups of tabs.
export const SEP = "|";

// A fresh id for the region a Tabs shows, kept for the component's life.
export function usePanelId(): string {
  const [id] = useState(() => nextId("tabpanel"));
  return id;
}

const tabIdOf = (panel: string, id: string): string => `${panel}-tab-${id}`;

// What the element holding the shown tab's part carries: the tabpanel role, its id, its name.
export function tabPanel(panel: string, value: string): { id: string; role: "tabpanel"; "aria-labelledby": string } {
  return { id: panel, role: "tabpanel", "aria-labelledby": tabIdOf(panel, value) };
}

type TabPanelProps = { panel: string; value: string; children?: ComponentChildren };

export function TabPanel({ panel, value, children }: TabPanelProps): JSX.Element {
  return <div class="tab-panel" {...tabPanel(panel, value)}>{children}</div>;
}

type TabsProps = {
  label: string;
  tabs: ReadonlyArray<Tab | string>;
  value: string;
  onChange: (id: string) => void;
  className?: string;
  vertical?: boolean;
  panel?: string;
};

export function Tabs({ label, tabs, value, onChange, className = "", vertical = false, panel }: TabsProps): JSX.Element {
  const ids = tabs.flatMap((tab) => (typeof tab === "string" ? [] : [tab[0]]));
  const move = (event: KeyboardEvent, id: string) => rovingKeys(event, ids, id, onChange, vertical ? "column" : "row");
  const stop = tabStop(ids, value);
  return (
    <div class={classes("tabstrip", vertical && "vertical", className)} role="tablist"
      aria-label={label} aria-orientation={vertical ? "vertical" : undefined}>
      {tabs.map((tab, at) => typeof tab === "string"
        ? (tab === SEP
          ? <span key={"sep:" + at} class="tabstrip-sep" role="presentation"></span>
          : <span key={"head:" + tab} class="tabstrip-head" role="presentation">{tab}</span>)
        : <TabButton key={tab[0]} tab={tab} on={tab[0] === value} isStop={tab[0] === stop} panel={panel} onPick={onChange} onKeyDown={move} />)}
    </div>
  );
}

type TabButtonProps = {
  tab: Tab;
  on: boolean;
  isStop: boolean;
  panel: string | undefined;
  onPick: (id: string) => void;
  onKeyDown: (e: KeyboardEvent, id: string) => void;
};

function TabButton({ tab: [id, label, marked], on, isStop, panel, onPick, onKeyDown }: TabButtonProps): JSX.Element {
  return (
    <button type="button" role="tab" data-tab={id} data-rove={id} class={classes("tabstrip-tab", on && "on")} aria-selected={on}
      id={panel && tabIdOf(panel, id)} aria-controls={panel && on ? panel : undefined}
      tabindex={isStop ? 0 : -1} onClick={() => onPick(id)} onKeyDown={(e) => onKeyDown(e, id)}>
      {label}{marked && <span class="tabstrip-dot" title={t("unsaved changes")}></span>}
    </button>
  );
}
