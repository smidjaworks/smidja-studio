"use strict";

// What the board (board.js) shows about its selection: the bar over the board for the one thing,
// the several things or the relation selected, and the one thing's relations in the corner. What a
// kind's bar holds is its own (kinds.js `bar`).

import { useEffect, useRef } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { keyOf, useKeymapVersion } from "../../lib/keymap.js";
import { Switch } from "../../ui/toggles.js";
import { ComboBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import { RELATIONS, coloursOf, membersOf } from "./model.js";
import { kindFor, nameOf, pictureUrl, reading } from "./kinds.js";
import { t, tn, tw } from "../../lib/i18n.js";

// What can be done to the one thing selected, or to a relation, in a bar over the board.
// `boardColours()` the colours a picker offers (a drawing's: the swatches' and those drawn with).
export function SelectionBar({ doc, selection, selEdge, focusTick, onItem, onEdge, onAction, boardColours }) {
  useKeymapVersion();
  // Naming asked for (a new group, a new relation, a double-click on a name): its field takes the keys.
  const field = useRef(null);
  useEffect(() => { if (focusTick > 0) field.current?.querySelector("input")?.focus(); }, [focusTick]);
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const edge = selEdge ? doc.edges.find((e) => e.id === selEdge) : null;
  if (edge) {
    const from = byId.get(edge.from);
    const to = byId.get(edge.to);
    return html`<div class="bd-bar" onPointerDown=${(e) => e.stopPropagation()}>
      <span class="hint">${nameOf(from)} →</span>
      <span class="bd-bar-field" ref=${field}>
        <${ComboBox} label=${t("what it is to it")} value=${edge.label} placeholder=${t("name it: favourite weapon, lives in…")}
          options=${RELATIONS} onInput=${(e) => onEdge(edge.id, { label: e.currentTarget.value.slice(0, 80) })} />
      </span>
      <span class="hint">→ ${nameOf(to)}</span>
      <${Switch} label=${t("loose")} title=${t("dashed: reminds me of, left out when making")} checked=${!!edge.loose}
        onChange=${() => onEdge(edge.id, { loose: !edge.loose })} />
      <button type="button" class="btn tonal small" title=${edge.note ? t("edit its note") : t("write why the two are related, in markdown")}
        onClick=${() => onAction("note")}>${t("note")}</button>
      <button type="button" class="btn text small" onClick=${() => onAction("reverse")}>${t("reverse")}</button>
      <button type="button" class="btn text small danger" onClick=${() => onAction("remove")}>${t("remove")}</button>
    </div>`;
  }
  if (selection.size > 1) {
    const two = selection.size === 2;
    return html`<div class="bd-bar" onPointerDown=${(e) => e.stopPropagation()}>
      <span class="hint">${t("{n} selected", { n: selection.size })}</span>
      <button type="button" class="btn tonal small" onClick=${() => onAction("group")}>${t("group them")} <kbd>${keyOf("board", "group")}</kbd></button>
      ${two && html`<button type="button" class="btn tonal small" onClick=${() => onAction("relate")}>${t("relate them")} <kbd>${keyOf("board", "relate")}</kbd></button>`}
      <button type="button" class="btn text small danger" onClick=${() => onAction("remove")}>${t("remove")}</button>
    </div>`;
  }
  const it = selection.size === 1 ? byId.get([...selection][0]) : null;
  if (!it) return null;
  const kind = kindFor(it);
  const nameField = html`<span class="bd-bar-field" ref=${field}>
    <${TextField} bare ariaLabel=${t("name")} value=${it.name || ""} placeholder=${tw(kind.namePlaceholder) || t("name it")}
      maxLength=${120} onInput=${(e) => onItem(it.id, { name: e.currentTarget.value })}
      onEnter=${(e) => e.currentTarget.blur()} /></span>`;
  const ctx = { nameField, patch: (patch, opts) => onItem(it.id, patch, opts), edit: () => onAction("edit"), coloursFrom: () => onAction("colours"),
    draw: () => onAction("draw"), remove: () => onAction("remove"), boardColours: boardColours ? boardColours() : [],
    count: (id) => membersOf(doc.items, id).length, pictures: reading(doc.items, "pictures"), colours: (p) => coloursOf(pictureUrl(p, 200)) };
  return html`<div class="bd-bar" onPointerDown=${(e) => e.stopPropagation()}>
    ${kind.bar ? kind.bar(it, ctx) : html`<span class="hint">${tw(kind.label)}</span>`}
  </div>`;
}

// The relations of the one thing selected, both ways, in the board's corner.
export function Relations({ doc, item, onPick, inline = false }) {
  const byId = new Map(doc.items.map((it) => [it.id, it]));
  const mine = doc.edges.filter((e) => e.from === item.id || e.to === item.id);
  if (!mine.length) return null;
  return html`<div class=${"bd-relations" + (inline ? " inline" : "")} onPointerDown=${(e) => e.stopPropagation()}>
    <div class="bd-relations-head"><b>${nameOf(item)}</b> <span class="hint">${tn(mine.length, "{n} relation", "{n} relations")}</span></div>
    ${mine.map((e) => {
      const out = e.from === item.id;
      const other = byId.get(out ? e.to : e.from);
      return html`<button type="button" key=${e.id} class=${"bd-relation" + (e.loose ? " loose" : "")} onClick=${() => onPick(e.id)}>
        <span class="hint">${out ? "" : "← "}${e.label || t("related")}${out ? " →" : ""}</span><span>${nameOf(other)}</span>
      </button>`;
    })}
  </div>`;
}
