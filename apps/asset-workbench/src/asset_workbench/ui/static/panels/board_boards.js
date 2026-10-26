"use strict";

// The game's boards (multiple boards canvas 2026-10-26, A + D-F): a tab each, as in generate (new,
// from a sentence, duplicate, rename, bring back, remove),
// a board's name asked for, and where a selection is moved or copied to. A board keeps its own
// relations, links and made chips: what is carried to another board takes the relations among
// itself, and those to things left behind stay behind.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { TextField } from "../ui/components.js";
import { TabStrip } from "../ui/tab_strip.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { bounds } from "./board_model.js";
import { newId } from "./board_kinds.js";
import { t, tn } from "../lib/i18n.js";

const GAP = 120;

// The game's boards as tabs, like generate's: each board with how many things it holds, × to
// remove one (asked first), a double-click or right-click to rename it, and "+ new board ▾":
// blank, from a sentence, a duplicate of this one, one from a board zip, or a removed board brought back.
// `onPick(id)` hears `open:<id>`, `back:<id>`, `rename:<id>`, `remove:<id>`, new, sentence, duplicate or import;
// `onMenu(id, at)` the right-click on a tab.
export function BoardTabs({ list, onPick, onMenu }) {
  const here = list.boards.find((b) => b.id === list.active);
  const items = [
    { id: "new", label: t("blank"), desc: t("an empty board") },
    { id: "sentence", label: t("from a sentence…"), desc: t("the writer starts it with a few notes") },
    { id: "duplicate", label: t("duplicate {name}", { name: here.name }), desc: t("its things and relations") },
    { id: "import", label: t("from a board zip…"), desc: t("a board exported as a board zip, brought back") },
    ...(list.removed.length ? ["divider", ...list.removed.map((r) => ({
      id: "back:" + r.id, label: t("bring back {name}", { name: r.name }), desc: t("removed · {things}", { things: tn(r.things, "{n} thing", "{n} things") }),
    }))] : []),
  ];
  const tabs = list.boards.map((b) => ({
    id: b.id, name: b.name, count: b.things, countTitle: tn(b.things, "{n} thing", "{n} things"),
    title: t("{name}: double-click to rename", { name: b.name }), closeLabel: t("remove {name}", { name: b.name }),
  }));
  return html`<${TabStrip} label=${t("boards")} className="bd-tabs" tabs=${tabs} active=${list.active}
    onOpen=${(id) => onPick("open:" + id)} onClose=${(id) => onPick("remove:" + id)}
    closeTitle=${t("remove this board; it can be brought back")} onRename=${(id) => onPick("rename:" + id)} onMenu=${onMenu}
    newLabel=${t("new board")} newTitle=${t("start another board for this game")} newItems=${items} onNew=${onPick} />`;
}

// One line asked for: a board's new name. `onYes(name)` may return a promise; the dialog closes once it settles.
export function NameDialog({ title, value = "", yes, onYes, onClose }) {
  const [name, setName] = useState(value);
  const { busy, run } = useAction();
  const go = () => { if (name.trim() && !busy) run(() => onYes(name.trim()), { onDone: (ok) => ok !== false && onClose() }); };
  return html`<${Dialog} label=${title} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${TextField} label=${t("board name")} value=${name} maxLength=${60} autoFocus onInput=${(e) => setName(e.currentTarget.value)} onEnter=${go} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${busy || !name.trim()} onClick=${go}>${busy ? "…" : yes}</button>
    </div>
  <//>`;
}

// Where `count` things go: another board, or a new one named here. `onPick({ id } | { name })`.
export function SendDialog({ list, count, copy, onPick, onClose }) {
  const [name, setName] = useState("");
  const { busy, run } = useAction();
    const go = (target) => { if (!busy) run(() => onPick(target), { onDone: (ok) => ok !== false && onClose() }); };
  const others = list.boards.filter((b) => b.id !== list.active);
  const things = tn(count, "{n} thing", "{n} things");
  const title = copy ? t("copy {things} to", { things }) : t("move {things} to", { things });
  return html`<${Dialog} className="bd-send" label=${title} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      ${others.length > 0 && html`<div class="bd-targets" role="group" aria-label=${t("boards")}>
        ${others.map((b) => html`<button type="button" key=${b.id} class="btn tonal bd-target" disabled=${busy} onClick=${() => go({ id: b.id })}>
          <span class="grow">${b.name}</span><span class="mono hint">${b.things}</span></button>`)}
      </div>`}
      <div class="bd-target-new">
        <${TextField} label=${t("a new board")} value=${name} placeholder=${t("its name")} maxLength=${60}
          onInput=${(e) => setName(e.currentTarget.value)} onEnter=${() => name.trim() && go({ name: name.trim() })} />
        <button type="button" class="btn tonal" disabled=${busy || !name.trim()} onClick=${() => go({ name: name.trim() })}>${copy ? t("copy to a new board") : t("move to a new board")}</button>
      </div>
      <p class="hint">${copy
        ? t("The copies take the relations among them; the things here stay as they are.")
        : t("Their relations to each other go with them; a relation to a thing left here goes.")}</p>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
    </div>
  <//>`;
}

// The ids that go with `ids`: a group takes what it holds, and what the groups inside it hold.
export function carried(items, ids) {
  const out = new Set();
  const take = (id) => {
    if (out.has(id)) return;
    out.add(id);
    for (const it of items) if (it.group === id) take(it.id);
  };
  for (const id of ids) take(id);
  return out;
}

// What of `doc` is carried to `target`, under new ids, set to the right of what `target` holds:
// { items, edges } to add there. A relation goes when both its ends go; a group when it goes too.
export function parcel(doc, ids, target) {
  const fresh = new Map([...ids].map((id) => [id, newId()]));
  const items = doc.items.filter((it) => ids.has(it.id));
  const there = bounds(target.items);
  const here = bounds(items);
  const dx = there && here ? Math.round(there.x + there.w + GAP - here.x) : 0;
  const dy = there && here ? Math.round(there.y - here.y) : 0;
  return {
    items: items.map((it) => {
      const { group, ...rest } = it;
      const moved = { ...rest, id: fresh.get(it.id), x: it.x + dx, y: it.y + dy };
      return group && fresh.has(group) ? { ...moved, group: fresh.get(group) } : moved;
    }),
    edges: doc.edges.filter((e) => ids.has(e.from) && ids.has(e.to))
      .map((e) => ({ ...e, id: newId(), from: fresh.get(e.from), to: fresh.get(e.to) })),
  };
}
