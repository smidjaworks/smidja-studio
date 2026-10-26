"use strict";

// The game's boards (multiple boards canvas 2026-10-26, B + D-F): the switcher after the place's
// title ("board › ideas ▾": each board, new, from a sentence, duplicate, rename, bring back, remove),
// a board's name asked for, and where a selection is moved or copied to. A board keeps its own
// relations, links and made chips: what is carried to another board takes the relations among
// itself, and those to things left behind stay behind.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { MenuButton, TextField } from "../ui/components.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { useAction } from "../ui/action.js";
import { bounds, newId } from "./board_model.js";

const GAP = 120;

// The board shown, as a menu of the game's boards and what can be done to them; `onPick(id)` hears
// `open:<id>`, `back:<id>`, new, sentence, duplicate, rename or remove.
export function BoardSwitcher({ list, onPick }) {
  const here = list.boards.find((b) => b.id === list.active);
  const items = [
    ...list.boards.map((b) => ({ id: "open:" + b.id, label: b.name, desc: plural(b.things, "thing"), on: b.id === list.active })),
    "divider",
    { id: "new", label: "new board" },
    { id: "sentence", label: "new board from a sentence…" },
    { id: "duplicate", label: `duplicate ${here.name}` },
    { id: "rename", label: `rename ${here.name}…` },
    ...list.removed.map((r) => ({ id: "back:" + r.id, label: `bring back ${r.name}`, desc: `removed · ${plural(r.things, "thing")}` })),
    "divider",
    { id: "remove", label: `remove ${here.name}…`, danger: true, disabled: list.boards.length < 2 },
  ];
  return html`<${MenuButton} className="bd-switch" label=${here.name} caret title="this game's boards" items=${items} onPick=${onPick} />`;
}

// One line asked for: a board's new name. `onYes(name)` may return a promise; the dialog closes once it settles.
export function NameDialog({ title, value = "", yes, onYes, onClose }) {
  const [name, setName] = useState(value);
  const { busy, run } = useAction();
  const go = () => { if (name.trim() && !busy) run(() => onYes(name.trim()), { onDone: (ok) => ok !== false && onClose() }); };
  return html`<${Dialog} label=${title} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <${TextField} label="board name" value=${name} maxLength=${60} autoFocus onInput=${(e) => setName(e.currentTarget.value)} onEnter=${go} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
      <button type="button" class="btn filled" disabled=${busy || !name.trim()} onClick=${go}>${busy ? "…" : yes}</button>
    </div>
  <//>`;
}

// Where `count` things go: another board, or a new one named here. `onPick({ id } | { name })`.
export function SendDialog({ list, count, copy, onPick, onClose }) {
  const [name, setName] = useState("");
  const { busy, run } = useAction();
  const verb = copy ? "copy" : "move";
  const go = (target) => { if (!busy) run(() => onPick(target), { onDone: (ok) => ok !== false && onClose() }); };
  const others = list.boards.filter((b) => b.id !== list.active);
  const title = `${verb} ${plural(count, "thing")} to`;
  return html`<${Dialog} className="bd-send" label=${title} locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      ${others.length > 0 && html`<div class="bd-targets" role="group" aria-label="boards">
        ${others.map((b) => html`<button type="button" key=${b.id} class="btn tonal bd-target" disabled=${busy} onClick=${() => go({ id: b.id })}>
          <span class="grow">${b.name}</span><span class="mono hint">${b.things}</span></button>`)}
      </div>`}
      <div class="bd-target-new">
        <${TextField} label="a new board" value=${name} placeholder="its name" maxLength=${60}
          onInput=${(e) => setName(e.currentTarget.value)} onEnter=${() => name.trim() && go({ name: name.trim() })} />
        <button type="button" class="btn tonal" disabled=${busy || !name.trim()} onClick=${() => go({ name: name.trim() })}>${verb} to a new board</button>
      </div>
      <p class="hint">${copy
        ? "The copies take the relations among them; the things here stay as they are."
        : "Their relations to each other go with them; a relation to a thing left here goes."}</p>
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>cancel</button>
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
