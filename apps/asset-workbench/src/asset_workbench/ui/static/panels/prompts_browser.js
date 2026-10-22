"use strict";

// The saved prompts on the prompts place: a list on the left, the picked prompt on the right with its
// text, tags, versions and variations. The drawer on the prompts step keeps its own panes
// (shared/prompt_panes.js); this one has no batch to put a prompt into, so it is for reading,
// keeping tidy and writing variations from.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { usePref } from "../lib/prefs.js";
import { copyText } from "../lib/download.js";
import { diffWords } from "../lib/diff.js";
import { useBanner } from "../ui/banner.js";
import { QueryInput, TextField } from "../ui/components.js";
import { IconCopy, IconPencil, IconTrash, IconX } from "../ui/icons.js";
import { TagEditor } from "../shared/marks.js";
import { savedOn } from "../shared/prompt_panes.js";

const PAGE = 100;
const SEARCH_DELAY = 150;
const QUERY_KEYS = ["tag", "project", "label", "is", "has"];
const term = (key, value) => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;
const nameOf = (entry) => entry.label || entry.prompt.slice(0, 40);
const history = (entry) =>
  [entry.variations > 0 && `${entry.variations} var`, entry.versions > 0 && `v${entry.versions + 1}`].filter(Boolean).join(" · ");

export function PromptsBrowser({ revision, onChanged }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner(e, true);
  const [query, setQuery] = usePref("prompts_place.query", "", { scope: "global" });
  const [limit, setLimit] = useState(PAGE);
  const [found, setFound] = useState(null);
  const [facets, setFacets] = useState({ tags: [], projects: [] });
  const [searches, setSearches] = useState([]);
  const [naming, setNaming] = useState(null);
  const [pickedId, setPickedId] = useState(null);
  const [tick, setTick] = useState(0); // up when this pane changed the library itself
  const changed = () => { setTick((n) => n + 1); onChanged(); };

  useEffect(() => {
    api.promptLibrary.facets().then(setFacets).catch(fail);
    api.promptLibrary.searches().then((d) => setSearches(d.searches)).catch(fail);
  }, [revision, tick]);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      api.promptLibrary.search(query, { limit }).then((d) => current && setFound(d)).catch(fail);
    }, SEARCH_DELAY);
    return () => { current = false; clearTimeout(timer); };
  }, [query, limit, revision, tick]);

  const entries = found ? found.entries : [];
  // The prompt open on the right: the one picked, else the first the list shows.
  const picked = entries.find((e) => e.id === pickedId) || entries[0] || null;
  const asked = query.trim() !== "";
  const kept = searches.find((s) => s.query === query.trim());
  const suggestions = [
    ...facets.tags.map(([tag, n]) => ({ value: term("tag", tag), label: term("tag", tag), desc: String(n) })),
    ...facets.projects.map(([name, n]) => ({ value: term("project", name), label: term("project", name), desc: String(n) })),
  ];
  const change = (text) => { setQuery(text); setLimit(PAGE); };
  const saveSearch = () =>
    api.promptLibrary.saveSearch(naming, query)
      .then((r) => { setNaming(null); showBanner(`${r.replaced ? "replaced" : "saved"} the search “${r.search.name}”`); setTick((n) => n + 1); })
      .catch(fail);
  const dropSearch = (search) =>
    api.promptLibrary.removeSearch(search.id).then(() => setTick((n) => n + 1)).catch(fail);

  return html`<div class="pbrowse">
    <div class="pbrowse-list">
      <${QueryInput} label="search saved prompts" value=${query} onChange=${change} keys=${QUERY_KEYS}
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
      <div class="pbrowse-items" role="listbox" aria-label="saved prompts">
        ${found && found.total === 0 && !asked && html`<div class="hint">Nothing saved yet. Use the bookmark on a prompt, or
          <b>save kept to library</b>, and it shows up here for every project.</div>`}
        ${found && found.total === 0 && asked && html`<div class="hint">No saved prompt matches “${query.trim()}”.</div>`}
        ${entries.map((entry) => html`<button type="button" role="option" key=${entry.id}
          class=${"pitem" + (picked && picked.id === entry.id ? " on" : "")} aria-selected=${!!picked && picked.id === entry.id}
          onClick=${() => setPickedId(entry.id)}>
          <span class="pitem-head"><b>${nameOf(entry)}</b><span class="hint mono">${history(entry)}</span></span>
          <span class="pitem-text">${entry.prompt}</span>
        </button>`)}
        ${found && entries.length < found.total && html`<button type="button" class="btn tonal small"
          onClick=${() => setLimit((n) => n + PAGE)}>show more (${found.total - entries.length} left)</button>`}
      </div>
    </div>
    ${picked
      ? html`<${PromptDetail} key=${picked.id} entry=${picked} facets=${facets} revision=${revision + tick}
          onChanged=${changed} onPick=${setPickedId} />`
      : html`<div class="pdetail pdetail-empty hint">Pick a saved prompt to see its text, versions and variations.</div>`}
  </div>`;
}

