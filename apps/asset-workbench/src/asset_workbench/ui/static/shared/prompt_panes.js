"use strict";

// The panes the prompt library is made of: the saved prompts and the saved styles. The
// drawer on the prompts step passes insert and replace handlers; the prompts place
// leaves them out, since it has no batch to put a prompt into.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { useBanner } from "../ui/banner.js";
import { MenuButton, QueryInput, TextField } from "../ui/components.js";
import { Dialog } from "../ui/dialog.js";
import { IconTrash, IconX } from "../ui/icons.js";

const PAGE = 100; // how many saved prompts show before "show more"
const SEARCH_DELAY = 150; // ms of quiet after typing before the library is asked
const QUERY_KEYS = ["tag", "project", "label", "is", "has"];

export function savedOn(iso) {
  const when = new Date(iso);
  return Number.isNaN(when.getTime())
    ? ""
    : when.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

// Every word typed has to appear in the prompt, its label, its tags or the project it came
// from. The library itself is searched by the server (see PromptsPane); this is for the lists
// the page already holds whole, such as one project's prompts.
export function matching(entries, query, picked = []) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return entries.filter((entry) => {
    const tags = entry.tags || [];
    const text = `${entry.prompt}\n${entry.label || ""}\n${entry.project || ""}\n${tags.join(" ")}`.toLowerCase();
    return words.every((word) => text.includes(word)) && picked.every((tag) => tags.includes(tag));
  });
}

// A value as a search term spells it: quoted when it holds a space.
const term = (key, value) => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;

