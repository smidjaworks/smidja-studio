"use strict";

// The panes the prompt library is made of: the saved prompts and the saved styles. The
// drawer on the prompts step passes insert and replace handlers; the prompts place
// leaves them out, since it has no batch to put a prompt into.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconTrash, IconX } from "../ui/icons.js";
import { tagCounts } from "./marks.js";

export function savedOn(iso) {
  const when = new Date(iso);
  return Number.isNaN(when.getTime())
    ? ""
    : when.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

// Every word typed has to appear in the prompt, its label, its tags or the project
// it came from, and an entry must carry every tag picked.
export function matching(entries, query, picked = []) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    const tags = entry.tags || [];
    const text = `${entry.prompt}\n${entry.label || ""}\n${entry.project || ""}\n${tags.join(" ")}`.toLowerCase();
    return words.every((word) => text.includes(word)) && picked.every((tag) => tags.includes(tag));
  });
}

// With no `onInsert` (the prompts page, which has no batch) the insert and replace buttons go.
export function PromptsPane({ entries, replaceable, onInsert, onReplace, onRemove, onUntag }) {
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState([]);
  const counts = tagCounts(entries);
  const shown = matching(entries, query, picked);
  const toggleTag = (tag) =>
    setPicked((now) => (now.includes(tag) ? now.filter((t) => t !== tag) : [...now, tag]));
  return html`<input type="search" class="plib-search" aria-label="search saved prompts"
      placeholder="search saved prompts" value=${query}
      onInput=${(e) => setQuery(e.currentTarget.value)} />
    ${counts.length > 0 && html`<div class="tag-row" role="group" aria-label="filter by tag">
      ${counts.map(([tag, n]) => html`<button type="button" key=${tag}
        class=${"fchip" + (picked.includes(tag) ? " on" : "")} aria-pressed=${picked.includes(tag)}
        onClick=${() => toggleTag(tag)}>${tag} <span class="mono">${n}</span></button>`)}
    </div>`}
    <div class="plib-list">
      ${entries.length === 0 && html`<div class="hint">Nothing saved yet. Use the bookmark on a prompt, or
        <b>save kept to library</b>, and it shows up here for every project.</div>`}
      ${entries.length > 0 && shown.length === 0 && html`<div class="hint">No saved prompt matches${query.trim() ? " “" + query.trim() + "”" : " those tags"}.</div>`}
      ${shown.map((entry) => html`<div class="plib-item" key=${entry.id}>
        <div class="plib-text">${entry.prompt}</div>
        ${(entry.tags || []).length > 0 && html`<div class="tag-row">
          ${entry.tags.map((tag) => html`<span class="tag-chip live" key=${tag}>${tag}
            <button type="button" aria-label=${"remove tag " + tag} onClick=${() => onUntag(entry, tag)}>
              <${IconX} size=${9} /></button></span>`)}
        </div>`}
        <div class="plib-meta">
          <span class="hint">${entry.project || ""}${entry.project && entry.created ? " · " : ""}${savedOn(entry.created)}</span>
          <span class="grow"></span>
          ${onInsert && html`<button type="button" class="btn tonal small" onClick=${() => onInsert(entry)}>insert</button>
          <button type="button" class="btn tonal small" disabled=${!replaceable}
            title=${replaceable ? "swap the prompt you are editing for this one" : "open a prompt for editing first"}
            onClick=${() => onReplace(entry)}>replace</button>`}
          <button type="button" class="icon-btn" aria-label=${"remove from the library: " + entry.prompt.slice(0, 40)}
            title="remove from the library" onClick=${() => onRemove(entry)}><${IconTrash} size=${14} /></button>
        </div>
      </div>`)}
    </div>
    <div class="hint plib-foot">Shared by every project.${onInsert && html` <b>Insert</b> adds below the last prompt;
      <b>replace</b> swaps the prompt you have open for editing.`}</div>`;
}

// A style is the part of a prompt that stays the same, kept under a name.
// With no `onSave` and no `onAddToRules` (the prompts page) a style can only be read and removed.
export function StylesPane({ styles, rules, hasPrompts, onSave, onAddToRules, onAppendToAll, onRemove }) {
  const [name, setName] = useState("");
  const canSave = name.trim() !== "" && (rules || "").trim() !== "";
  return html`<div class="plib-list">
      ${styles.length === 0 && html`<div class="hint">No styles yet. Write the rules for the writer
        (the part of every prompt that stays the same), name it below, and it is kept here for every project.</div>`}
      ${styles.map((style) => html`<div class="plib-item" key=${style.id}>
        <div class="plib-meta"><b class="plib-name">${style.name}</b><span class="grow"></span>
          <button type="button" class="icon-btn" aria-label=${"remove the style " + style.name}
            title="remove the style" onClick=${() => onRemove(style)}><${IconTrash} size=${14} /></button></div>
        <div class="plib-text">${style.line}</div>
        <div class="plib-meta">
          <span class="hint">${style.project || ""}${style.project && style.created ? " · " : ""}${savedOn(style.created)}</span>
          <span class="grow"></span>
          ${onAddToRules && html`<button type="button" class="btn tonal small" onClick=${() => onAddToRules(style)}
            title="add this to the rules for the writer, so new prompts follow it">add to rules</button>
          <button type="button" class="btn tonal small" disabled=${!hasPrompts} onClick=${() => onAppendToAll(style)}
            title=${hasPrompts ? "add this to the end of every prompt you have kept (undo for 30 seconds)" : "write some prompts first"}>
            append to all</button>`}
        </div>
      </div>`)}
    </div>
    ${onSave && html`<div class="plib-save">
      <b>Save the rules as a style</b>
      <span class="hint">${(rules || "").trim() ? "The text in “rules for the writer” is saved under this name. A name already used is replaced."
        : "Write something in “rules for the writer” first."}</span>
      <div class="plib-meta">
        <input class="select text" aria-label="style name" placeholder="style name" value=${name} maxlength="60"
          onInput=${(e) => setName(e.currentTarget.value)} />
        <button type="button" class="btn filled small" disabled=${!canSave}
          onClick=${() => Promise.resolve(onSave(name)).then((ok) => ok && setName(""))}>save rules as style</button>
      </div>
    </div>`}`;
}
