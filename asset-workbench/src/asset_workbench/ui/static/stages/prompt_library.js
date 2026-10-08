"use strict";

// The prompt library drawer on the prompts step: prompts saved from any project,
// to search and to put into this batch. It only shows and reports; the stage
// owns the batch, so inserting and replacing are the stage's to do.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconTrash, IconX } from "../ui/icons.js";
import { tagCounts } from "../shared/marks.js";

function savedOn(iso) {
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

// `replaceable` is true while exactly one prompt is open for editing: the one
// "replace" would swap.
export function PromptLibrary({ entries, replaceable, onInsert, onReplace, onRemove, onUntag, onClose }) {
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState([]);
  const counts = tagCounts(entries);
  const shown = matching(entries, query, picked);
  const toggleTag = (tag) =>
    setPicked((now) => (now.includes(tag) ? now.filter((t) => t !== tag) : [...now, tag]));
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