// The saved prompts, searched by the library as the box is typed in. `revision` goes up when the
// page changed the library (a prompt saved, tagged or removed), so the answer is asked for again;
// `prefKey` remembers the last search. With no `onInsert` (the prompts page, which has no batch)
// the insert and replace buttons go.
export function PromptsPane({ revision, prefKey, replaceable, onInsert, onReplace, onRemove, onUntag }) {
  const showBanner = useBanner();
  const [query, setQuery] = usePref(prefKey, "", { scope: "global" });
  const [limit, setLimit] = useState(PAGE);
  const [found, setFound] = useState(null); // { entries, total } of the last answer
  const [facets, setFacets] = useState({ tags: [], projects: [] });
  const [searches, setSearches] = useState([]);
  const [naming, setNaming] = useState(null); // the name being typed for the search, or null
  const [filing, setFiling] = useState(null); // the prompt being filed under another, or null
  const [tick, setTick] = useState(0); // goes up when this pane changed the library itself
  const fail = (e) => showBanner(e, true);

  // What the box can suggest, and the searches kept: asked for again whenever the library changed.
  useEffect(() => {
    api.promptLibrary.facets().then(setFacets).catch(fail);
    api.promptLibrary.searches().then((d) => setSearches(d.searches)).catch(fail);
  }, [revision]);
  // The answer, after a pause in typing; a slow answer to an older search is dropped.
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      // Nothing searched: the prompts that are not variations, each with its variations under it.
      api.promptLibrary.search(query, { limit, roots: query.trim() === "" }).then((d) => current && setFound(d)).catch(fail);
    }, SEARCH_DELAY);
    return () => { current = false; clearTimeout(timer); };
  }, [query, limit, revision, tick]);
  const fileUnder = (entry, parent) =>
    api.promptLibrary.setParent(entry.id, parent.id)
      .then(() => { setFiling(null); setTick((n) => n + 1); showBanner("filed as a variation"); })
      .catch(fail);
  const makeRoot = (entry) =>
    api.promptLibrary.setParent(entry.id, null)
      .then(() => { setTick((n) => n + 1); showBanner("no longer a variation"); })
      .catch(fail);

  const suggestions = [
    ...facets.tags.map(([tag, n]) => ({ value: term("tag", tag), label: term("tag", tag), desc: String(n) })),
    ...facets.projects.map(([name, n]) => ({ value: term("project", name), label: term("project", name), desc: String(n) })),
  ];
  const change = (text) => { setQuery(text); setLimit(PAGE); };
  const shown = found ? found.entries : [];
  const asked = query.trim() !== "";
  const kept = searches.find((s) => s.query === query.trim());
  const saveSearch = () =>
    api.promptLibrary.saveSearch(naming, query)
      .then((r) => {
        setNaming(null);
        showBanner(r.replaced ? `replaced the search “${r.search.name}”` : `saved the search “${r.search.name}”`);
        return api.promptLibrary.searches();
      })
      .then((d) => setSearches(d.searches))
      .catch(fail);
  const dropSearch = (search) =>
    api.promptLibrary.removeSearch(search.id)
      .then(() => setSearches((now) => now.filter((s) => s.id !== search.id)))
      .catch(fail);
  return html`<${QueryInput} label="search saved prompts" value=${query} onChange=${change} keys=${QUERY_KEYS}
      suggestions=${suggestions} placeholder="search, or tag:idle project:fox-girl -tag:old" />
    <div class="tag-row" role="group" aria-label="saved searches">
      ${searches.map((search) => html`<span class="sq" key=${search.id}>
        <button type="button" class=${"fchip" + (search.query === query.trim() ? " on" : "")}
          aria-pressed=${search.query === query.trim()} title=${search.query}
          onClick=${() => change(search.query)}>${search.name}</button>
        <button type="button" class="icon-btn" aria-label=${"remove the saved search " + search.name}
          title="remove this saved search" onClick=${() => dropSearch(search)}><${IconX} size=${10} /></button>
      </span>`)}
      ${asked && !kept && naming === null && html`<button type="button" class="fchip"
        onClick=${() => setNaming("")}>+ save this search</button>`}
    </div>
    ${naming !== null && html`<div class="plib-meta">
      <${TextField} label="name this search" value=${naming} placeholder="name"
        onInput=${(e) => setNaming(e.currentTarget.value)} />
      <button type="button" class="btn filled small" disabled=${naming.trim() === ""} onClick=${saveSearch}>save search</button>
      <button type="button" class="btn tonal small" onClick=${() => setNaming(null)}>cancel</button>
    </div>`}
    ${found && asked && html`<div class="hint" role="status">${found.total} match${found.total === 1 ? "" : "es"}</div>`}
    <div class="plib-list">
      ${found && found.total === 0 && !asked && html`<div class="hint">Nothing saved yet. Use the bookmark on a prompt, or
        <b>save kept to library</b>, and it shows up here for every project.</div>`}
      ${found && found.total === 0 && asked && html`<div class="hint">No saved prompt matches “${query.trim()}”.</div>`}
      ${shown.map((entry) => html`<${PromptItem} key=${entry.id} entry=${entry} nested=${!asked} revision=${revision + tick}
        replaceable=${replaceable} onInsert=${onInsert} onReplace=${onReplace} onRemove=${onRemove} onUntag=${onUntag}
        onFile=${setFiling} onRoot=${makeRoot} />`)}
      ${found && found.entries.length < found.total && html`<button type="button" class="btn tonal small"
        onClick=${() => setLimit((n) => n + PAGE)}>show more (${found.total - found.entries.length} left)</button>`}
    </div>
    ${filing && html`<${ParentPicker} entry=${filing} onPick=${fileUnder} onClose=${() => setFiling(null)} />`}
    <div class="hint plib-foot">Shared by every project.${onInsert && html` <b>Insert</b> adds below the last prompt;
      <b>replace</b> swaps the prompt you have open for editing.`}</div>`;
}

