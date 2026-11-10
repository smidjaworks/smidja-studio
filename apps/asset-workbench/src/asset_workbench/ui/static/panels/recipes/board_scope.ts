// The active board as the recipes place needs it: its groups, for what the next run is made on,
// and how much the read-the-board step will read there (the whole board, or one group and the
// groups inside it, as recipe_steps.py's _scoped reads it; the walk is the board's own,
// making.ts's `insideOf`). A board that could not be read says so (`failed`), not "0 pictures".

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t } from "../../lib/i18n.js";
import { insideOf } from "../board/making.js";
import type { BoardItem } from "../board/model.js";

export type Group = { id: string; name: string };

export type BoardCounts = { pictures: number; notes: number; pages: number; swatches: number; groups: number };

export type BoardScope = { groups: Group[]; items: BoardItem[]; failed: boolean };

export function useBoardScope(): BoardScope {
  const [items, setItems] = useState<BoardItem[]>([]);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let isLive = true;
    api.board.boards()
      .then((list) => api.board.read(list.active))
      .then((board) => { if (isLive) { setItems(board.items as BoardItem[]); setFailed(false); } })
      .catch(() => { if (isLive) { setItems([]); setFailed(true); } });
    return () => { isLive = false; };
  }, []);
  const groups = items.filter((it) => it.kind === "group").map((it) => ({ id: it.id, name: (it.kind === "group" && it.name) || t("a group") }));
  return { groups, items, failed };
}

// The things a run made on `group` reads: the group, what is in it, and what is in a group inside it.
function scoped(items: BoardItem[], group: string | null): BoardItem[] {
  if (!group) return items;
  return items.filter((item) => item.id === group).concat(insideOf(items, group));
}

export function countsOn(items: BoardItem[], group: string | null): BoardCounts {
  const read = scoped(items, group);
  const of = (test: (item: BoardItem) => boolean) => read.filter(test).length;
  return {
    pictures: of((it) => it.kind === "picture"),
    notes: of((it) => it.kind === "note" && !it.page),
    pages: of((it) => it.kind === "note" && !!it.page),
    swatches: of((it) => it.kind === "swatch"),
    groups: of((it) => it.kind === "group" && it.id !== group),
  };
}