function PromptDetail({ entry, facets, revision, onChanged, onPick }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner(e, true);
  const [draft, setDraft] = useState(null); // the text being edited, or null
  const [versions, setVersions] = useState([]);
  const [chosen, setChosen] = useState(null); // the version id being compared
  const [kids, setKids] = useState([]);
  const [gone, setGone] = useState(false); // removed: its versions are no longer asked for

  useEffect(() => {
    if (gone) return undefined;
    let current = true;
    api.promptLibrary.versions(entry.id).then((d) => current && setVersions(d.versions)).catch(fail);
    api.promptLibrary.search("", { parent: entry.id }).then((d) => current && setKids(d.entries)).catch(fail);
    return () => { current = false; };
  }, [entry.id, entry.prompt, revision, gone]);

  const now = versions[0];
  const compared = versions.find((v) => v.id === chosen) || versions[1] || null;
  const tags = entry.tags || [];
  const retag = (change) => api.promptLibrary.tag(entry.id, change).then(onChanged).catch(fail);
  const saveDraft = () =>
    api.promptLibrary.edit(entry.id, draft).then(() => { setDraft(null); onChanged(); }).catch(fail);
  const restore = () =>
    api.promptLibrary.restore(entry.id, compared.id)
      .then(() => { showBanner("restored that version"); setChosen(null); onChanged(); }).catch(fail);
  const remove = () => { setGone(true); return api.promptLibrary.remove(entry.id).then(onChanged).catch((e) => { setGone(false); fail(e); }); };
  const makeRoot = () => api.promptLibrary.setParent(entry.id, null).then(onChanged).catch(fail);

  return html`<section class="pdetail" aria-label=${"saved prompt " + nameOf(entry)}>
    <div class="pdetail-head">
      <h2>${nameOf(entry)}</h2>
      <span class="hint">${entry.project || ""}${entry.project ? " · " : ""}saved ${savedOn(entry.created)}</span>
      <span class="grow"></span>
      <button type="button" class="icon-btn" aria-label="copy the prompt" title="copy"
        onClick=${() => copyText(entry.prompt).then((ok) => ok && showBanner("prompt copied"))}><${IconCopy} size=${14} /></button>
      <button type="button" class="icon-btn" aria-label="edit the text" title="edit; the old text is kept as a version"
        onClick=${() => setDraft(entry.prompt)}><${IconPencil} size=${14} /></button>
      <button type="button" class="icon-btn" aria-label=${"remove from the library: " + nameOf(entry)}
        title="remove from the library" onClick=${remove}><${IconTrash} size=${14} /></button>
    </div>
    ${entry.parent_id && html`<div class="hint">a variation of another saved prompt ·
      <button type="button" class="fchip" onClick=${makeRoot}>make it a prompt of its own</button></div>`}

    ${draft === null
      ? html`<div class="pdetail-text">${entry.prompt}</div>`
      : html`<label class="field">
          <textarea aria-label="edit the saved prompt" rows="4" value=${draft} onInput=${(e) => setDraft(e.currentTarget.value)}></textarea></label>
        <div class="plib-meta"><span class="grow"></span>
          <button type="button" class="btn filled small" disabled=${draft.trim() === ""} onClick=${saveDraft}>save</button>
          <button type="button" class="btn tonal small" onClick=${() => setDraft(null)}>cancel</button></div>`}

    <${TagEditor} tags=${tags} suggestions=${facets.tags.map(([tag]) => tag)}
      onAdd=${(tag) => retag({ add_tags: [tag] })} onRemove=${(tag) => retag({ remove_tags: [tag] })} />

    <div class="pdetail-cols">
      <div>
        <div class="cap">versions</div>
        ${versions.length <= 1 && html`<div class="hint">One text so far. Editing keeps the old one here.</div>`}
        ${versions.length > 1 && html`<ol class="pline" aria-label="versions, newest first">
          ${versions.map((v, i) => html`<li key=${v.id}>
            <button type="button" class=${"pline-row" + (compared && v.id === compared.id ? " on" : "")}
              aria-pressed=${!!compared && v.id === compared.id} onClick=${() => setChosen(v.id)}>
              <span class="pline-dot"></span>
              <span><b>${v.current ? "now" : `v${versions.length - i}`}</b>
                <span class="hint">${v.current ? "current" : (v.note ? v.note + " · " : "") + "replaced " + savedOn(v.created)}</span></span>
            </button></li>`)}
        </ol>
        ${compared && !compared.current && html`<div class="pdiff" aria-label="what changed from this version to now">
          ${diffWords(compared.prompt, now.prompt).map((part, i) => part.kind === "same"
            ? html`<span key=${i}>${part.text} </span>`
            : part.kind === "add" ? html`<ins key=${i}>${part.text} </ins>` : html`<del key=${i}>${part.text} </del>`)}
        </div>
        <div class="plib-meta"><button type="button" class="btn tonal small" onClick=${restore}>restore this version</button></div>`}`}
      </div>
      <div>
        <div class="cap">variations ${kids.length > 0 && html`<span class="mono">${kids.length}</span>`}</div>
        ${kids.length === 0 && html`<div class="hint">None filed under this prompt. Write variations of it on the
          prompts step, or file another saved prompt here.</div>`}
        <div class="pkids">
          ${kids.map((kid) => html`<button type="button" class="pitem" key=${kid.id} onClick=${() => onPick(kid.id)}>
            <span class="pitem-head"><b>${nameOf(kid)}</b></span><span class="pitem-text">${kid.prompt}</span></button>`)}
        </div>
      </div>
    </div>
  </section>`;
}
