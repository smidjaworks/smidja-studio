// The active board as the recipes place needs it: its groups, for what the next run is made on,
// and how much the read-the-board step will read there (the whole board, or one group and the
// groups inside it, as recipe_steps.py's _scoped reads it).

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";

export type Group = { id: string; name: string };

type Item = { id: string; kind: string; name?: string; group?: string | null; page?: boolean };

export type BoardCounts = { pictures: number; notes: number; pages: number; swatches: number; groups: number };

export type BoardScope = { groups: Group[]; items: Item[] };

export function useBoardScope(): BoardScope {
  const [items, setItems] = useState<Item[]>([]);
  useEffect(() => {
    api.board.boards()
      .then((list) => api.board.read(list.active))
      .then((board) => setItems(board.items as Item[]))
      .catch(() => setItems([]));
  }, []);
  const groups = items.filter((it) => it.kind === "group").map((it) => ({ id: it.id, name: it.name || t("a group") }));
  return { groups, items };
}

// The things a run made on `group` reads: the group, what is in it, and what is in a group inside it.
function scoped(items: Item[], group: string | null): Item[] {
  if (!group) return items;
  const inside = new Set([group]);
  for (let grew = true; grew;) {
    grew = false;
    for (const item of items) {
      if (item.group && inside.has(item.group) && !inside.has(item.id)) { inside.add(item.id); grew = true; }
    }
  }
  return items.filter((item) => inside.has(item.id));
}

export function countsOn(items: Item[], group: string | null): BoardCounts {
  const read = scoped(items, group);
  const of = (test: (item: Item) => boolean) => read.filter(test).length;
  return {
    pictures: of((it) => it.kind === "picture"),
    notes: of((it) => it.kind === "note" && !it.page),
    pages: of((it) => it.kind === "note" && !!it.page),
    swatches: of((it) => it.kind === "swatch"),
    groups: of((it) => it.kind === "group" && it.id !== group),
  };
}
