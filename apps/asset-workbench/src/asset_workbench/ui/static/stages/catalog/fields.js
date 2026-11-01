"use strict";

// The pieces every catalog form is made of: a captioned field, and the status, priority, notes and
// tags that characters, cells, scenes, backgrounds and assets all carry; and the delete that asks once.

import { useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Segmented } from "../../ui/toggles.js";
import { SelectBox } from "../../ui/select.js";
import { PRIORITIES, STATUS_OPTIONS } from "../../shared/catalog_status.js";
import { IconChecklist, IconPlus } from "../../ui/icons.js";
import { EmptyState } from "../../ui/empty.js";
import { plural } from "../../lib/format.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";
import { TextArea } from "../../ui/fields.js";
import { TagEditor } from "../../shared/tag_editor.js";

// A control under its caption, `hint` beside the caption. `as="label"` when it holds one input.
export function Field({ label, hint = "", as = "div", children }) {
  const head = label != null && html`<span class="knob-label">${label}${hint && html` <span class="hint">${hint}</span>`}</span>`;
  return as === "label"
    ? html`<label class="knob cat-field">${head}${children}</label>`
    : html`<div class="knob cat-field">${head}${children}</div>`;
}

// `none` adds a first option for no status of its own (an asset falls back to its type's).
export function StatusField({ value, onChange, none = null }) {
  return html`<${Field} label="status">
    <${SelectBox} label="status" value=${value} placeholder=${none || undefined}
      options=${none ? [{ value: "", label: none }, ...STATUS_OPTIONS] : STATUS_OPTIONS}
      onChange=${(e) => onChange(e.currentTarget.value)} /><//>`;
}

export function PriorityField({ value, onChange, wide = false }) {
  return html`<${Field} label="priority">
    <${Segmented} wide=${wide} label="priority" value=${value} onChange=${onChange} options=${PRIORITIES.map((p) => [p.id, p.label])} /><//>`;
}

export function NotesField({ value, onChange, label = "notes", rows = 3 }) {
  return html`<${Field} as="label" label=${label}>
    <${TextArea} bare className="cat-notes" rows=${rows} label=${label} value=${value} onInput=${(e) => onChange(e.currentTarget.value)} /><//>`;
}

// `clean(tag)` is applied to a tag added (characters keep theirs lower case).
export function TagsField({ tags, onChange, clean = (tag) => tag }) {
  const box = useRef(null);
  return html`<${Field}>
    <${TagEditor} tags=${tags} inputRef=${box}
      onAdd=${(tag) => onChange([...new Set([...tags, clean(tag)])])}
      onAddAll=${(list) => onChange([...new Set([...tags, ...list.map(clean)])])} onRemove=${(tag) => onChange(tags.filter((t) => t !== tag))} /><//>`;
}

// remove… for a catalog item (canvas 2026-10-23, 4A): red text at the start of a drawer's foot or
// after a form's save and cancel, asking with the shared RemoveDialog (canvas 2026-10-24, 1A).
// `what` names it in the question ("this character") and without its "this" is the button's
// ("remove character"); `used` says what uses it and `also` what goes with it.
export function ConfirmButton({ what = "this", used = "", also = "", onConfirm }) {
  const [asking, setAsking] = useState(false);
  const stays = [used && used[0].toUpperCase() + used.slice(1) + ".", also && also[0].toUpperCase() + also.slice(1) + "."]
    .filter(Boolean).join(" ");
  return html`<button type="button" class="btn text remove" onClick=${() => setAsking(true)}>remove…</button>
    ${asking && html`<${RemoveDialog} what=${what} kind=${what.replace(/^(this|the) /, "")} stays=${stays || undefined}
      onConfirm=${onConfirm} onClose=${() => setAsking(false)} />`}`;
}

// What uses a catalog item, as the confirm says it ("3 animations use it"), or "" when nothing
// does: `counts` is [[n, noun], ...].
export function usedBy(counts) {
  const some = counts.filter(([n]) => n > 0);
  if (some.length === 0) return "";
  const one = some.length === 1 && some[0][0] === 1;
  return `${some.map(([n, noun]) => plural(n, noun)).join(" and ")} ${one ? "uses" : "use"} it`;
}

// Save and cancel under an inline form; `children` (its delete) after them.
export function FormActions({ canSave = true, saveLabel = "save", onSave, onCancel, children }) {
  return html`<div class="cat-row">
    <button type="button" class="btn filled" disabled=${!canSave} onClick=${onSave}>${saveLabel}</button>
    <button type="button" class="btn text" onClick=${onCancel}>cancel</button>
    ${children}
  </div>`;
}

// A setup list: a titled section whose rows open in place as `Form` (given `item`, `onDone` and
// `formProps`), with "+ add" opening an empty one on top. `line(item, i)` is a row's text, `tools(item, i)`
// what sits before its edit button; `actions` go before the add button, `children` under the head.
export function EditableList({ title, hint, add, items, empty = null, Form, formProps = {}, line, tools = null, actions = null, children }) {
  const [editing, setEditing] = useState(null);
  const done = () => setEditing(null);
  return html`<section class="cat-section panel">
    <div class="cat-row"><h2>${title}</h2><span class="hint">${hint}</span><span class="grow"></span>${actions}
      <button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size="md" /> ${add}</button></div>
    ${children}
    ${editing === "new" && html`<${Form} item=${{}} onDone=${done} ...${formProps} />`}
    <div class="cat-rows">
      ${items.map((item, i) => editing === item.id
        ? html`<${Form} key=${item.id} item=${item} onDone=${done} ...${formProps} />`
        : html`<div class="cat-line" key=${item.id}>
            <span>${line(item, i)}</span>
            <span class="grow"></span>
            ${tools && tools(item, i)}
            <button type="button" class="btn text small" onClick=${() => setEditing(item.id)}>edit</button>
          </div>`)}
      ${items.length === 0 && editing !== "new" && empty && html`<${EmptyState} inline icon=${IconChecklist} title=${`no ${add}s yet`}>${empty}<//>`}
    </div>
  </section>`;
}
