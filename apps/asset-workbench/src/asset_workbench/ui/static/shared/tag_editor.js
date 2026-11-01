"use strict";

// Adding and removing tags on one thing: the tag box the viewer, a saved prompt's row and the
// catalog's forms use, and the describe model's suggestions under it.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { TextField } from "../ui/fields.js";
import { IconSparkles } from "../ui/icons.js";
import { TagChip } from "../ui/chip.js";
import { useAction } from "../ui/action.js";
import { t, tn } from "../lib/i18n.js";
import * as api from "../lib/api.js";
import { offeredTags, useVocabulary } from "./tag_vocab.js";

export const MAX_TAGS = 12;

// Adds a tag on Enter or comma. It offers the open game's tags (shared/tag_vocab.js), then
// `suggestions` (tags the caller knows of); a tag typed under an old spelling is added as the
// tag kept for it. `suggest` (`{render_id}` or `{library_id}`, a picture) adds *suggest tags*:
// the describe model looks at it and its tags come back as rows to add from (TagSuggestions).
// `onAddAll(tags)` adds several at once (else `onAdd` is called for each).
export function TagEditor({ tags, suggestions = [], onAdd, onAddAll = null, onRemove, inputRef, suggest = null }) {
  const [draft, setDraft] = useState("");
  const [suggested, setSuggested] = useState(null);
  const vocabulary = useVocabulary();
  const aliases = (vocabulary && vocabulary.aliases) || {};
  const full = tags.length >= MAX_TAGS;
  const add = (name) => {
    const typed = name.trim().toLowerCase();
    const text = aliases[typed] || typed;
    if (!text || tags.includes(text) || full) return;
    onAdd(text);
    setDraft("");
  };
  const addAll = (list) => {
    const room = list.filter((tag) => !tags.includes(tag)).slice(0, MAX_TAGS - tags.length);
    if (!room.length) return;
    if (onAddAll) onAddAll(room);
    else room.forEach(onAdd);
  };
  const needle = draft.trim().toLowerCase();
  const keptAs = needle && aliases[needle];
  const offered = offeredTags(vocabulary, suggestions).filter((s) => !tags.includes(s) && s.includes(needle)).slice(0, 8);
  return html`<div class="tagedit">
    <div class="lbx-block-head"><span class="lbx-label">${t("tags")}</span><span class="grow"></span>
      <span class="hint mono">${t("{n} of {max}", { n: tags.length, max: MAX_TAGS })}</span></div>
    ${tags.length > 0 && html`<div class="tag-row">
      ${tags.map((tag) => html`<${TagChip} key=${tag} tag=${tag} onRemove=${() => onRemove(tag)} />`)}
    </div>`}
    <${TextField} bare inputRef=${inputRef} className="tagedit-input" label=${t("add a tag")}
      placeholder=${full ? t("tag limit reached") : t("add a tag, press Enter")} disabled=${full}
      value=${draft} maxLength="24" onInput=${(e) => setDraft(e.currentTarget.value)}
      onKeyDown=${(e) => {
        if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(draft); }
        else if (e.key === "Backspace" && draft === "" && tags.length > 0) onRemove(tags[tags.length - 1]);
      }} />
    ${keptAs && html`<div class="tag-row sug"><span class="hint">${t("{typed} is written {tag} in this game", { typed: needle, tag: keptAs })}</span></div>`}
    ${offered.length > 0 && !(suggested && !needle) && html`<div class="tag-row sug">
      <span class="hint">${t("this game's tags")}</span>
      ${offered.map((s) => html`<button type="button" class="tag-chip pick" key=${s} onClick=${() => add(s)}>+ ${s}</button>`)}
    </div>`}
    ${suggest && html`<${TagSuggestions} picture=${suggest} tags=${tags} full=${full} answer=${suggested}
      onAnswer=${setSuggested} onAdd=${add} onAddAll=${addAll} />`}
  </div>`;
}

// Describe suggests tags (tags canvas 2026-10-31, board 9): *suggest tags* asks the describe model
// about `picture` with the game's tags in the question; the answer comes as the game's tags it
// named (*add the N from the list*), the words it said another way and the tag each is kept as,
// and the tags new to the game. Nothing is added without a click.
export function TagSuggestions({ picture, tags, full, answer, onAnswer, onAdd, onAddAll }) {
  const { busy, run } = useAction();
  const ask = () => run(() => api.tags.suggest(picture), { onDone: onAnswer });
  const listed = answer ? answer.listed.filter((tag) => !tags.includes(tag)) : [];
  const fresh = answer ? answer.new.filter((tag) => !tags.includes(tag)) : [];
  const room = Math.max(0, MAX_TAGS - tags.length);
  return html`
    ${answer && listed.length > 0 && html`<div class="tag-row sug">
      <span class="hint">${t("suggested from this game's tags")}</span>
      ${listed.map((tag) => html`<button type="button" class="tag-chip pick" key=${tag} disabled=${full} onClick=${() => onAdd(tag)}>+ ${tag}</button>`)}
    </div>`}
    ${answer && answer.said_as.length > 0 && html`<div class="tag-row sug"><span class="hint">${t("said as {words}: kept as {tags}", {
      words: answer.said_as.map((s) => s.word), tags: answer.said_as.map((s) => s.tag) })}</span></div>`}
    ${answer && fresh.length > 0 && html`<div class="tag-row sug">
      <span class="hint">${t("new to this game")}</span>
      ${fresh.map((tag) => html`<button type="button" class="tag-chip pick" key=${tag} disabled=${full} onClick=${() => onAdd(tag)}>+ ${tag}</button>`)}
    </div>`}
    ${answer && !listed.length && !fresh.length && html`<div class="tag-row sug"><span class="hint">${t("nothing more to suggest")}</span></div>`}
    <div class="tagedit-suggest">
      <button type="button" class="btn tonal small" disabled=${busy} onClick=${ask}>
        <${IconSparkles} size="sm" /> ${busy ? t("suggesting…") : t("suggest tags")}</button>
      ${listed.length > 0 && room > 0 && html`<button type="button" class="btn text small" onClick=${() => onAddAll(listed)}>
        ${tn(Math.min(room, listed.length), "add the {n} from the list", "add the {n} from the list")}</button>`}
    </div>`;
}
