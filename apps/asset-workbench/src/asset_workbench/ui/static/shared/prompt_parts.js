"use strict";

// The pieces every view of the prompt library is made of: the search with its saved searches, the
// text edited in place, and a prompt's versions with what changed. The drawer on the prompts step
// (prompt_panes.js) and the prompts place (panels/prompts_browser.js) both build from these.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { diffWords } from "../lib/diff.js";
import { useBanner } from "../ui/banner.js";
import { QueryInput, TextField } from "../ui/components.js";
import { IconX } from "../ui/icons.js";
import { Chip } from "../ui/chip.js";
import { PromptChat } from "./prompt_chat.js";

const PAGE = 100; // how many saved prompts show before "show more"
export const SEARCH_DELAY = 150; // ms of quiet after typing before the library is asked
const QUERY_KEYS = ["tag", "project", "label", "is", "has"];

export function savedOn(iso) {
  const when = new Date(iso);
  return Number.isNaN(when.getTime())
    ? ""
    : when.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

// A value as a search term spells it: quoted when it holds a space.
const term = (key, value) => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;

// The saved prompts, searched by the library as the box is typed in. `revision` goes up when the
// page changed the library, so the answer is asked for again; `prefKey` remembers the last search;
// `options(query)` adds to what is asked (the drawer lists roots when nothing is typed).
export function usePromptSearch({ revision, prefKey, options = () => ({}) }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner(e, true);
  const [query, setQuery] = usePref(prefKey, "", { scope: "global" });
  const [limit, setLimit] = useState(PAGE);
  const [tick, setTick] = useState(0); // up when the view changed the library itself
  // What the box can suggest, and the searches kept: asked for again whenever the library changed.
  const [facets] = useAnswer(() => api.promptLibrary.facets(), [revision, tick], { onError: fail, initial: { tags: [], projects: [] } });
  const [kept] = useAnswer(() => api.promptLibrary.searches(), [revision, tick], { onError: fail });
  const searches = kept ? kept.searches : [];
  // The answer ({ entries, total }), after a pause in typing.
  const [found] = useAnswer(() => api.promptLibrary.search(query, { limit, ...options(query) }), [query, limit, revision, tick],
    { delay: SEARCH_DELAY, onError: fail });

  return {
    query,
    found,
    facets,
    searches,
    tick,
    entries: found ? found.entries : [],
    asked: query.trim() !== "",
    changed: () => setTick((n) => n + 1),
    change: (text) => { setQuery(text); setLimit(PAGE); },
    more: () => setLimit((n) => n + PAGE),
  };
}

// The search box and the row of saved searches under it, with naming the one typed.
export function PromptSearch({ search }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner(e, true);
  const [naming, setNaming] = useState(null); // the name being typed for the search, or null
  const { query, facets, searches, asked, change, changed } = search;
  const kept = searches.find((s) => s.query === query.trim());
  const suggestions = [
    ...facets.tags.map(([tag, n]) => ({ value: term("tag", tag), label: term("tag", tag), desc: String(n) })),
    ...facets.projects.map(([name, n]) => ({ value: term("project", name), label: term("project", name), desc: String(n) })),
  ];
  const saveSearch = () =>
    api.promptLibrary.saveSearch(naming, query)
      .then((r) => { setNaming(null); showBanner(`${r.replaced ? "replaced" : "saved"} the search “${r.search.name}”`); changed(); })
      .catch(fail);
  const dropSearch = (saved) => api.promptLibrary.removeSearch(saved.id).then(changed).catch(fail);
  return html`<${QueryInput} label="search saved prompts" value=${query} onChange=${change} keys=${QUERY_KEYS}
      suggestions=${suggestions} placeholder="search, or tag:idle project:fox-girl -tag:old" />
    <div class="tag-row" role="group" aria-label="saved searches">
      ${searches.map((saved) => html`<span class="sq" key=${saved.id}>
        <${Chip} on=${saved.query === query.trim()} title=${saved.query} onClick=${() => change(saved.query)}>${saved.name}<//>
        <button type="button" class="icon-btn" aria-label=${"remove the saved search " + saved.name}
          title="remove this saved search" onClick=${() => dropSearch(saved)}><${IconX} size=${10} /></button>
      </span>`)}
      ${asked && !kept && naming === null && html`<${Chip} onClick=${() => setNaming("")}>+ save this search<//>`}
    </div>
    ${naming !== null && html`<div class="plib-meta">
      <${TextField} label="name this search" value=${naming} placeholder="name"
        onInput=${(e) => setNaming(e.currentTarget.value)} />
      <button type="button" class="btn filled small" disabled=${naming.trim() === ""} onClick=${saveSearch}>save search</button>
      <button type="button" class="btn tonal small" onClick=${() => setNaming(null)}>cancel</button>
    </div>`}
    ${search.found && asked && html`<div class="hint" role="status">${search.found.total} match${search.found.total === 1 ? "" : "es"}</div>`}`;
}

// What the list says when the answer is empty, and its "show more".
export function SearchEmpty({ search }) {
  const { found, asked, query } = search;
  if (!found || found.total > 0) return null;
  return asked
    ? html`<div class="hint">No saved prompt matches “${query.trim()}”.</div>`
    : html`<div class="hint">Nothing saved yet. Use the bookmark on a prompt, or
        <b>save kept to library</b>, and it shows up here for every project.</div>`;
}

export function ShowMore({ search }) {
  const { found } = search;
  return found && found.entries.length < found.total
    ? html`<button type="button" class="btn tonal small" onClick=${search.more}>show more (${found.total - found.entries.length} left)</button>`
    : null;
}

// A saved prompt's text, or the box it is edited in (`draft` not null). Saving keeps the old text as a version.
// With `chat`, the writer can be asked to change the box's text (shared/prompt_chat.js).
export function PromptText({ entry, draft, setDraft, onSaved, className = "plib-text", rows, chat = false }) {
  const showBanner = useBanner();
  if (draft === null) return html`<div class=${className}>${entry.prompt}</div>`;
  const save = () =>
    api.promptLibrary.edit(entry.id, draft).then(() => { setDraft(null); onSaved(); }).catch((e) => showBanner(e, true));
  return html`<label class="field">
      <textarea aria-label="edit the saved prompt" rows=${rows} value=${draft} onInput=${(e) => setDraft(e.currentTarget.value)}></textarea></label>
    ${chat && html`<section class="regen" aria-label="ask the writer">
      <div class="cap">ask the writer</div>
      <${PromptChat} prompt=${draft} useLabel="put in the text box" onUse=${setDraft} />
      <span class="hint">Changes only what you ask. Nothing is saved until you press save, and the old text is kept as a version.</span>
    </section>`}
    <div class="plib-meta"><span class="grow"></span>
      <button type="button" class="btn filled small" disabled=${draft.trim() === ""} onClick=${save}>save</button>
      <button type="button" class="btn tonal small" onClick=${() => setDraft(null)}>cancel</button></div>`;
}

// The texts a saved prompt has had, newest first, the one picked to compare (an older one, unless
// there is none), and restoring it; restoring keeps the text it replaces, so it can be undone.
export function usePromptVersions(entry, { deps = [], skip = false, onRestored }) {
  const showBanner = useBanner();
  const [picked, setPicked] = useState(null); // the id of the version being compared
  const [answer] = useAnswer(() => (skip ? null : api.promptLibrary.versions(entry.id)), [entry.id, skip, ...deps],
    { onError: (e) => showBanner(e, true) });
  const versions = answer && answer.versions;
  const now = versions && versions[0];
  const chosen = versions && (versions.find((v) => v.id === picked) || versions[1] || versions[0]);
  const restore = () =>
    api.promptLibrary.restore(entry.id, chosen.id)
      .then(() => { showBanner("restored that version"); setPicked(null); onRestored(); })
      .catch((e) => showBanner(e, true));
  return { versions, now, chosen, pick: setPicked, restore };
}

// The versions as a list to pick from: "now", then v3, v2 ... with when each was replaced.
// `line` draws them on a timeline with a dot (the prompts place); without it, as a column of rows.
export function VersionList({ v, line = false }) {
  const { versions, chosen, pick } = v;
  return html`<ol class=${line ? "pline" : "plib-timeline"} aria-label="versions, newest first">
    ${versions.map((ver, i) => {
      const words = html`<b>${ver.current ? "now" : `v${versions.length - i}`}</b>
        <span class="hint">${ver.current ? "current" : (ver.note ? ver.note + " · " : "") + "replaced " + savedOn(ver.created)}</span>`;
      return html`<li key=${ver.id}>
        <button type="button" class=${(line ? "pline-row" : "plib-pick") + (ver === chosen ? " on" : "")}
          aria-pressed=${ver === chosen} onClick=${() => pick(ver.id)}>
          ${line ? html`<span class="pline-dot"></span><span>${words}</span>` : words}
        </button></li>`;
    })}
  </ol>`;
}

// What changed from `before` to `after`, word by word: added words underlined, removed ones struck.
export function PromptDiff({ before, after, className = "plib-text" }) {
  return html`<div class=${className} aria-label="what changed from this version to now">
    ${diffWords(before, after).map((part, i) => part.kind === "same"
      ? html`<span key=${i}>${part.text} </span>`
      : part.kind === "add" ? html`<ins key=${i}>${part.text} </ins>` : html`<del key=${i}>${part.text} </del>`)}
  </div>`;
}
