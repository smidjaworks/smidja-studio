// The properties panel at the right of the edit workspace, as docks of tabs (ui/panel_tabs.tsx,
// canvas 2026-10-31 9B): background removal as an explicit action with its knobs, the selection,
// the set's colours as groups and the look laid on them (canvas 2026-11-13, F1),
// the size the whole set is resized to (or saved at when the host keeps no sets), the anchors,
// the batch of checked frames, the history and the set's versions (3B). Each dock shows its one tab, so two are on screen
// at once; where they sit is the person's (a pref). A tab that acts on frames says on which at its
// head (the scope row), and one that holds something live has a dot (9C). The save foot stays
// under every dock. Props only; the arithmetic behind every button lives in index.tsx and store.ts.
// Each tab is a panel_*.tsx of its own.

import type { JSX } from "preact";
import { IconAnchor, IconCheck, IconClock, IconContrast, IconExpand, IconFilm, IconHistory, IconLasso, IconPalette } from "../../../ui/icons.js";
import { PanelTabs } from "../../../ui/panel_tabs.js";
import type { DockLayout, PanelTab } from "../../../ui/panel_tabs.js";
import { BackgroundTab, bgSummary } from "./panel_background.js";
import type { BackgroundTabProps } from "./panel_background.js";
import { SelectionTab } from "./panel_selection.js";
import type { SelectionTabProps } from "./panel_selection.js";
import { ColoursTab, coloursSummary } from "./panel_colours.js";
import type { ColoursTabProps } from "./panel_colours.js";
import { SizeTab, sizeSummary } from "./panel_size.js";
import type { SizeTabProps } from "./panel_size.js";
import { AnchorsTab, anchorsSummary } from "./panel_anchors.js";
import type { AnchorsTabProps } from "./panel_anchors.js";
import { FramesTab, HistoryTab } from "./panel_frames.js";
import type { FramesTabProps, HistoryTabProps } from "./panel_frames.js";
import { VersionsTab, versionsSummary } from "./panel_versions.js";
import type { VersionsTabProps } from "./panel_versions.js";
import { NewSetMenu } from "./new_set_menu.js";
import { replacesNow } from "./save_choice.js";
import type { SaveChoice } from "./save_choice.js";
import type { MenuButtonType } from "./panel_anchors.js";
import { clock } from "./panel_parts.js";
import type { KeepState } from "./keptwork.js";
import { t, tw, w } from "../../../lib/i18n.js";

// The tabs, and the docks they start in: what acts on the pixels above, what reads the set below.
export const TABS: PanelTab[] = [
  { id: "background", label: w("background"), Icon: IconContrast },
  { id: "selection", label: w("selection"), Icon: IconLasso },
  // The colour work is long (groups, knobs, looks): shown, it has the whole column.
  { id: "colours", label: w("colours"), Icon: IconPalette, solo: true },
  { id: "size", label: w("size"), Icon: IconExpand },
  { id: "anchors", label: w("anchors"), Icon: IconAnchor },
  { id: "frames", label: w("frames"), Icon: IconFilm },
  { id: "history", label: w("history"), Icon: IconClock },
  { id: "versions", label: w("versions"), Icon: IconHistory },
];
export const TAB_IDS = TABS.map((tab) => tab.id);
export const DEFAULT_DOCKS: DockLayout = {
  docks: [
    { tabs: ["background", "selection", "colours"], active: "background", folded: false, grow: 1 },
    { tabs: ["size", "anchors", "frames", "history", "versions"], active: "size", folded: false, grow: 1 },
  ],
  folded: false,
};

// Each tab's props, by its id.
export type PanelParts = {
  background: BackgroundTabProps;
  selection: SelectionTabProps;
  colours: ColoursTabProps;
  size: SizeTabProps;
  anchors: AnchorsTabProps;
  frames: FramesTabProps;
  history: HistoryTabProps;
  versions: VersionsTabProps;
};
type TabId = keyof PanelParts;

// A tab holding something live: the dot's kind and why.
export type PanelDots = Partial<Record<TabId, ["info" | "warn", string] | null>>;

// The save foot: reset, save and what the hand work's keeping says; with a host that keeps versions,
// `choice` (what the save makes of the current, 3A) and the MenuButton its "…" is drawn with.
export type PanelFoot = {
  canReset: boolean; onReset: () => void; busy: boolean; saved: boolean; keep: KeepState; onSaveAndContinue: () => void;
  choice: SaveChoice | null; MenuButton: MenuButtonType | null;
};

