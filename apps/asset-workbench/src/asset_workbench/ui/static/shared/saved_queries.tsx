// A search kept under a name: the image library's collections and the prompt library's saved
// searches are the same row of chips under a query box, with the typed one offered for keeping.
// The query box's own completions are spelt here too, so both boxes offer the same terms.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { Chip } from "../ui/chip.js";
import { TextField } from "../ui/fields.js";
import { IconButton } from "../ui/icon_button.js";
import { IconX } from "../ui/icons.js";
import { RemoveDialog } from "./remove_dialog.js";
import { term } from "./assets_search.js";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";

type Counted = [string, number];
type QueryWords = { tags?: ReadonlyArray<Counted>; projects?: ReadonlyArray<Counted | string> };
type Suggestion = { value: string; label: string; desc: string };

// What a query box completes to: a `tag:` term per [tag, count] and a `project:` term per
// [name, count] (or per name, where there is no count).
export const suggestionsOf = ({ tags = [], projects = [] }: QueryWords): Suggestion[] => [
  ...tags.map(([tag, count]) => ({ value: term("tag", tag), label: term("tag", tag), desc: String(count) })),
  ...projects.map((project) => {
    const [name, count] = Array.isArray(project) ? project : [project, null];
    return { value: term("project", name), label: term("project", name), desc: count == null ? "" : String(count) };
  }),
];

export type KeptQuery = { id: string; name: string; query: string; count?: number | null };

type SavedQueriesProps = {
  label: string;
  kept: KeptQuery[];
  query: string;
  onPick: (kept: KeptQuery) => void;
  onRemove: (kept: KeptQuery) => unknown;
  onSave: (name: string) => Promise<unknown>;
  noun: string;
  name: string;
  saveLabel: string;
  className?: string;
};

type NameLineProps = { name: string; naming: string; onNaming: (name: string | null) => void; onSave: () => void };

// The line a typed query is named in before it is kept.
function NameLine({ name, naming, onNaming, onSave }: NameLineProps): JSX.Element {
  return <div class="plib-meta row gap-6">
    <TextField label={t("name this {what}", { what: name })} value={naming} placeholder={t("name")} onInput={(event) => onNaming(event.currentTarget.value)} />
    <button type="button" class="btn filled small" disabled={naming.trim() === ""} onClick={onSave}>{t("save {what}", { what: name })}</button>
    <button type="button" class="btn text small" onClick={() => onNaming(null)}>{t("cancel")}</button>
  </div>;
}

// `kept` [{id, name, query, count?}], the one matching `query` shown on; `onPick(k)` and `onRemove(k)`.
// The typed query, not kept yet, is offered as `saveLabel`; it is named in a line under the row and
// `onSave(name)` keeps it (a promise of true once it is). `noun` names one in the remove button
// ("saved search"), `name` in the naming line ("search": "name this search", "save search").
// Its × asks first, with the shared RemoveDialog (canvas 2026-10-24, 1A).
export function SavedQueries({ label, kept, query, onPick, onRemove, onSave, noun, name, saveLabel, className = "" }: SavedQueriesProps): JSX.Element {
  const [naming, setNaming] = useState<string | null>(null); // the name being typed, or null
  const [removing, setRemoving] = useState<KeptQuery | null>(null);
  const typed = query.trim();
  const isOffered = typed !== "" && !kept.some((one) => one.query === typed) && naming === null;
  const handleSave = () => onSave(naming ?? "").then((isDone) => { if (isDone) setNaming(null); });
  return <>{(kept.length > 0 || isOffered) && <div class={classes("tag-row", className)} role="group" aria-label={label}>
      {kept.map((one) => <span class="saved-query" key={one.id}>
        <Chip on={one.query === typed} title={one.query} count={one.count} onClick={() => onPick(one)}>{one.name}</Chip>
        <IconButton icon={IconX} size="xs" label={t("remove the {what} {name}", { what: noun, name: one.name })}
          hint={t("remove this {what}…", { what: noun })} onClick={() => setRemoving(one)} />
      </span>)}
      {isOffered && <Chip onClick={() => setNaming("")}>{saveLabel}</Chip>}
    </div>}
    {naming !== null && <NameLine name={name} naming={naming} onNaming={setNaming} onSave={handleSave} />}
    {removing && <RemoveDialog what={t("the {what} “{name}”", { what: noun, name: removing.name })} kind={noun}
      stays={t("Only its name goes: what it finds stays, and {query} can be typed again.", { query: removing.query })}
      onConfirm={() => onRemove(removing)} onClose={() => setRemoving(null)} />}</>;
}
