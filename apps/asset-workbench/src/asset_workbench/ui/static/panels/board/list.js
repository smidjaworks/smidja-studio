"use strict";

// The board's list (board sidebar canvas 2026-11-01: A + E + F2 + G2, with B's find): everything
// on the board in a strip at its left, the shared layers strip (shared/layers_strip.js). Rows are
// in reading order, as the markdown export reads a board: the groups top to bottom, then left to
// right, each with its things under it, then the things in no group. A group folds; one holding
// something selected stays open. The list and the board are one selection: a click selects (shift
// or ctrl adds) and brings the thing into view when it is off screen, the pointer over a row rings
// the thing on the board, a double-click renames what has a name and frames the rest, the
// right-click is the thing's own menu. Dragging a row onto a group puts it in that group's frame;
// onto a row in no group, out of its group. The selected thing's relations are the foot.

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { t, tn } from "../../lib/i18n.js";
import { TextField } from "../../ui/fields.js";
import { LayersStrip } from "../../shared/layers_strip.js";
import { isContainer, kindFor, nameOf } from "./kinds.js";
import { membersOf } from "./model.js";
import { Relations } from "./selection_bar.js";

// Top to bottom, then left to right.
const byReading = (a, b) => a.y - b.y || a.x - b.x;

// What the find field looks through: a thing's name and a note's words.
const matches = (it, q) => !q || nameOf(it).toLowerCase().includes(q) || (it.text || "").toLowerCase().includes(q);

/**
 * `selection` the ids selected (the sentence writer's ticks while `ticking`), `hover` the id ringed.
 * `onPick(id, event)`, `onShow(id)` (frame it), `onRename(id, name)`, `onHover(id | null)`,
 * `onMenu(id, at)`, `onMoveInto(id, groupId | null)`, `onRelation(edgeId)`; `nameAsk` ({ id })
 * starts typing a name; `waiting` while the pen is held (the rows wait).
 */
export function BoardList({ doc, selection, open, onOpen, onPick, onShow, onRename, onHover, onMenu, onMoveInto, onRelation,
  nameAsk = null, waiting = false }) {
  const [folded, setFolded] = useState(() => new Set());
  const [find, setFind] = useState("");
  const q = find.trim().toLowerCase();
  const relations = (id) => doc.edges.filter((e) => e.from === id || e.to === id).length;
  const rowOf = (it, depth, fold = null) => {
    const kind = kindFor(it);
    const Icon = kind.icon(it);
    const rel = relations(it.id);
    const line = isContainer(it) ? `${kind.line(it)} · ${tn(membersOf(doc.items, it.id).length, "{n} thing", "{n} things")}` : kind.line(it);
    return {
      id: it.id, name: nameOf(it), depth, fold, on: selection.has(it.id), eye: false, renamable: !!kind.named,
      kind: rel ? `${line} · ${tn(rel, "{n} relation", "{n} relations")}` : line,
      thumb: kind.thumb?.(it) || html`<span class="layer-thumb icon"><${Icon} size="lg" /></span>`,
    };
  };
  const rows = [];
  const groups = doc.items.filter(isContainer).sort(byReading);
  const ids = new Set(groups.map((g) => g.id));
  for (const g of groups) {
    const things = membersOf(doc.items, g.id).sort(byReading);
    const shown = matches(g, q) ? things : things.filter((it) => matches(it, q));
    if (q && !shown.length && !matches(g, q)) continue;
    const isOpen = !!q || !folded.has(g.id) || things.some((it) => selection.has(it.id));
    const fold = things.length ? { open: isOpen, onFold: (on) => setFolded((was) => {
      const next = new Set(was);
      if (on) next.delete(g.id); else next.add(g.id);
      return next;
    }) } : null;
    rows.push(rowOf(g, 0, fold));
    if (isOpen) for (const it of shown) rows.push(rowOf(it, 1));
  }
  for (const it of doc.items.filter((x) => !isContainer(x) && !ids.has(x.group)).sort(byReading)) {
    if (matches(it, q)) rows.push(rowOf(it, 0));
  }
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  // A row dropped on a group goes into it; on a thing, into that thing's group, or out of any.
  const move = (from, to) => {
    const it = byId.get(rows[from].id);
    const at = byId.get(rows[to].id);
    if (!it || !at || isContainer(it)) return;
    onMoveInto(it.id, isContainer(at) ? at.id : (ids.has(at.group) ? at.group : null));
  };
  const one = selection.size === 1 ? byId.get([...selection][0]) : null;
  return html`<${LayersStrip} className=${"bd-list" + (waiting ? " waiting" : "")} rows=${rows} open=${open} onOpen=${onOpen}
    title=${t("on the board")} foldLabel=${t("fold the list")} showLabel=${t("show the list of what is on the board")} nameMax=${120}
    onPick=${onPick} onDouble=${onShow} onHover=${onHover} onRename=${onRename} onMenu=${onMenu} onMove=${move} nameAsk=${nameAsk}
    empty=${q ? t("nothing here is called that") : t("nothing on the board yet")}
    top=${html`<${TextField} bare type="search" className="fbar-search" label=${t("find on the board")} placeholder=${t("find on the board")}
      value=${find} onInput=${(e) => setFind(e.currentTarget.value)} onKeyDown=${(e) => e.key === "Escape" && setFind("")} />`}
    footTop=${one && html`<${Relations} doc=${doc} item=${one} onPick=${onRelation} inline />`} />`;
}
