// The forms that make and change a tie between two characters (TODO canvas 2026-11-17, R1 and R2):
// *relate two…* and a character's *relate to…* (`RelateForm`, the second with its first end
// fixed), and the picked tie's editor at the relations map's side (`TieEditor`), which writes
// each change as it is made.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { t, tc } from "../../lib/i18n.js";
import { useAction } from "../../ui/action.js";
import { SelectBox } from "../../ui/select.js";
import { Segmented } from "../../ui/toggles.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { ConfirmButton, Field } from "./fields.js";
import { saveTie } from "./relation_menus.js";
import { kindOptions, nameOf, reversed, tieTitle, tieWhat } from "./relation_model.js";
import type { CharacterRelation, RelationKind } from "../../shared/relation_kinds.js";
import type { Act, CatalogData } from "./state.js";

// The longest a tie's label is typed: a few words, drawn on its line.
const LABEL_MAX = 80;

type Ways = { mutual: boolean; onChange: (mutual: boolean) => void };

// Both ways or one way, as the canvas says it.
function WaysField({ mutual, onChange }: Ways): JSX.Element {
  return <Segmented label={t("which way")} value={mutual ? "both" : "one"} onChange={(way: string) => onChange(way === "both")}
    options={[["both", t("both ways")], ["one", tc("tie", "one way")]]} />;
}

const characterOptions = (data: CatalogData, but: string) =>
  data.characters.filter((c) => c.id !== but).map((c) => ({ value: c.id, label: c.name }));

type RelateFormProps = {
  data: CatalogData;
  act: Act;
  fromId?: string;
  initial?: { from?: string; to?: string };
  onDone: () => void;
  onSaved?: (id: string) => void;
};

// Two characters (or one more, when `fromId` is fixed), the kind, the label and which way;
// `initial` the ends it starts on (the relations map's drop, a card's *relate to…*), `onSaved`
// told the new tie's id.
export function RelateForm({ data, act, fromId, initial, onDone, onSaved }: RelateFormProps): JSX.Element {
  const [from, setFrom] = useState(fromId ?? initial?.from ?? data.characters[0]?.id ?? "");
  const [to, setTo] = useState(initial?.to ?? "");
  const [kind, setKind] = useState<RelationKind>("family");
  const [label, setLabel] = useState("");
  const [mutual, setMutual] = useState(false);
  const saving = useAction();
  const relate = () => saving.run(() => saveTie(act, data, { from_id: from, to_id: to, kind, label: label.trim(), mutual })
    .then((saved) => { if (saved) { onDone(); onSaved?.(saved.id); } }));
  return (
    <div class="panel cat-inline rel-form" role="group" aria-label={t("relate")}>
      {!fromId && <Field label={t("from")}><SelectBox label={t("from")} value={from} options={characterOptions(data, "")} onChange={(e) => setFrom(e.currentTarget.value)} /></Field>}
      <Field label={t("to")}><SelectBox label={t("to")} value={to} placeholder={t("choose a character")} options={characterOptions(data, from)} onChange={(e) => setTo(e.currentTarget.value)} /></Field>
      <Field label={fromId ? t("{name} is their", { name: nameOf(data, fromId) }) : t("kind")}>
        <SelectBox label={t("kind")} value={kind} options={kindOptions()} onChange={(e) => setKind(e.currentTarget.value as RelationKind)} /></Field>
      <Field as="label" label={t("label")}><TextField bare label={t("label")} value={label} maxLength={LABEL_MAX} placeholder={t("mother, sister, rival since the frost festival")}
        onInput={(e) => setLabel(e.currentTarget.value)} onEnter={() => { if (to) relate(); }} /></Field>
      <div class="cat-row rel-form-foot"><WaysField mutual={mutual} onChange={setMutual} /><span class="grow"></span>
        <button type="button" class="btn text" onClick={onDone}>{t("cancel")}</button>
        <button type="button" class="btn filled" disabled={!from || !to || saving.busy} aria-busy={saving.busy} onClick={relate}>{t("relate")}</button></div>
    </div>
  );
}

// One of the tie's texts as typed, held until its own save is back: a save of another field, which
// reads the catalog again, never takes what is being typed in this one.
function useTyped(saved: string, save: (text: string) => Promise<unknown>) {
  const [typed, setTyped] = useState<string | null>(null);
  const keep = (): void => {
    if (typed === null) return;
    const forget = (): void => setTyped((now) => (now === typed ? null : now));
    if (typed === saved) forget();
    else save(typed).then((isKept) => { if (isKept) forget(); });
  };
  return { value: typed ?? saved, type: (text: string): void => setTyped(text), keep };
}

type TieEditorProps = { data: CatalogData; act: Act; relation: CharacterRelation; onGone: () => void };

// The picked tie: its kind, label, which way and note, each written as it changes; reverse; remove.
export function TieEditor({ data, act, relation, onGone }: TieEditorProps): JSX.Element {
  const save = (change: Omit<BodyOf<"saveCharacterRelation">, "id">) => act(api.catalog.relations.save({ id: relation.id, ...change }));
  const label = useTyped(relation.label, (text) => save({ label: text }));
  const note = useTyped(relation.note, (text) => save({ note: text }));
  const from = nameOf(data, relation.from_id);
  const to = nameOf(data, relation.to_id);
  return (
    <aside class="panel cat-inline rel-editor" aria-label={t("the tie")}>
      <div><h3>{tieTitle(data, relation)}</h3><span class="hint">{t("a tie kept in the catalog")}</span></div>
      <Field label={t("kind")}><SelectBox label={t("kind")} value={relation.kind} options={kindOptions()} onChange={(e) => save({ kind: e.currentTarget.value as RelationKind })} /></Field>
      <Field as="label" label={t("label")}><TextField bare label={t("label")} value={label.value} maxLength={LABEL_MAX} onInput={(e) => label.type(e.currentTarget.value)}
        onBlur={label.keep} onEnter={label.keep} /></Field>
      <WaysField mutual={relation.mutual} onChange={(mutual) => save({ mutual })} />
      <TextArea label={t("note · markdown")} rows={6} value={note.value} maxLength={4000} onInput={(e) => note.type(e.currentTarget.value)}
        onBlur={note.keep} />
      <div class="cat-row"><button type="button" class="btn text" title={t("{to} is {from}'s, instead", { from, to })}
        onClick={() => save(reversed(relation))}>{t("reverse")}</button><span class="grow"></span>
        <ConfirmButton what={tieWhat(data, relation)} kind={t("tie")}
          onConfirm={() => act(api.catalog.relations.remove(relation.id), t("removed the tie")).then(onGone)} /></div>
    </aside>
  );
}
