// Adding and removing tags on one thing: the tag box the viewer, a saved prompt's row and the
// catalog's forms use, and the describe model's suggestions under it.

import type { JSX, RefObject } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { TextField } from "../ui/fields.js";
import { IconSparkles } from "../ui/icons.js";
import { TagChip } from "../ui/chip.js";
import { useAction } from "../ui/action.js";
import { t, tn } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { offeredTags, useVocabulary } from "./tag_vocab.js";

// How many tags one thing holds, and how long one is (the server's catalog of marks, marks.py).
export const MAX_TAGS = 12;
export const MAX_TAG_LENGTH = 24;

// A picture describe looks at for tag suggestions.
export type SuggestTarget = { render_id?: string; library_id?: string };
// What describe suggested: the game's tags it named, words said another way, tags new to the game.
type Suggested = Answer<"suggestTags">;

type TagEditorProps = {
  tags: string[];
  suggestions?: ReadonlyArray<string>;
  onAdd: (tag: string) => void;
  onAddAll?: ((tags: string[]) => void) | null;
  onRemove: (tag: string) => void;
  inputRef?: RefObject<HTMLInputElement | null>;
  suggest?: SuggestTarget | null;
  // Its head (*tags*, how many of how many); a fold that says them on its line leaves it out.
  head?: boolean;
};

// The tag being typed and how a tag is added: an old spelling becomes the tag kept for it, and
// nothing is added twice or past MAX_TAGS.
function useTagAdding({ tags, onAdd, onAddAll }: Pick<TagEditorProps, "tags" | "onAdd" | "onAddAll">) {
  const [draft, setDraft] = useState("");
  const vocabulary = useVocabulary();
  const aliases: Record<string, string> = (vocabulary && vocabulary.aliases) || {};
  const isFull = tags.length >= MAX_TAGS;
  const add = (name: string) => {
    const typed = name.trim().toLowerCase();
    const text = aliases[typed] || typed;
    if (!text || tags.includes(text) || isFull) return;
    onAdd(text);
    setDraft("");
  };
  const addAll = (list: string[]) => {
    const room = list.filter((tag) => !tags.includes(tag)).slice(0, MAX_TAGS - tags.length);
    if (!room.length) return;
    if (onAddAll) onAddAll(room);
    else room.forEach(onAdd);
  };
  return { draft, setDraft, vocabulary, aliases, isFull, add, addAll };
}

type TagOffersProps = { label: string; tags: string[]; disabled?: boolean; onAdd: (tag: string) => void };

// A row of tags to add with a click, said what they are; nothing with none.
function TagOffers({ label, tags, disabled, onAdd }: TagOffersProps): JSX.Element | null {
  if (!tags.length) return null;
  return <div class="tag-row sug">
    <span class="hint">{label}</span>
    {tags.map((tag) => <button type="button" class="tag-chip pick" key={tag} disabled={disabled} onClick={() => onAdd(tag)}>+ {tag}</button>)}
  </div>;
}

