// The sheets open as tabs on the sheet place (editor tabs canvas 2026-12-22, Q4 B; before it a
// select, build places rethink canvas 2026-11-17): a tab per open sheet, the first frame of the set
// it is packed from, its name, its sets and sprites (or *not packed yet*). Opening one opens the set
// it is packed from (services/sheets.py). "open a sheet ▾" lists the game's sheets with no tab,
// "+ new sheet from <set>…" (a sheet of its own name started from the open set) and "all sheets, in
// assets →". × closes a tab; closing the last leaves no set open. The tabs are the game's.

import type { JSX } from "preact";
import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { TabStrip } from "../../ui/tab_strip.js";
import type { StripTab } from "../../ui/tab_strip.js";
import { workingWhile } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { joined } from "../../lib/format.js";
import { useAnswer } from "../../lib/hooks.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { SET_NAME_MAX } from "../../shared/replace_set.js";
import { t, tn } from "../../lib/i18n.js";
import { isSame, nearestLeft, readOpenSheets, sheetsReconciled, writeOpenSheets } from "./open_tabs.js";
import type { OpenSheets } from "./open_tabs.js";
import { SetThumb } from "./set_tabs.js";
import { afterUnmount, useTabMoves } from "./use_tab_moves.js";
import type { BuildState } from "./build_setbar.js";
import type { BuildBase } from "./build.js";

type SheetRow = Schema<"SheetRow">;
const NEW_SHEET = "+new-sheet";
const ALL_SHEETS = "+all-sheets";

// The sheet shown: the open one, or the open set's own.
export const shownSheet = (state: BuildState): string | null => (state.active ? state.sheet ?? state.active : null);

// The open sheets, held as the game's, read again into the sheets there are now.
function useOpenSheets(build: BuildBase, state: BuildState, rows: SheetRow[] | null) {
  const [open, setOpen] = useState<OpenSheets | null>(readOpenSheets);
  const held = useRef(open);
  const moves = useTabMoves(state, build.reread, build.showBanner);
  const commit = (next: OpenSheets) => {
    if (isSame(next, held.current)) return;
    held.current = next;
    setOpen(next);
    writeOpenSheets(next);
  };
  useEffect(() => {
    if (!rows || (!state.active && !held.current)) return;
    // On its way to another tab, the state still names the one before.
    const shown = moves.isSettled() ? shownSheet(state) : null;
    commit(sheetsReconciled(held.current, new Set([...rows.map((row) => row.name), ...state.sets.map((set) => set.name)]), shown));
  }, [state, rows]);
  // A set's own sheet not packed yet is no sheet of the list: its set opens, on its own sheet.
  const openSheet = (name: string) => {
    const isSet = !!rows && !rows.some((row) => row.name === name);
    const work = (): Promise<unknown> => (isSet ? api.build.open(name) : api.build.openSheet(name));
    return moves.go(name, () => workingWhile(build.showBanner, t("opening {name}…", { name }), work()));
  };
  const closeSheets = (names: ReadonlyArray<string>) => {
    const now = held.current;
    if (!now) return;
    const shown = moves.target(shownSheet(state));
    commit({ sheets: now.sheets.filter((one) => !names.includes(one)), active: now.active && names.includes(now.active) ? null : now.active });
    if (shown === null || !names.includes(shown)) return;
    const next = nearestLeft(now.sheets, (one) => one === shown, (one) => names.includes(one));
    if (next) { openSheet(next); return; }
    // The last tab: the page goes first, as a set's does (use_open_sets.ts).
    build.leave();
    moves.go(null, () => afterUnmount().then(api.build.close));
  };
  return { open, openSheet, closeSheets };
}

function sheetTab(name: string, rows: SheetRow[], state: BuildState): StripTab {
  const row = rows.find((one) => one.name === name);
  const sub = row && row.packed
    ? `${tn(row.sets.length, "{n} set", "{n} sets")} · ${tn(row.frames, "{n} sprite", "{n} sprites")}`
    : t("not packed yet");
  // Until the sheets are read, a sheet named apart has no set to show the first frame of.
  const named = name === shownSheet(state) ? state.active : state.sets.find((one) => one.name === name)?.name;
  const set = row && row.sets.length ? row.sets[0] : named;
  return { id: name, name, sub, lead: set ? <SetThumb name={set} /> : undefined };
}

function openItems(rows: SheetRow[], open: ReadonlyArray<string>, set: string | null): MenuItem[] {
  const listed: MenuItem[] = rows.filter((row) => !open.includes(row.name)).map((row) => ({ id: row.name, label: row.name,
    desc: joined(row.packed ? tn(row.frames, "{n} frame", "{n} frames") : t("not packed yet"), row.sets.join(", ")) }));
  return [
    ...listed,
    ...(set ? [{ id: NEW_SHEET, label: t("+ new sheet from {set}…", { set }), desc: t("a sheet of its own name, packed from the open set") }] : []),
    "divider",
    { id: ALL_SHEETS, label: t("all sheets, in assets →") },
  ];
}

export function SheetTabs({ build, state }: { build: BuildBase; state: BuildState }): JSX.Element {
  const [isNaming, setNaming] = useState(false);
  const [list] = useAnswer(() => api.build.sheets(), [state.active ?? "", state.sheet ?? "", build.tick], { onError: build.showBanner.error });
  const rows = list ? list.sheets : null;
  const { open, openSheet, closeSheets } = useOpenSheets(build, state, rows);
  const names = open ? open.sheets : [];
  const handleNew = (id: string) => {
    if (id === NEW_SHEET) setNaming(true);
    else if (id === ALL_SHEETS) build.props.onBack?.({ place: "assets", params: { state: "all", kind: "sheet" } });
    else openSheet(id);
  };
  const make = (name: string) => api.build.newSheet(name, state.active ?? "").then((answer) => { build.reread(); return answer; });
  return <>
    <TabStrip label={t("open sheets")} className="set-tabs sheet-tabs" tabs={names.map((name) => sheetTab(name, rows || [], state))}
      active={shownSheet(state)} onOpen={openSheet} onClose={(name) => closeSheets([name])} onCloseMany={closeSheets} closeLast closeTitle={t("close this tab; the sheet stays in assets")}
      newLabel={t("open a sheet")} newTitle={t("open another of the game's sheets as a tab")}
      newItems={openItems(rows || [], names, state.active)} onNew={handleNew} />
    {isNaming && <NameDialog title={t("new sheet from {set}", { set: state.active ?? "" })} suggested label={t("sheet name")} max={SET_NAME_MAX}
      value={`${state.active}-sheet`} yes={t("start the sheet")} onYes={make} onClose={() => setNaming(false)} />}
  </>;
}