// One saved prompt. With nothing searched, a prompt with variations has a chevron that opens them
// beneath it (asked for when first opened, and again when the library changes); a search lists the
// matches flat, a variation marked as one.
function PromptItem({ entry, nested, revision, replaceable, onInsert, onReplace, onRemove, onUntag, onFile, onRoot }) {
  const showBanner = useBanner();
  const [open, setOpen] = useState(false);
  const [kids, setKids] = useState(null);
  const expandable = nested && entry.variations > 0;
  useEffect(() => {
    if (!open || !expandable) return undefined;
    let current = true;
    api.promptLibrary.search("", { parent: entry.id }).then((d) => current && setKids(d.entries))
      .catch((e) => showBanner(e, true));
    return () => { current = false; };
  }, [open, expandable, entry.id, revision]);

  const menu = [
    { id: "file", label: "variation of…", desc: "file it under another saved prompt" },
    { id: "root", label: "make a root", desc: "take it out from under its prompt", disabled: !entry.parent_id },
  ];
  return html`<div class=${"plib-item" + (nested && entry.parent_id ? " kid" : "")}>
    <div class="plib-text">${entry.prompt}</div>
    ${(entry.tags || []).length > 0 && html`<div class="tag-row">
      ${entry.tags.map((tag) => html`<span class="tag-chip live" key=${tag}>${tag}
        <button type="button" aria-label=${"remove tag " + tag} onClick=${() => onUntag(entry, tag)}>
          <${IconX} size=${9} /></button></span>`)}
    </div>`}
    <div class="plib-meta">
      ${expandable && html`<button type="button" class="fchip" aria-expanded=${open}
        title=${open ? "hide the variations" : "show the variations"}
        onClick=${() => setOpen(!open)}>${open ? "▾" : "▸"} ${entry.variations} variation${entry.variations === 1 ? "" : "s"}</button>`}
      ${!nested && entry.parent_id && html`<span class="hint">a variation</span>`}
      <span class="hint">${entry.project || ""}${entry.project && entry.created ? " · " : ""}${savedOn(entry.created)}</span>
      <span class="grow"></span>
      ${onInsert && html`<button type="button" class="btn tonal small" onClick=${() => onInsert(entry)}>insert</button>
      <button type="button" class="btn tonal small" disabled=${!replaceable}
        title=${replaceable ? "swap the prompt you are editing for this one" : "open a prompt for editing first"}
        onClick=${() => onReplace(entry)}>replace</button>`}
      <${MenuButton} icon=${true} label=${"more for " + entry.prompt.slice(0, 40)} items=${menu}
        onPick=${(id) => (id === "file" ? onFile(entry) : onRoot(entry))} />
      <button type="button" class="icon-btn" aria-label=${"remove from the library: " + entry.prompt.slice(0, 40)}
        title="remove from the library" onClick=${() => onRemove(entry)}><${IconTrash} size=${14} /></button>
    </div>
    ${open && expandable && kids && html`<div class="plib-kids">
      ${kids.map((kid) => html`<${PromptItem} key=${kid.id} entry=${kid} nested=${true} revision=${revision}
        replaceable=${replaceable} onInsert=${onInsert} onReplace=${onReplace} onRemove=${onRemove} onUntag=${onUntag}
        onFile=${onFile} onRoot=${onRoot} />`)}
    </div>`}
  </div>`;
}

// Choosing the prompt to file another one under: a search over the library, minus the prompt itself.
// One of its own variations is refused by the server, which says so in the banner.
function ParentPicker({ entry, onPick, onClose }) {
  const showBanner = useBanner();
  const [text, setText] = useState("");
  const [options, setOptions] = useState([]);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      api.promptLibrary.search(text, { limit: 30 })
        .then((d) => current && setOptions(d.entries.filter((o) => o.id !== entry.id)))
        .catch((e) => showBanner(e, true));
    }, SEARCH_DELAY);
    return () => { current = false; clearTimeout(timer); };
  }, [text]);
  return html`<${Dialog} label="file under another prompt" onClose=${onClose}>
    <h3>Make this a variation of…</h3>
    <div class="plib-text">${entry.prompt}</div>
    <${TextField} label="search saved prompts" value=${text} placeholder="search"
      onInput=${(e) => setText(e.currentTarget.value)} />
    <div class="plib-list">
      ${options.length === 0 && html`<div class="hint">No saved prompt matches.</div>`}
      ${options.map((option) => html`<button type="button" class="plib-pick" key=${option.id}
        onClick=${() => onPick(entry, option)}>${option.prompt}</button>`)}
    </div>
    <div class="plib-meta"><span class="grow"></span>
      <button type="button" class="btn tonal small" onClick=${onClose}>cancel</button></div>
  <//>`;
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