// What each tab is set to, in the few words its title has room for (a tab says it on hover).
function titles(parts: PanelParts): Record<TabId, string> {
  const { selection: sel, frames: fr, history: hist } = parts;
  return {
    background: bgSummary(parts.background.bg),
    selection: sel.count ? `${sel.count} px · ${tw(sel.select.mode)}` : `${t("none")} · ${tw(sel.select.mode)} ${sel.select.width}px`,
    colours: coloursSummary(parts.colours.colours),
    size: sizeSummary(parts.size.resize, parts.size.info),
    anchors: anchorsSummary(parts.anchors.held, parts.anchors.active, parts.anchors.frameCount),
    frames: t("{n}/{count} cleaned", { n: fr.cleaned.size, count: fr.frames.length }),
    history: hist.frame ? t("{n}/{count} steps", { n: hist.frame.cursor, count: hist.frame.ops.length }) : "",
    versions: versionsSummary(parts.versions.held),
  };
}

type PanelPartProps = { id: TabId; parts: PanelParts };

// One tab's body, by its id, with its props.
function PanelPart({ id, parts }: PanelPartProps): JSX.Element {
  if (id === "background") return <BackgroundTab {...parts.background} />;
  if (id === "selection") return <SelectionTab {...parts.selection} />;
  if (id === "colours") return <ColoursTab {...parts.colours} />;
  if (id === "size") return <SizeTab {...parts.size} />;
  if (id === "anchors") return <AnchorsTab {...parts.anchors} />;
  if (id === "frames") return <FramesTab {...parts.frames} />;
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

// What the save button says: moving on once saved, else what the save makes (3A).
function saveLabel(foot: PanelFoot): string {
  if (foot.saved) return t("continue to sheet →");
  if (foot.choice && replacesNow(foot.choice)) return t("replace v{n} · continue to sheet →", { n: foot.choice.current });
  return t("save & continue to sheet →");
}

type SaveButtonProps = { foot: PanelFoot; label: string };

// The filled save, and beside it the "…" saying what it makes of the current version (new_set_menu.tsx).
function SaveButton({ foot, label }: SaveButtonProps): JSX.Element {
  const { choice, MenuButton } = foot;
  const replacing = !foot.saved && !!choice && replacesNow(choice);
  return (
    <div class="take-row">
      <button class={"btn filled" + (replacing ? " stacked" : "")} disabled={foot.busy} onClick={foot.onSaveAndContinue}>
        {replacing ? <><span>{label}</span><small>{t("v{n} goes, its number is not used again", { n: choice!.current })}</small></> : label}
      </button>
      {choice && MenuButton && !foot.saved && <NewSetMenu MenuButton={MenuButton} disabled={foot.busy} />}
    </div>
  );
}

// `own`, the edit page of one picture's foot (single.tsx), takes the save's place.
type EditPanelProps = { layout: DockLayout; onLayout: (layout: DockLayout) => void; parts: PanelParts; dots: PanelDots; foot: PanelFoot; own?: JSX.Element | null };

// `layout` is where the tabs sit (ui/panel_tabs.tsx), `onLayout` hears a change; `parts[id]` are each
// tab's props; `dots` ({ id: [kind, why] }) the tabs holding something live; `foot` is
// {canReset, onReset, busy, saved, keep, onSaveAndContinue}.
export function EditPanel({ layout, onLayout, parts, dots, foot, own = null }: EditPanelProps): JSX.Element {
  const words = titles(parts);
  const tabs = TABS.map((tab) => {
    const dot = dots[tab.id as TabId]; // TABS lists the parts' ids
    return { ...tab, label: tw(tab.label), title: words[tab.id as TabId], dot: dot ? dot[0] : null, dotTitle: dot ? dot[1] : undefined }; // the same
  });
  const save = saveLabel(foot);
  return <PanelTabs className="edit-panel" label={t("properties")} tabs={tabs} layout={layout} onLayout={onLayout}
    render={(id) => <PanelPart key={id} id={id as TabId} parts={parts} />} // the dock renders the tabs TABS lists
    foot={own || <div class="panel-foot">
      <KeepNote keep={foot.keep} />
      <button class="btn tonal small" disabled={!foot.canReset} onClick={foot.onReset}>
        {t("reset frame")}
      </button>
      <SaveButton foot={foot} label={save} />
    </div>}
    footFolded={own || <div class="panel-foot folded">
      <button type="button" class="btn filled square" disabled={foot.busy} title={save} aria-label={save}
        onClick={foot.onSaveAndContinue}><IconCheck size="sm" /></button>
    </div>} />;
}
