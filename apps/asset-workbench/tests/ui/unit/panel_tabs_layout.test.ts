// The layout of a panel's docks of tabs (ui/panel_tabs_layout.ts): a saved one put right, a tab
// moved, one dock open at a time, a tab with the whole column.

import assert from "node:assert/strict";
import { test } from "node:test";
import { backToDocks, conformDocks, dockMenuItems, foldedDock, laidOut, moveTab, nudgedHeight, pickedFromDockMenu, pickedTab, showTab, shownTabs, soloDock } from "../../../src/asset_workbench/ui/static/ui/panel_tabs_layout.js";
import type { DockLayout } from "../../../src/asset_workbench/ui/static/ui/panel_tabs_layout.js";

const IDS = ["a", "b", "c", "d"];
const FALLBACK: DockLayout = { docks: [{ tabs: ["a", "b"], active: "a" }, { tabs: ["c", "d"], active: "c" }] };
const conformed = (saved: unknown): DockLayout => conformDocks(saved, IDS, FALLBACK);
const start = (): DockLayout => conformed(null);
const solo = (): DockLayout => showTab(start(), "b", true);
// Each dock as its tabs and the one it shows: "ab:a".
const docksOf = (layout: DockLayout): string[] => layout.docks.map((dock) => `${dock.tabs.join("")}:${dock.active}`);

test("a saved layout is mended against the tabs there are", () => {
  assert.deepEqual(docksOf(start()), ["ab:a", "cd:c"]);
  assert.deepEqual(docksOf(conformed({ docks: [{ tabs: ["x", "b", "b"], active: "x" }, { tabs: [] }] })), ["bacd:b"]);
  for (const unread of ["", 3, { docks: "x" }, { docks: [] }]) assert.deepEqual(docksOf(conformed(unread)), ["ab:a", "cd:c"]);
  assert.deepEqual(docksOf(conformed({ docks: [null, { tabs: 3 }] })), ["abcd:a"]);
  assert.deepEqual(conformed({ docks: [{ tabs: IDS, active: "a", grow: -2 }] }).docks[0].grow, 1);
});

test("a moved tab lands where asked, and a dock it leaves empty goes", () => {
  assert.deepEqual(docksOf(moveTab(start(), "b", { dock: 0, at: 0 })), ["ba:b", "cd:c"]);
  assert.deepEqual(docksOf(moveTab(start(), "a", { dock: 1, at: 1 })), ["b:b", "cad:a"]);
  assert.deepEqual(docksOf(moveTab(moveTab(start(), "a", { dock: 1 }), "b", { dock: 1 })), ["cdab:b"]);
  assert.deepEqual(docksOf(moveTab(start(), "d", { newDock: 0 })), ["d:d", "ab:a", "c:c"]);
  const same = start();
  assert.equal(moveTab(same, "a", { dock: 7 }), same);
});

test("a tab shown unfolds the panel", () => {
  assert.deepEqual(shownTabs({ ...start(), folded: true }), []);
  assert.deepEqual(shownTabs(showTab({ ...start(), folded: true }, "d")), ["a", "d"]);
});

test("in a low window one dock is open: the front tab's, else the first", () => {
  const openIn = (layout: DockLayout): string[] => laidOut(layout, true).docks.map((dock) => (dock.folded ? "-" : "+") + dock.active);
  assert.deepEqual(openIn(start()), ["+a", "-c"]);
  assert.deepEqual(openIn(showTab(start(), "d")), ["-a", "+d"]);
  // Folding the open one opens the other.
  assert.deepEqual(openIn(foldedDock(start(), 1, true)), ["-a", "+c"]);
  assert.deepEqual(openIn(foldedDock(start(), 0, true)), ["-a", "+c"]);
  assert.deepEqual(openIn(solo()), ["+b", "+c"]);
});

test("a solo tab has the column, and going back restores the docks as they were", () => {
  assert.deepEqual([soloDock(solo()), shownTabs(solo()), docksOf(solo())], [0, ["b"], ["ab:b", "cd:c"]]);
  assert.equal(conformed(solo()).solo, "b");
  assert.deepEqual([soloDock(backToDocks(solo())), shownTabs(backToDocks(solo()))], [-1, ["b", "c"]]);
});

test("another tab picked or shown ends the solo, and one dock alone has none", () => {
  const picked = pickedTab(solo(), 0, "a");
  assert.equal(soloDock(picked), -1);
  assert.equal(conformed(picked).solo, undefined);
  assert.equal(showTab(solo(), "d").solo, undefined);
  assert.equal(soloDock(showTab({ docks: [{ tabs: IDS, active: "a" }] }, "b", true)), -1);
});

test("a solo tab's menu gives the column and takes it back", () => {
  const first = (layout: DockLayout): unknown => { const [item] = dockMenuItems(layout, "b", true); return item !== "divider" && item.label; };
  assert.deepEqual([first(solo()), first(start())], ["back among the docks", "take the whole column"]);
  assert.equal(soloDock(pickedFromDockMenu(start(), "b", "solo")), 0);
  assert.equal(soloDock(pickedFromDockMenu(solo(), "b", "solo")), -1);
});

test("a tab moved down from the last dock gets a dock of its own under it", () => {
  assert.deepEqual(docksOf(pickedFromDockMenu(start(), "d", "down")), ["ab:a", "c:c", "d:d"]);
  assert.deepEqual(docksOf(pickedFromDockMenu(start(), "a", "down")), ["b:b", "cda:a"]);
});

test("the bar between two docks stops before either is gone", () => {
  let layout = start();
  for (let press = 0; press < 30; press++) layout = nudgedHeight(layout, 1, 1);
  const [above, below] = layout.docks.map((dock) => dock.grow ?? 0);
  assert(Math.abs(above + below - 2) < 1e-9 && Math.abs(below - 0.2) < 1e-9, `${above} and ${below}`);
});
