// Auto-tag rules: "prompt contains fox -> tag fox". A rule runs when a render is kept to the library,
// and "run on the library" runs them again over what is already there (tags are only ever added).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { SelectBox } from "../../ui/select.js";
import { TextField } from "../../ui/fields.js";
import * as api from "../../lib/api.js";
import type { Column } from "../../ui/data_table.js";
import { Field } from "./fields.js";
import { EditFoot, EditRow, SetupTable } from "./setup_table.js";
import type { RowFormProps, SetupRemoval } from "./setup_table.js";
import type { Act, CatalogData } from "./state.js";
import { t, tn, tw, w } from "../../lib/i18n.js";
import { assetKindWord } from "../../shared/sources.js";

type TagRule = Schema<"TagRule">;
type RuleField = TagRule["field"];
type RuleDraft = { field: RuleField; value: string; tag: string };

const FIELDS: Array<[RuleField, string]> = [["prompt", w("prompt")], ["label", w("label")], ["project", w("project")], ["kind", w("kind")], ["size", w("size")]];
const KINDS = ["still", "clip", "track", "sheet", "animation"];
const OPS: Record<RuleField, string> = { prompt: w("contains"), label: w("contains"), project: w("contains"), kind: w("is"), size: w("is over") };
const UNIT: Partial<Record<RuleField, string>> = { size: w("px (longer side)") };

export const sentence = (rule: Pick<TagRule, "field" | "value">): string =>
  `${tw(rule.field)} ${tw(OPS[rule.field])} ${rule.field === "kind" ? assetKindWord(rule.value) : rule.value}${rule.field === "size" ? " px" : ""}`;

type RuleFormProps = RowFormProps<TagRule, { act: Act }>;

function RuleForm({ item, span, act, onDone }: RuleFormProps): JSX.Element {
  const [draft, setDraft] = useState<RuleDraft>({ field: item.field || "prompt", value: item.value || "", tag: item.tag || "" });
  const set = (change: Partial<RuleDraft>) => setDraft((now) => ({ ...now, ...change }));
  const save = () =>
    act(api.catalog.tagRules.save({ ...(item.id ? { id: item.id } : {}), ...draft }), t("saved the rule for {tag}", { tag: draft.tag.trim().toLowerCase() }))
      .then((saved) => saved && onDone());
  return (
    <>
      <EditRow span={span}><div class="cat-row">
        <Field label={t("when the")}>
          <SelectBox label={t("rule field")} value={draft.field} options={FIELDS.map(([id, label]) => [id, tw(label)])}
            onChange={(e) => set({ field: e.currentTarget.value as RuleField, value: e.currentTarget.value === "kind" ? "still" : "" })} /></Field>
        <span class="hint">{tw(OPS[draft.field])}</span>
        <RuleValue draft={draft} onChange={(value) => set({ value })} />
        {UNIT[draft.field] && <span class="hint">{tw(UNIT[draft.field])}</span>}
        <span class="hint">{t("put the tag")}</span>
        <TextField label={t("rule tag")} value={draft.tag} placeholder={t("fox")} onInput={(e) => set({ tag: e.currentTarget.value })} />
      </div></EditRow>
      <EditFoot span={span} isNew={!item.id} canSave={!!(draft.value.trim() && draft.tag.trim())} onSave={save} onCancel={onDone} />
    </>
  );
}

type RuleValueProps = { draft: RuleDraft; onChange: (value: string) => void };

// The rule's value: a kind from the list, else typed.
function RuleValue({ draft, onChange }: RuleValueProps): JSX.Element {
  return draft.field === "kind"
    ? <Field><SelectBox label={t("rule kind")} value={draft.value} options={KINDS.map((kind) => [kind, assetKindWord(kind)])} onChange={(e) => onChange(e.currentTarget.value)} /></Field>
    : <TextField label={t("rule value")} value={draft.value} placeholder={draft.field === "size" ? "1024" : "fox"}
        onInput={(e) => onChange(e.currentTarget.value)} />;
}

const RULE_COLUMNS: Column<TagRule>[] = [
  { id: "when", label: t("when"), cell: (rule) => <span class="dt-text">{sentence(rule)}</span> },
  { id: "tag", label: t("tag"), width: "180px", cell: (rule) => <b>{rule.tag}</b> },
];

type TagRulesProps = { data: CatalogData; act: Act };

export function TagRules({ data, act }: TagRulesProps): JSX.Element {
  const rules = data.tag_rules || [];
  const [note, setNote] = useState("");
  const run = () =>
    act(api.catalog.tagRules.apply(), undefined).then((done) => {
      if (done) setNote(tn(done.entries, "{tagged} of {n} kept asset gained a tag", "{tagged} of {n} kept assets gained a tag", { tagged: done.tagged }));
    });
  return (
    <SetupTable title={t("auto-tag rules")} hint={t("a render kept in assets gets the tag of every rule it matches")} add={t("rule")} none={t("no rules yet")}
      items={rules} columns={RULE_COLUMNS} Form={RuleForm} formProps={{ act }} removal={(rule): SetupRemoval => ({ what: t("this rule"), kind: t("rule"),
        onConfirm: () => act(api.catalog.tagRules.remove(rule.id), t("removed the rule; tags it put on stay")) })}
      actions={rules.length > 0 && <button type="button" class="btn text small" onClick={run}>{t("run on kept assets")}</button>}
      empty={t("“prompt contains fox → fox”, “kind is clip → clip”, “size over 1024 → hires”.")}>
      {note && <p class="hint" role="status">{note}</p>}
    </SetupTable>
  );
}
