"use strict";

// The pieces every catalog form is made of: a captioned field, and the status, priority, notes and
// tags that characters, cells, scenes, backgrounds and assets all carry; and the delete that asks once.

import { useRef, useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { Segmented, SelectBox } from "../../ui/components.js";
import { TagEditor } from "../../shared/marks.js";
import { PRIORITIES, STATUS_OPTIONS } from "../../shared/catalog_status.js";
import { IconPlus } from "../../ui/icons.js";
import { plural } from "../../lib/format.js";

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
    <textarea class="cat-notes" rows=${rows} aria-label=${label} value=${value} onInput=${(e) => onChange(e.currentTarget.value)}></textarea><//>`;
}

// `clean(tag)` is applied to a tag added (characters keep theirs lower case).
export function TagsField({ tags, onChange, clean = (tag) => tag }) {
  const box = useRef(null);
  return html`<${Field}>
    <${TagEditor} tags=${tags} suggestions=${[]} inputRef=${box}
      onAdd=${(tag) => onChange([...new Set([...tags, clean(tag)])])} onRemove=${(tag) => onChange(tags.filter((t) => t !== tag))} /><//>`;
}

// A catalog delete. One that nothing uses goes at once; one with `used` (what uses it, said
// beside the question) takes two presses: `label`, then `confirm` in red. `keep` offers a way
// back where nothing beside it cancels.
export function ConfirmButton({ label = "delete", confirm = "delete it", used, onConfirm, keep = true }) {
  const [asking, setAsking] = useState(false);
  if (!used) return html`<button type="button" class="btn tonal" onClick=${onConfirm}>${label}</button>`;
  return asking
    ? html`<span class="hint">${used}</span><button type="button" class="btn filled danger" onClick=${onConfirm}>${confirm}</button>${keep
      && html`<button type="button" class="btn text" onClick=${() => setAsking(false)}>keep</button>`}`
    : html`<button type="button" class="btn tonal" onClick=${() => setAsking(true)}>${label}</button>`;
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
      <button type="button" class="btn tonal" onClick=${() => setEditing("new")}><${IconPlus} size=${14} /> ${add}</button></div>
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
      ${items.length === 0 && editing !== "new" && empty && html`<p class="hint">${empty}</p>`}
    </div>
  </section>`;
}