// Adds a tag on Enter or comma. It offers the open game's tags (shared/tag_vocab.ts), then
// `suggestions` (tags the caller knows of); a tag typed under an old spelling is added as the
// tag kept for it. `suggest` (`{render_id}` or `{library_id}`, a picture) adds *suggest tags*:
// the describe model looks at it and its tags come back as rows to add from (TagSuggestions).
// `onAddAll(tags)` adds several at once (else `onAdd` is called for each).
export function TagEditor({ tags, suggestions = [], onAdd, onAddAll = null, onRemove, inputRef, suggest = null, head = true }: TagEditorProps): JSX.Element {
  const [suggested, setSuggested] = useState<Suggested | null>(null);
  const { draft, setDraft, vocabulary, aliases, isFull, add, addAll } = useTagAdding({ tags, onAdd, onAddAll });
  const needle = draft.trim().toLowerCase();
  const keptAs = needle && aliases[needle];
  const offered = offeredTags(vocabulary, suggestions).filter((tag) => !tags.includes(tag) && tag.includes(needle)).slice(0, 8);
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter" || event.key === ",") { event.preventDefault(); add(draft); }
    else if (event.key === "Backspace" && draft === "" && tags.length > 0) onRemove(tags[tags.length - 1]);
  };
  return <div class="tagedit stack gap-8">
    {head && <div class="lbx-block-head"><span class="lbx-label">{t("tags")}</span><span class="grow"></span>
      <span class="hint mono">{t("{n} of {max}", { n: tags.length, max: MAX_TAGS })}</span></div>}
    {tags.length > 0 && <div class="tag-row">
      {tags.map((tag) => <TagChip key={tag} tag={tag} onRemove={() => onRemove(tag)} />)}
    </div>}
    <TextField bare inputRef={inputRef} className="tagedit-input" label={t("add a tag")}
      placeholder={isFull ? t("tag limit reached") : t("add a tag, press Enter")} disabled={isFull}
      value={draft} maxLength={MAX_TAG_LENGTH} onInput={(event) => setDraft(event.currentTarget.value)}
      onKeyDown={handleKeyDown} />
    {keptAs && <div class="tag-row sug"><span class="hint">{t("{typed} is written {tag} in this game", { typed: needle, tag: keptAs })}</span></div>}
    {!(suggested && !needle) && <TagOffers label={t("this game's tags")} tags={offered} onAdd={add} />}
    {suggest && <TagSuggestions picture={suggest} tags={tags} isFull={isFull} answer={suggested}
      onAnswer={setSuggested} onAdd={add} onAddAll={addAll} />}
  </div>;
}

// Describe suggests tags (tags canvas 2026-10-31, board 9): *suggest tags* asks the describe model
// about `picture` with the game's tags in the question; the answer comes as the game's tags it
// named (*add the N from the list*), the words it said another way and the tag each is kept as,
// and the tags new to the game. Nothing is added without a click.
type TagSuggestionsProps = {
  picture: SuggestTarget;
  tags: string[];
  isFull: boolean;
  answer: Suggested | null;
  onAnswer: (answer: Suggested) => void;
  onAdd: (tag: string) => void;
  onAddAll: (tags: string[]) => void;
};

export function TagSuggestions({ picture, tags, isFull, answer, onAnswer, onAdd, onAddAll }: TagSuggestionsProps): JSX.Element {
  const { busy, run } = useAction();
  const ask = () => run(() => api.tags.suggest(picture), { onDone: onAnswer });
  const listed = answer ? answer.listed.filter((tag) => !tags.includes(tag)) : [];
  const fresh = answer ? answer.new.filter((tag) => !tags.includes(tag)) : [];
  const room = Math.max(0, MAX_TAGS - tags.length);
  return <><TagOffers label={t("suggested from this game's tags")} tags={listed} disabled={isFull} onAdd={onAdd} />
    {answer && answer.said_as.length > 0 && <div class="tag-row sug"><span class="hint">{t("said as {words}: kept as {tags}", {
      words: answer.said_as.map((said) => said.word), tags: answer.said_as.map((said) => said.tag) })}</span></div>}
    <TagOffers label={t("new to this game")} tags={fresh} disabled={isFull} onAdd={onAdd} />
    {answer && !listed.length && !fresh.length && <div class="tag-row sug"><span class="hint">{t("nothing more to suggest")}</span></div>}
    <div class="tagedit-suggest row gap-8">
      <button type="button" class="btn tonal small" disabled={busy} onClick={ask}>
        <IconSparkles size="sm" /> {busy ? t("suggesting…") : t("suggest tags")}</button>
      {listed.length > 0 && room > 0 && <button type="button" class="btn text small" onClick={() => onAddAll(listed)}>
        {tn(Math.min(room, listed.length), "add the {n} from the list", "add the {n} from the list")}</button>}
    </div></>;
}
