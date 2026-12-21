// The properties panel at the right of the edit workspace, as docks of tabs (ui/panel_tabs.tsx,
// canvas 2026-10-31 9B): background removal as an explicit action with its knobs, the strays it
// left (canvas 4iZcsUGqedUDkCD4tNUeX3, A; only where the host makes takes of the set), the selection,
// the set's colours as groups and the look laid on them (canvas 2026-11-13, F1),
// the size the whole set is resized to (or saved at when the host keeps no sets), the anchors,
// the history and the set's versions (3B). Each dock shows its one tab: two are on screen at once in
// a tall window, one in a low one (canvas 6rWxswnqEiCdUcnMXLvfmu, P1); where they sit is the person's
// (a pref). Over the docks the *work on* row says which frames the tabs' acts land on, the same for
// every tab and tool; a tab that holds something live has a dot (9C). The save foot, the page's one
// filled button, stays under every dock. Props only; the arithmetic behind every button lives in index.tsx and store.ts.
// Each tab is a panel_*.tsx of its own.

import type { JSX } from "preact";
import { IconAnchor, IconCheck, IconClock, IconContrast, IconExpand, IconHistory, IconLasso, IconPalette, IconStrays } from "../../../ui/icons.js";
import { PanelTabs, ScopeRow, conformDocks } from "../../../ui/panel_tabs.js";
import type { DockLayout, PanelTab } from "../../../ui/panel_tabs.js";
import { BackgroundTab, bgSummary } from "./panel_background.js";
import type { BackgroundTabProps } from "./panel_background.js";
import { StraysTab, straysSummary } from "./panel_strays.js";
import type { StraysTabProps } from "./panel_strays.js";
import { SelectionTab } from "./panel_selection.js";
import type { SelectionTabProps } from "./panel_selection.js";
import { ColoursTab, coloursSummary } from "./panel_colours.js";
import type { ColoursTabProps } from "./panel_colours.js";
import { SizeTab, sizeSummary } from "./panel_size.js";
import type { SizeTabProps } from "./panel_size.js";
import { AnchorsTab, anchorsSummary } from "./panel_anchors.js";
import type { AnchorsTabProps } from "./panel_anchors.js";
import { HistoryTab } from "./panel_history.js";
import type { HistoryTabProps } from "./panel_history.js";
import { VersionsTab, versionsSummary } from "./panel_versions.js";
import type { VersionsTabProps } from "./panel_versions.js";
import { SaveSplitButton } from "./new_set_menu.js";
import { replacesNow } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { clock } from "./panel_parts.js";
import type { Scope } from "./panel_parts.js";
import type { KeepState } from "./keptwork.js";
import { t, tw, w } from "../../../lib/i18n.js";
import { IconButton } from "../../../ui/icon_button.js";

// The tabs, and the docks they start in: what acts on the pixels above, what reads the set below.
export const TABS: PanelTab[] = [
  { id: "background", label: w("background"), Icon: IconContrast },
  { id: "strays", label: w("strays"), Icon: IconStrays },
  { id: "selection", label: w("selection"), Icon: IconLasso },
  // The colour work is long (groups, knobs, looks): shown, it has the whole column.
  { id: "colours", label: w("colours"), Icon: IconPalette, solo: true },
  { id: "size", label: w("size"), Icon: IconExpand },
  { id: "anchors", label: w("anchors"), Icon: IconAnchor },
  { id: "history", label: w("history"), Icon: IconClock },
  { id: "versions", label: w("versions"), Icon: IconHistory },
];
export const TAB_IDS = TABS.map((tab) => tab.id);
export const DEFAULT_DOCKS: DockLayout = {
  docks: [
    { tabs: ["background", "strays", "selection", "colours"], active: "background", folded: false, grow: 1 },
    { tabs: ["size", "anchors", "history", "versions"], active: "size", folded: false, grow: 1 },
  ],
  folded: false,
};

// Each tab's props, by its id.
export type PanelParts = {
  background: BackgroundTabProps;
  strays: StraysTabProps | null;
  selection: SelectionTabProps;
  colours: ColoursTabProps;
  size: SizeTabProps;
  anchors: AnchorsTabProps;
  history: HistoryTabProps;
  versions: VersionsTabProps;
};
type TabId = keyof PanelParts;

// A tab holding something live: the dot's kind and why.
export type PanelDots = Partial<Record<TabId, ["info" | "warn", string] | null>>;

// The save foot: the save and what the hand work's keeping says; with a host that keeps versions,
// `choice` (what the save makes of the current, 3A), the save as a new set and the MenuButton its
// caret is drawn with. `onSheet` goes on to the sheet once saved, `onSaveAndSheet` does both at once.
export type PanelFoot = {
  busy: boolean; saved: boolean; keep: KeepState; onSave: () => void; onSheet: () => void; onSaveAndSheet: () => void;
  onNewSet: (() => void) | null;
  choice: SaveChoice | null; MenuButton: MenuButtonType | null;
};

