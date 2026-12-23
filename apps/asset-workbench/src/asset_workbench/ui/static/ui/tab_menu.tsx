// The right-click menu of a TabStrip tab (tab_strip.tsx): the place's own entries first, then the
// ways to close, the same on every strip: this one, the others, those on its left or right, all.
// A `fixed` tab never closes, so none of them counts it.

import type { JSX } from "preact";
import { ContextMenu } from "./menus.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";
import type { Point } from "../lib/pointer.js";

type Closable = { id: string; fixed?: boolean };
type Way = "this" | "others" | "left" | "right" | "all";
const CLOSE = "close:";

// The tabs that way closes, seen from the tab `id`.
export function closingOf(tabs: ReadonlyArray<Closable>, id: string, way: Way): string[] {
  const from = tabs.findIndex((tab) => tab.id === id);
  const isMeant: Record<Way, (at: number) => boolean> = {
    this: (at) => at === from, others: (at) => at !== from, left: (at) => from > at, right: (at) => at > from, all: () => true,
  };
  return tabs.filter((tab, at) => !tab.fixed && isMeant[way](at)).map((tab) => tab.id);
}

type TabMenuProps = {
  tabs: ReadonlyArray<Closable>;
  id: string;
  name: string;
  at: Point;
  // Whether any tab may close now: a place that always keeps one open has a single one left.
  canClose: boolean;
  own: ReadonlyArray<MenuItem>;
  onOwn: (item: string) => void;
  onClose: (ids: string[]) => void;
  onDone: () => void;
};

export function TabMenu({ tabs, id, name, at, canClose, own, onOwn, onClose, onDone }: TabMenuProps): JSX.Element {
  const row = (way: Way, label: string, icon?: JSX.Element): MenuItem =>
    ({ id: CLOSE + way, label, icon, disabled: !canClose || closingOf(tabs, id, way).length === 0 });
  const items: MenuItem[] = [
    ...own, ...(own.length ? ["divider" as const] : []),
    row("this", t("close"), <IconX size="md" />), row("others", t("close the others")),
    row("left", t("close those to the left")), row("right", t("close those to the right")),
    "divider", row("all", t("close all")),
  ];
  const handlePick = (item: string) => {
    if (item.startsWith(CLOSE)) onClose(closingOf(tabs, id, item.slice(CLOSE.length) as Way)); // the rows above are Ways
    else onOwn(item);
  };
  return <ContextMenu at={at} label={t("the tab {name}", { name })} items={items} onPick={handlePick} onClose={onDone} />;
}
