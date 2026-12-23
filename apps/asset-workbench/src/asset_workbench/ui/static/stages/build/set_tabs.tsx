// The frame sets open as tabs, over edit's and layers' set bar (editor tabs canvas 2026-12-22, the
// base and Q4 B): one tab per open set, its first frame, its name and its frames, the open one
// pressed; × closes a tab (the last one too: nothing open, the sets open lately below). "open a
// set ▾" lists the game's sets that have no tab, grouped as the assets group them, then
// "+ add footage…" and "all frame sets, in assets →". The tabs are the game's (open_tabs.ts).

import type { JSX } from "preact";
import { TabStrip } from "../../ui/tab_strip.js";
import type { StripTab } from "../../ui/tab_strip.js";
import { Thumb } from "../../shared/thumb.js";
import * as api from "../../lib/api.js";
import { joined } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { setGrouping } from "./build_setbar.js";
import type { BuildState, SetRow } from "./build_setbar.js";
import type { BuildBase } from "./build.js";
import type { OpenSetTabs } from "./use_open_sets.js";

const ALL_SETS = "+all-sets";
const ADD_FOOTAGE = "+add-footage";

// A small first frame before a tab's or a row's name.
export function SetThumb({ name }: { name: string }): JSX.Element {
  return <span class="dd-thumb set-thumb" aria-hidden="true"><Thumb src={api.framesets.thumbUrl(null, name, 56, 0)} fallback={name.slice(0, 1)} /></span>;
}

// The open set counts its current version's frames, as its bar's version says them.
export function framesOf(state: BuildState, set: SetRow): number {
  const held = state.versions;
  const now = held && set.name === state.active ? held.versions.find((each) => each.n === held.current) : undefined;
  return now ? now.count : set.count;
}

function setTab(state: BuildState, name: string): StripTab {
  const set = state.sets.find((one) => one.name === name);
  const frames = set ? tn(framesOf(state, set), "{n} frame", "{n} frames") : "";
  return { id: name, name, sub: frames, lead: <SetThumb name={name} />, title: set && set.from ? t("made from {set}", { set: set.from }) : undefined };
}

// The sets with no tab yet, under their characters (or their footage), then the ways elsewhere.
function openItems(build: BuildBase, state: BuildState, open: ReadonlyArray<string>): MenuItem[] {
  const { listed, groupOf } = setGrouping(state.sets.filter((set) => !open.includes(set.name)), build.characters, build.props.game);
  const rows: MenuItem[] = listed.map((set) => ({ id: set.name, label: set.name, group: groupOf(set) || undefined,
    desc: joined(tn(framesOf(state, set), "{n} frame", "{n} frames"), set.from && t("made from {set}", { set: set.from })) }));
  return [
    ...rows,
    ...(rows.length ? ["divider" as const] : []),
    ...(build.props.onFootage ? [{ id: ADD_FOOTAGE, label: t("+ add footage to {game}…", { game: build.props.game || t("this game") }) }] : []),
    { id: ALL_SETS, label: t("all frame sets, in assets →"), desc: t("every set of this game: sizes, what uses them, remove") },
  ];
}

export function SetTabs({ build, state, tabs }: { build: BuildBase; state: BuildState; tabs: OpenSetTabs }): JSX.Element {
  const names = tabs.open ? tabs.open.sets.map((tab) => tab.name) : [];
  const { onFootage, onManage } = build.props;
  const handleNew = (id: string) => {
    if (id === ALL_SETS) onManage();
    else if (id === ADD_FOOTAGE) onFootage?.();
    else tabs.openSet(id);
  };
  return <TabStrip label={t("open frame sets")} className="set-tabs" tabs={names.map((name) => setTab(state, name))}
    active={state.active} onOpen={tabs.openTab} onClose={(name) => tabs.closeTabs([name])} onCloseMany={tabs.closeTabs} closeLast
    closeTitle={t("close this tab; the set stays in assets")}
    newLabel={t("open a set")} newTitle={t("open another of the game's frame sets as a tab")}
    newItems={openItems(build, state, names)} onNew={handleNew} />;
}
