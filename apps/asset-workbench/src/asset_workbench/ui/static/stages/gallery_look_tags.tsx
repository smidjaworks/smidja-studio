// A look's tags in its head (todo canvas 2026-11-16 (2), GB): the tags the writer picked for the
// character, each kept (its ✕ strikes it) or struck (drawn through; its ✓ keeps it again), and
// "+ tag" to add one, the game's tags offered as it is typed. Nothing changes on the pictures
// until "apply to N": the changes wait in the head, counted, and go in one request
// (POST /gallery/looks/edit) that re-tags the look's renders.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { KeptTagChip } from "../ui/chip.js";
import { TextField } from "../ui/fields.js";
import { offeredTags, useVocabulary } from "../shared/tag_vocab.js";
import { MAX_TAG_LENGTH } from "../shared/tag_editor.js";
import { t, tn } from "../lib/i18n.js";

// The most tags a look puts on its pictures besides its look tag (the server's MAX_LOOK_TAGS).
export const MAX_LOOK_TAGS = 8;

export type LookTagsDraft = { kept: string[]; struck: string[] };
type Saved = { tags: string[]; struck: string[] };

// Kept becomes struck and struck kept; a tag added here and struck again is simply gone.
export function toggled(draft: LookTagsDraft, saved: Saved, tag: string): LookTagsDraft {
  if (draft.struck.includes(tag)) return { kept: [...draft.kept, tag], struck: draft.struck.filter((s) => s !== tag) };
  const known = saved.tags.includes(tag) || saved.struck.includes(tag);
  return { kept: draft.kept.filter((k) => k !== tag), struck: known ? [...draft.struck, tag] : draft.struck };
}

export function added(draft: LookTagsDraft, tag: string): LookTagsDraft {
  if (!tag || draft.kept.includes(tag) || draft.kept.length >= MAX_LOOK_TAGS) return draft;
  return { kept: [...draft.kept, tag], struck: draft.struck.filter((s) => s !== tag) };
}

// How many tags the pictures would gain or lose on "apply".
export function changeCount(draft: LookTagsDraft, saved: Saved): number {
  return draft.kept.filter((tag) => !saved.tags.includes(tag)).length + saved.tags.filter((tag) => !draft.kept.includes(tag)).length;
}

// The chips in a steady order: as saved, then what was added; each kept or struck.
function chipsOf(draft: LookTagsDraft, saved: Saved): Array<[string, boolean]> {
  const order = [...new Set([...saved.tags, ...saved.struck, ...draft.kept, ...draft.struck])];
  return order.filter((tag) => draft.kept.includes(tag) || draft.struck.includes(tag)).map((tag) => [tag, draft.struck.includes(tag)]);
}

function useDraft(saved: Saved) {
  const fresh = (): LookTagsDraft => ({ kept: [...saved.tags], struck: [...saved.struck] });
  const [draft, setDraft] = useState<LookTagsDraft>(fresh);
  const key = JSON.stringify(saved);
  useEffect(() => setDraft(fresh()), [key]);
  return [draft, setDraft] as const;
}

// "+ tag": Enter or a comma adds what is typed (an old spelling as the tag kept for it); the game's tags
// that match are offered beside it while something is typed.
function AddTag({ draft, onAdd }: { draft: LookTagsDraft; onAdd: (tag: string) => void }): JSX.Element {
  const [typed, setTyped] = useState("");
  const vocabulary = useVocabulary();
  const aliases: Record<string, string> = (vocabulary && vocabulary.aliases) || {};
  const needle = typed.trim().toLowerCase();
  const isFull = draft.kept.length >= MAX_LOOK_TAGS;
  const add = (tag: string) => { onAdd(aliases[tag] || tag); setTyped(""); };
  const addTyped = () => { if (needle) add(needle); };
  const handleKeyDown = (event: KeyboardEvent) => { if (event.key === ",") { event.preventDefault(); addTyped(); } };
  const offered = needle ? offeredTags(vocabulary).filter((tag) => tag.includes(needle) && !draft.kept.includes(tag) && !tag.startsWith("look-")).slice(0, 5) : [];
  return <>
    <TextField bare className="tagedit-input look-add-tag" ariaLabel={t("add a tag to this look")} value={typed} maxLength={MAX_TAG_LENGTH}
      placeholder={isFull ? t("tag limit reached") : t("+ tag")} disabled={isFull}
      onInput={(event) => setTyped(event.currentTarget.value)} onEnter={addTyped} onKeyDown={handleKeyDown} />
    {offered.map((tag) => <button type="button" class="tag-chip pick" key={tag} onClick={() => add(tag)}>+ {tag}</button>)}
  </>;
}

type LookTagsProps = { saved: Saved; count: number; onApply: (draft: LookTagsDraft) => void };

export function LookTags({ saved, count, onApply }: LookTagsProps): JSX.Element {
  const [draft, setDraft] = useDraft(saved);
  const changes = changeCount(draft, saved);
  return <div class="tag-row look-tags" role="group" aria-label={t("kept and struck tags")}>
    {chipsOf(draft, saved).map(([tag, struck]) => <KeptTagChip key={tag} tag={tag} struck={struck}
      onToggle={() => setDraft(toggled(draft, saved, tag))} />)}
    <AddTag draft={draft} onAdd={(tag) => setDraft(added(draft, tag))} />
    <span class="grow"></span>
    {changes > 0 && <span class="hint">{tn(changes, "{n} change not applied", "{n} changes not applied")}</span>}
    {changes > 0 && <button type="button" class="btn tonal small" title={t("put the kept tags on this look's pictures and take the struck ones off")}
      onClick={() => onApply(draft)}>{t("apply to {n}", { n: count })}</button>}
  </div>;
}
