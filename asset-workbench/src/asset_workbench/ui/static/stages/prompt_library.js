"use strict";

// The prompt library drawer on the prompts step: prompts saved from any project,
// to search and to put into this batch. It only shows and reports; the stage
// owns the batch, so inserting and replacing are the stage's to do.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconTrash, IconX } from "../ui/icons.js";

function savedOn(iso) {
  const when = new Date(iso);
  return Number.isNaN(when.getTime())
    ? ""
    : when.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

// Every word typed has to appear in the prompt, its label or the project it came from.
export function matching(entries, query) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    const text = `${entry.prompt}\n${entry.label || ""}\n${entry.project || ""}`.toLowerCase();
    return words.every((word) => text.includes(word));
  });
}

// `replaceable` is true while exactly one prompt is open for editing: the one
// "replace" would swap.
export function PromptLibrary({ entries, replaceable, onInsert, onReplace, onRemove, onClose }) {
  const [query, setQuery] = useState("");
  const shown = matching(entries, query);
  return html`<aside class="plib" aria-label="prompt library">
    <div class="plib-head">
      <span class="plib-title">Library</span>
      <span class="count">${entries.length} saved</span>
      <span class="grow"></span>
      <button type="button" class="icon-btn" aria-label="close the library" title="close" onClick=${onClose}>
        <${IconX} size=${14} /></button>
    </div>
    <input type="search" class="plib-search" aria-label="search saved prompts"
      placeholder="search saved prompts" value=${query}
      onInput=${(e) => setQuery(e.currentTarget.value)} />
    <div class="plib-list">
      ${entries.length === 0 && html`<div class="hint">Nothing saved yet. Use the bookmark on a prompt, or
        <b>save kept to library</b>, and it shows up here for every project.</div>`}
      ${entries.length > 0 && shown.length === 0 && html`<div class="hint">No saved prompt matches “${query.trim()}”.</div>`}
      ${shown.map((entry) => html`<div class="plib-item" key=${entry.id}>
        <div class="plib-text">${entry.prompt}</div>
        <div class="plib-meta">
          <span class="hint">${entry.project || ""}${entry.project && entry.created ? " · " : ""}${savedOn(entry.created)}</span>
          <span class="grow"></span>
          <button type="button" class="btn tonal small" onClick=${() => onInsert(entry)}>insert</button>
          <button type="button" class="btn tonal small" disabled=${!replaceable}
            title=${replaceable ? "swap the prompt you are editing for this one" : "open a prompt for editing first"}
            onClick=${() => onReplace(entry)}>replace</button>
          <button type="button" class="icon-btn" aria-label=${"remove from the library: " + entry.prompt.slice(0, 40)}
            title="remove from the library" onClick=${() => onRemove(entry)}><${IconTrash} size=${14} /></button>
        </div>
      </div>`)}
    </div>
    <div class="hint plib-foot">Shared by every project. <b>Insert</b> adds below the last prompt;
      <b>replace</b> swaps the prompt you have open for editing.</div>
  </aside>`;
}
