"use strict";

// Auto-tag rules: "prompt contains fox -> tag fox". A rule runs when a render is kept to the library,
// and "run on the library" runs them again over what is already there (tags are only ever added).

import { useState } from "../../vendor/hooks.module.js";
import { html } from "../../lib/html.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import * as api from "../../lib/api.js";
import { plural } from "../../lib/format.js";
import { ConfirmButton, EditableList, Field, FormActions } from "./fields.js";

const FIELDS = [["prompt", "prompt"], ["label", "label"], ["project", "project"], ["kind", "kind"], ["size", "size"]];
const KINDS = ["still", "clip", "track", "sheet", "animation"];
const OPS = { prompt: "contains", label: "contains", project: "contains", kind: "is", size: "is over" };
const UNIT = { size: "px (longer side)" };

export const sentence = (rule) => `${rule.field} ${OPS[rule.field]} ${rule.value}${rule.field === "size" ? " px" : ""}`;

function RuleForm({ item, act, onDone }) {
  const [d, setD] = useState({ field: item.field || "prompt", value: item.value || "", tag: item.tag || "" });
  const set = (change) => setD((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.tagRules.save({ ...(item.id ? { id: item.id } : {}), ...d }), `saved the rule for ${d.tag.trim().toLowerCase()}`)
      .then((ok) => ok && onDone());
  const remove = () =>
    act(api.catalog.tagRules.remove(item.id), "removed the rule; tags it put on stay").then((ok) => ok && onDone());
  return html`<div class="cat-inline">
    <div class="cat-row">
      <${Field} label="when the">
        <${SelectBox} label="rule field" value=${d.field} options=${FIELDS}
          onChange=${(e) => set({ field: e.currentTarget.value, value: e.currentTarget.value === "kind" ? "still" : "" })} /><//>
      <span class="hint">${OPS[d.field]}</span>
      ${d.field === "kind"
        ? html`<${Field}><${SelectBox} label="rule kind" value=${d.value} options=${KINDS}
            onChange=${(e) => set({ value: e.currentTarget.value })} /><//>`
        : html`<${TextField} label="rule value" value=${d.value} placeholder=${d.field === "size" ? "1024" : "fox"}
            onInput=${(e) => set({ value: e.currentTarget.value })} />`}
      ${UNIT[d.field] && html`<span class="hint">${UNIT[d.field]}</span>`}
      <span class="hint">put the tag</span>
      <${TextField} label="rule tag" value=${d.tag} placeholder="fox" onInput=${(e) => set({ tag: e.currentTarget.value })} />
    </div>
    <${FormActions} canSave=${d.value.trim() && d.tag.trim()} onSave=${save} onCancel=${onDone}>
      ${item.id && html`<${ConfirmButton} what="this rule" onConfirm=${remove} />`}
    <//>
  </div>`;
}

export function TagRules({ data, act }) {
  const rules = data.tag_rules || [];
  const run = () =>
    act(api.catalog.tagRules.apply(), undefined).then((done) => {
      if (done) setNote(`${done.tagged} of ${plural(done.entries, "library image")} gained a tag`);
    });
  const [note, setNote] = useState("");
  return html`<${EditableList} title="auto-tag rules" hint="a render kept to the library gets the tag of every rule it matches" add="rule"
    items=${rules} Form=${RuleForm} formProps=${{ act }}
    actions=${rules.length > 0 && html`<button type="button" class="btn tonal" onClick=${run}>run on the library</button>`}
    empty="“prompt contains fox → fox”, “kind is clip → clip”, “size over 1024 → hires”."
    line=${(r) => html`${sentence(r)} <span class="hint">→ tag</span> <b>${r.tag}</b>`}>
    ${note && html`<p class="hint" role="status">${note}</p>`}
  <//>`;
}
