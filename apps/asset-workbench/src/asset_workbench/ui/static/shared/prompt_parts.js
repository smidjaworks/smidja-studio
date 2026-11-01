"use strict";

// The pieces every view of the prompt library is made of: the search with its saved searches, the
// text edited in place, and a prompt's versions with what changed. The drawer on the prompts step
// (prompt_panes.js) and the prompts place (panels/prompts_browser.js) both build from these.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { useBanner } from "../ui/banner.js";
import { QueryInput } from "../ui/query_input.js";
import { PromptChat } from "./prompt_chat.js";
import { dayText } from "../lib/format.js";
import { SavedQueries, suggestionsOf } from "./saved_queries.js";
import { EmptyState, NoMatch } from "../ui/empty.js";
import { IconBookmark } from "../ui/icons.js";
import { TextArea } from "../ui/fields.js";

const PAGE = 100; // how many saved prompts show before "show more"
export const SEARCH_DELAY = 150; // ms of quiet after typing before the library is asked
const QUERY_KEYS = ["tag", "project", "label", "is", "has"];

// The day a prompt was saved, "Oct 23".
export const savedOn = (iso) => dayText(iso);

// The saved prompts, searched by the library as the box is typed in. `revision` goes up when the
// page changed the library, so the answer is asked for again; `prefKey` remembers the last search;
// `options(query)` adds to what is asked (the drawer lists roots when nothing is typed).
export function usePromptSearch({ revision, prefKey, options = () => ({}) }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner.error(e);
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
  const fail = (e) => showBanner.error(e);
  const { query, facets, searches, asked, change, changed } = search;
  const saveSearch = (name) =>
    api.promptLibrary.saveSearch(name, query)
      .then((r) => { showBanner(`${r.replaced ? "replaced" : "saved"} the search “${r.search.name}”`); changed(); return true; })
      .catch(fail);
  const dropSearch = (saved) => api.promptLibrary.removeSearch(saved.id).then(changed).catch(fail);
  return html`<${QueryInput} label="search saved prompts" value=${query} onChange=${change} keys=${QUERY_KEYS}
      suggestions=${suggestionsOf(facets)} placeholder="search, or tag:idle project:fox-girl -tag:old" />
    <${SavedQueries} label="saved searches" kept=${searches} query=${query} onPick=${(saved) => change(saved.query)}
      onRemove=${dropSearch} onSave=${saveSearch} noun="saved search" name="search" saveLabel="+ save this search" />
    ${search.found && asked && html`<div class="hint" role="status">${search.found.total} match${search.found.total === 1 ? "" : "es"}</div>`}`;
}

// What the list says when the answer is empty, and its "show more".
export function SearchEmpty({ search }) {
  const { found, asked, query } = search;
  if (!found || found.total > 0) return null;
  return asked
    ? html`<${NoMatch} inline title=${`no saved prompt matches “${query.trim()}”`} onClear=${() => search.change("")}
        clear="clear the search">The search hides every saved prompt.<//>`
    : html`<${EmptyState} inline icon=${IconBookmark} title="nothing saved yet">Use the bookmark on a prompt, or <b>add all to saved prompts</b>
        on generate's prompts step, and it shows up here for the game.<//>`;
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
    api.promptLibrary.edit(entry.id, draft).then(() => { setDraft(null); onSaved(); }).catch((e) => showBanner.error(e));
  return html`<label class="field">
      <${TextArea} bare label="edit the saved prompt" rows=${rows} value=${draft} onInput=${(e) => setDraft(e.currentTarget.value)} /></label>
    ${chat && html`<section class="regen" aria-label="ask the writer">
      <div class="cap">ask the writer</div>
      <${PromptChat} prompt=${draft} useLabel="put in the text box" onUse=${setDraft} />
      <span class="hint">Changes only what you ask. Nothing is saved until you press save, and the old text is kept as a version.</span>
    </section>`}
    <div class="plib-meta"><span class="grow"></span>
      <button type="button" class="btn filled small" disabled=${draft.trim() === ""} onClick=${save}>save</button>
      <button type="button" class="btn text small" onClick=${() => setDraft(null)}>cancel</button></div>`;
}

// The texts a saved prompt has had, newest first, the one picked to compare (an older one, unless
// there is none), and restoring it; restoring keeps the text it replaces, so it can be undone.
export function usePromptVersions(entry, { deps = [], skip = false, onRestored }) {
  const showBanner = useBanner();
  const [picked, setPicked] = useState(null); // the id of the version being compared
  const [answer] = useAnswer(() => (skip ? null : api.promptLibrary.versions(entry.id)), [entry.id, skip, ...deps],
    { onError: (e) => showBanner.error(e) });
  const versions = answer && answer.versions;
  const now = versions && versions[0];
  const chosen = versions && (versions.find((v) => v.id === picked) || versions[1] || versions[0]);
  const restore = () =>
    api.promptLibrary.restore(entry.id, chosen.id)
      .then(() => { showBanner.done("restored that version"); setPicked(null); onRestored(); })
      .catch((e) => showBanner.error(e));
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

export { PromptDiff } from "./prompt_diff.js";
