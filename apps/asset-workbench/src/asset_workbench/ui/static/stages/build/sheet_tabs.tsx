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
import { useAnswer } from "../../lib/hooks.js";
import { NameDialog } from "../../shared/name_dialog.js";
import { t, tn } from "../../lib/i18n.js";
import { isSame, neighbour, readOpenSheets, sheetsReconciled, writeOpenSheets } from "./open_tabs.js";
import type { OpenSheets } from "./open_tabs.js";
import { SetThumb } from "./set_tabs.js";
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
  useEffect(() => {
    if (!rows || (!state.active && !held.current)) return;
    const next = sheetsReconciled(held.current, new Set([...rows.map((row) => row.name), ...state.sets.map((set) => set.name)]), shownSheet(state));
    if (isSame(next, held.current)) return;
    held.current = next;
    setOpen(next);
    writeOpenSheets(next);
  }, [state, rows]);
  const opened = (work: Promise<unknown>, name: string) => workingWhile(build.showBanner, t("opening {name}…", { name }), work)
    .then(build.reread).catch((error) => build.showBanner.error(error as Error));
  // A set's own sheet not packed yet is no sheet of the list: its set opens, on its own sheet.
  const openSheet = (name: string) => opened(rows && !rows.some((row) => row.name === name) ? api.build.open(name) : api.build.openSheet(name), name);
  const closeSheet = (name: string) => {
    const now = held.current;
    if (!now) return;
    const at = now.sheets.indexOf(name);
    const next = { sheets: now.sheets.filter((one) => one !== name), active: now.active === name ? null : now.active };
    held.current = next;
    setOpen(next);
    writeOpenSheets(next);
    if (name !== shownSheet(state)) return;
    const other = neighbour(now.sheets, at);
    if (other) openSheet(other);
    else api.build.close().then(build.reread).catch((error) => build.showBanner.error(error as Error));
  };
  return { open, openSheet, closeSheet };
}

function sheetTab(name: string, rows: SheetRow[], state: BuildState): StripTab {
  const row = rows.find((one) => one.name === name);
  const sub = row && row.packed
    ? `${tn(row.sets.length, "{n} set", "{n} sets")} · ${tn(row.frames, "{n} sprite", "{n} sprites")}`
    : t("not packed yet");
  const set = row && row.sets.length ? row.sets[0] : name === shownSheet(state) ? state.active : name;
  return { id: name, name, sub, lead: set ? <SetThumb name={set} /> : undefined };
}

function openItems(rows: SheetRow[], open: ReadonlyArray<string>, set: string | null): MenuItem[] {
  const listed: MenuItem[] = rows.filter((row) => !open.includes(row.name)).map((row) => ({ id: row.name, label: row.name,
    desc: [row.packed ? tn(row.frames, "{n} frame", "{n} frames") : t("not packed yet"), row.sets.join(", ")].filter(Boolean).join(" · ") }));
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
  const { open, openSheet, closeSheet } = useOpenSheets(build, state, rows);
  const names = open ? open.sheets : [];
  const handleNew = (id: string) => {
    if (id === NEW_SHEET) setNaming(true);
    else if (id === ALL_SHEETS) build.props.onBack?.({ place: "assets", params: { state: "all", kind: "sheet" } });
    else openSheet(id);
  };
  const make = (name: string) => api.build.newSheet(name, state.active ?? "").then((answer) => { build.reread(); return answer; });
  return <>
    <TabStrip label={t("open sheets")} className="set-tabs sheet-tabs" tabs={names.map((name) => sheetTab(name, rows || [], state))}
      active={shownSheet(state)} onOpen={openSheet} onClose={closeSheet} closeLast closeTitle={t("close this tab; the sheet stays in assets")}
      newLabel={t("open a sheet")} newTitle={t("open another of the game's sheets as a tab")}
      newItems={openItems(rows || [], names, state.active)} onNew={handleNew} />
    {isNaming && <NameDialog title={t("new sheet from {set}", { set: state.active ?? "" })} suggested label={t("sheet name")} max={64}
      value={`${state.active}-sheet`} yes={t("start the sheet")} onYes={make} onClose={() => setNaming(false)} />}
  </>;
}