// What each tab is set to, in the few words its title has room for (a tab says it on hover).
function titles(parts: PanelParts): Record<TabId, string> {
  const { selection: sel, history: hist } = parts;
  return {
    background: bgSummary(parts.background.bg),
    strays: parts.strays ? straysSummary(parts.strays.settings) : "",
    selection: sel.count ? `${sel.count} px · ${tw(sel.select.mode)}` : `${t("none")} · ${tw(sel.select.mode)} ${sel.select.width}px`,
    colours: coloursSummary(parts.colours.colours),
    size: sizeSummary(parts.size.resize, parts.size.info),
    anchors: anchorsSummary(parts.anchors.held, parts.anchors.active, parts.anchors.frameCount),
    history: hist.frame ? t("{n}/{count} steps", { n: hist.frame.cursor, count: hist.frame.ops.length }) : "",
    versions: versionsSummary(parts.versions.held),
  };
}

type PanelPartProps = { id: TabId; parts: PanelParts };

// One tab's body, by its id, with its props.
function PanelPart({ id, parts }: PanelPartProps): JSX.Element {
  if (id === "background") return <BackgroundTab {...parts.background} />;
  if (id === "strays") return parts.strays ? <StraysTab {...parts.strays} /> : <></>;
  if (id === "selection") return <SelectionTab {...parts.selection} />;
  if (id === "colours") return <ColoursTab {...parts.colours} />;
  if (id === "size") return <SizeTab {...parts.size} />;
  if (id === "anchors") return <AnchorsTab {...parts.anchors} />;
  if (id === "versions") return <VersionsTab {...parts.versions} />;
  return <HistoryTab {...parts.history} />;
}

type KeepNoteProps = { keep: KeepState };

// The line over the save buttons: when the hand work was last kept on the server (work.py).
function KeepNote({ keep }: KeepNoteProps): JSX.Element | null {
  if (!keep) return null;
  if (keep.state === "failed") {
    return <span class="keep-note failed" role="status" title={keep.error}>{t("work not kept: {why}", { why: keep.error })}</span>;
  }
  return (
    <span class="keep-note" role="status" title={t("your edits are kept on disk as you go; save writes the cutouts")}>
      {keep.state === "keeping" ? t("keeping work…") : t("work kept · {at}", { at: clock(keep.at) })}
    </span>
  );
}

// What the filled button says: what the save makes of the current version (3A), and once it is
// made, the way on.
function saveLabel({ saved, choice }: PanelFoot): string {
  if (saved) return t("open the sheet →");
  if (!choice) return t("save");
  return replacesNow(choice) ? t("replace v{n}", { n: choice.current }) : t("save v{n}", { n: choice.next });
}

type SaveButtonProps = { foot: PanelFoot; label: string };

// The page's one filled button: the save, and joined to it the caret with what it makes of the
// current version and the other ways to save (new_set_menu.tsx); once saved, the way to the sheet.
function SaveButton({ foot, label }: SaveButtonProps): JSX.Element {
  const { choice } = foot;
  if (foot.saved) return <button type="button" class="btn filled" disabled={foot.busy} onClick={foot.onSheet}>{label}</button>;
  const replacing = !!choice && replacesNow(choice);
  return <SaveSplitButton filled stacked={replacing} disabled={foot.busy} onClick={foot.onSave} onSaveAndSheet={foot.onSaveAndSheet} onNewSet={foot.onNewSet}
    MenuButton={choice ? foot.MenuButton : null}
    label={() => (replacing ? <><span>{label}</span><small>{t("v{n} goes, its number is not used again", { n: choice!.current })}</small></> : label)} />;
}

// `own`, the edit page of one picture's foot (single.tsx), takes the save's place.
type EditPanelProps = {
  layout: DockLayout; onLayout: (layout: DockLayout) => void; isLow: boolean; scope: Scope | null; parts: PanelParts; dots: PanelDots; foot: PanelFoot; own?: JSX.Element | null;
};

// `layout` is where the tabs sit (ui/panel_tabs.tsx), `onLayout` hears a change; `parts[id]` are each
// tab's props; `dots` ({ id: [kind, why] }) the tabs holding something live; `scope` the *work on* row,
// null with one frame to work on.
export function EditPanel({ layout, onLayout, isLow, scope, parts, dots, foot, own = null }: EditPanelProps): JSX.Element {
  const words = titles(parts);
  const held = TABS.filter((tab) => parts[tab.id as TabId]); // TABS lists the parts' ids
  const docks = held.length < TABS.length ? conformDocks(layout, held.map((tab) => tab.id), DEFAULT_DOCKS) : layout;
  const tabs = held.map((tab) => {
    const dot = dots[tab.id as TabId]; // TABS lists the parts' ids
    return { ...tab, label: tw(tab.label), title: words[tab.id as TabId], dot: dot ? dot[0] : null, dotTitle: dot ? dot[1] : undefined }; // the same
  });
  const save = saveLabel(foot);
  return <PanelTabs className="edit-panel" label={t("properties")} tabs={tabs} layout={docks} onLayout={onLayout}
    oneOpen={isLow} head={scope && <ScopeRow {...scope} />}
    render={(id) => <PanelPart key={id} id={id as TabId} parts={parts} />} // the dock renders the tabs TABS lists
    foot={own || <div class="panel-foot">
      <KeepNote keep={foot.keep} />
      <SaveButton foot={foot} label={save} />
    </div>}
    footFolded={own || <div class="panel-foot folded">
      <IconButton icon={IconCheck} size="sm" look="btn filled square" disabled={foot.busy} aria-busy={foot.busy} label={save}
        onClick={foot.saved ? foot.onSheet : foot.onSave} />
    </div>} />;
}
