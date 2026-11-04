// Auto-tag rules: "prompt contains fox -> tag fox". A rule runs when a render is kept to the library,
// and "run on the library" runs them again over what is already there (tags are only ever added).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import * as api from "../../lib/api.js";
import { plural } from "../../lib/format.js";
import { ConfirmButton, EditableList, Field, FormActions } from "./fields.js";
import type { ListFormProps } from "./fields.js";
import type { Act, CatalogData } from "./state.js";

type TagRule = Schema<"TagRule">;
type RuleField = TagRule["field"];
type RuleDraft = { field: RuleField; value: string; tag: string };

const FIELDS: Array<[RuleField, string]> = [["prompt", "prompt"], ["label", "label"], ["project", "project"], ["kind", "kind"], ["size", "size"]];
const KINDS = ["still", "clip", "track", "sheet", "animation"];
const OPS: Record<RuleField, string> = { prompt: "contains", label: "contains", project: "contains", kind: "is", size: "is over" };
const UNIT: Partial<Record<RuleField, string>> = { size: "px (longer side)" };

export const sentence = (rule: Pick<TagRule, "field" | "value">): string =>
  `${rule.field} ${OPS[rule.field]} ${rule.value}${rule.field === "size" ? " px" : ""}`;

type RuleFormProps = ListFormProps<TagRule, { act: Act }>;

function RuleForm({ item, act, onDone }: RuleFormProps): JSX.Element {
  const [draft, setDraft] = useState<RuleDraft>({ field: item.field || "prompt", value: item.value || "", tag: item.tag || "" });
  const set = (change: Partial<RuleDraft>) => setDraft((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.tagRules.save({ ...(item.id ? { id: item.id } : {}), ...draft }), `saved the rule for ${draft.tag.trim().toLowerCase()}`)
      .then((saved) => saved && onDone());
  const remove = () =>
    act(api.catalog.tagRules.remove(item.id as string), "removed the rule; tags it put on stay").then((removed) => removed && onDone()); // only a saved rule offers remove
  return (
    <div class="cat-inline">
      <div class="cat-row">
        <Field label="when the">
          <SelectBox label="rule field" value={draft.field} options={FIELDS}
            onChange={(e) => set({ field: e.currentTarget.value as RuleField, value: e.currentTarget.value === "kind" ? "still" : "" })} /></Field>
        <span class="hint">{OPS[draft.field]}</span>
        <RuleValue draft={draft} onChange={(value) => set({ value })} />
        {UNIT[draft.field] && <span class="hint">{UNIT[draft.field]}</span>}
        <span class="hint">put the tag</span>
        <TextField label="rule tag" value={draft.tag} placeholder="fox" onInput={(e) => set({ tag: e.currentTarget.value })} />
      </div>
      <FormActions canSave={!!(draft.value.trim() && draft.tag.trim())} onSave={save} onCancel={onDone}>
        {item.id && <ConfirmButton what="this rule" onConfirm={remove} />}
      </FormActions>
    </div>
  );
}

type RuleValueProps = { draft: RuleDraft; onChange: (value: string) => void };

// The rule's value: a kind from the list, else typed.
function RuleValue({ draft, onChange }: RuleValueProps): JSX.Element {
  return draft.field === "kind"
    ? <Field><SelectBox label="rule kind" value={draft.value} options={KINDS} onChange={(e) => onChange(e.currentTarget.value)} /></Field>
    : <TextField label="rule value" value={draft.value} placeholder={draft.field === "size" ? "1024" : "fox"}
        onInput={(e) => onChange(e.currentTarget.value)} />;
}

type TagRulesProps = { data: CatalogData; act: Act };

export function TagRules({ data, act }: TagRulesProps): JSX.Element {
  const rules = data.tag_rules || [];
  const [note, setNote] = useState("");
  const run = () =>
    act(api.catalog.tagRules.apply(), undefined).then((done) => {
      if (done) setNote(`${done.tagged} of ${plural(done.entries, "kept asset")} gained a tag`);
    });
  return (
    <EditableList title="auto-tag rules" hint="a render kept in assets gets the tag of every rule it matches" add="rule"
      items={rules} Form={RuleForm} formProps={{ act }}
      actions={rules.length > 0 && <button type="button" class="btn tonal" onClick={run}>run on kept assets</button>}
      empty="“prompt contains fox → fox”, “kind is clip → clip”, “size over 1024 → hires”."
      line={(rule) => <>{sentence(rule)} <span class="hint">→ tag</span> <b>{rule.tag}</b></>}>
      {note && <p class="hint" role="status">{note}</p>}
    </EditableList>
  );
}
