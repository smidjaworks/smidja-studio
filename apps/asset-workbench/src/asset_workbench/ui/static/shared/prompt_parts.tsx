// The pieces every view of the prompt library is made of: the search with its saved searches, the
// text edited in place, and a prompt's versions with what changed. The drawer on the prompts step
// (prompt_panes.tsx) and the prompts place (panels/prompts_browser.tsx) both build from these.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { unreadOf, useAnswer, SEARCH_DELAY } from "../lib/hooks.js";
import { usePref } from "../lib/prefs.js";
import { useBanner } from "../ui/banner.js";
import { useAction } from "../ui/action.js";
import { QueryInput } from "../ui/query_input.js";
import { PromptChat } from "./prompt_chat.js";
import { dayText } from "../lib/format.js";
import { SavedQueries, suggestionsOf } from "./saved_queries.js";
import type { KeptQuery } from "./saved_queries.js";
import { CouldNotLoad, EmptyState, NoMatch } from "../ui/empty.js";
import { IconBookmark } from "../ui/icons.js";
import { TextArea } from "../ui/fields.js";
import { t, tn, tx } from "../lib/i18n.js";

const PAGE = 100; // how many saved prompts show before "show more"
const QUERY_KEYS = ["tag", "project", "label", "is", "has"];

// The day a prompt was saved, "Oct 23".
export const savedOn = (iso: string): string => dayText(iso);

export type LibraryPrompt = Schema<"LibraryPrompts">["entries"][number];
type Facets = Answer<"libraryFacets">;
type SearchOptions = { limit?: number; offset?: number; parent?: string | null; roots?: boolean };

type UsePromptSearchOptions = { revision: unknown; prefKey: string; options?: (query: string) => SearchOptions };

// The saved prompts, searched by the library as the box is typed in. `revision` goes up when the
// page changed the library, so the answer is asked for again; `prefKey` remembers the last search;
// `options(query)` adds to what is asked (the drawer lists roots when nothing is typed).
export function usePromptSearch({ revision, prefKey, options = () => ({}) }: UsePromptSearchOptions) {
  const showBanner = useBanner();
  const fail = (error: Error) => showBanner.error(error);
  const [query, setQuery] = usePref(prefKey, "", { scope: "global" });
  const [limit, setLimit] = useState(PAGE);
  const [tick, setTick] = useState(0); // up when the view changed the library itself
  // What the box can suggest, and the searches kept: asked for again whenever the library changed.
  const [facets] = useAnswer<Facets>(() => api.promptLibrary.facets(), [revision, tick], { onError: fail, initial: { tags: [], projects: [] } });
  const [kept] = useAnswer(() => api.promptLibrary.searches(), [revision, tick], { onError: fail });
  const searches = kept ? kept.searches : [];
  // The answer ({ entries, total }), after a pause in typing.
  const read = useAnswer(() => api.promptLibrary.search(query, { limit, ...options(query) }), [query, limit, revision, tick],
    { delay: SEARCH_DELAY, onErrorShown: fail });
  const found = read.answer;

  return {
    query,
    found,
    unread: found ? undefined : unreadOf(read),
    facets,
    searches,
    tick,
    entries: found ? found.entries : [],
    asked: query.trim() !== "",
    changed: () => setTick((count) => count + 1),
    change: (text: string) => { setQuery(text); setLimit(PAGE); },
    more: () => setLimit((count) => count + PAGE),
  };
}

export type PromptSearchState = ReturnType<typeof usePromptSearch>;

type SearchProps = { search: PromptSearchState };

// The search box and the row of saved searches under it, with naming the one typed.
export function PromptSearch({ search }: SearchProps): JSX.Element {
  const showBanner = useBanner();
  const fail = (error: Error) => showBanner.error(error);
  const { query, facets, searches, asked, change, changed } = search;
  const saveSearch = (name: string) =>
    api.promptLibrary.saveSearch(name, query)
      .then((answer) => { showBanner(answer.replaced ? t("replaced the search “{name}”", { name: answer.search.name }) : t("saved the search “{name}”", { name: answer.search.name })); changed(); return true; })
      .catch(fail);
  const dropSearch = (saved: KeptQuery) => api.promptLibrary.removeSearch(saved.id).then(changed).catch(fail);
  return <><QueryInput label={t("search saved prompts")} value={query} onChange={change} keys={QUERY_KEYS}
      suggestions={suggestionsOf(facets ?? {})} placeholder={t("search, or tag:idle project:fox-girl -tag:old")} />
    <SavedQueries label={t("saved searches")} kept={searches} query={query} onPick={(saved) => change(saved.query)}
      onRemove={dropSearch} onSave={saveSearch} noun={t("saved search")} name={t("search")} saveLabel={t("+ save this search")} />
    {search.found && asked && <div class="hint" role="status">{tn(search.found.total, "{n} match", "{n} matches")}</div>}</>;
}

// What the list says when the answer is empty or could not be read, and its "show more".
export function SearchEmpty({ search }: SearchProps): JSX.Element | null {
  const { found, unread, asked, query } = search;
  if (unread) return <CouldNotLoad inline title={t("the saved prompts could not be read")} error={unread.error} onRetry={unread.retry} />;
  if (!found || found.total > 0) return null;
  return asked
    ? <NoMatch inline title={t("no saved prompt matches “{query}”", { query: query.trim() })} onClear={() => search.change("")}
        clear={t("clear the search")}>{t("The search hides every saved prompt.")}</NoMatch>
    : <EmptyState inline icon={IconBookmark} title={t("nothing saved yet")}>{tx("Use the bookmark on a prompt, or {add} on generate's prompts step, and it shows up here for the game.",
        { add: <b>{t("add all to saved prompts")}</b> })}</EmptyState>;
}

export function ShowMore({ search }: SearchProps): JSX.Element | null {
  const { found } = search;
  return found && found.entries.length < found.total
    ? <button type="button" class="btn tonal small" onClick={search.more}>{t("show more ({n} left)", { n: found.total - found.entries.length })}</button>
    : null;
}

// A saved prompt's text, or the box it is edited in (`draft` not null). Saving keeps the old text as a version.
// With `chat`, the writer can be asked to change the box's text (shared/prompt_chat.tsx).
type PromptTextProps = {
  entry: { id: string; prompt: string };
  draft: string | null;
  setDraft: (draft: string | null) => void;
  onSaved: () => void;
  className?: string;
  rows?: number | string;
  chat?: boolean;
};

export function PromptText({ entry, draft, setDraft, onSaved, className = "plib-text", rows, chat = false }: PromptTextProps): JSX.Element {
  const showBanner = useBanner();
  if (draft === null) return <div class={className}>{entry.prompt}</div>;
  const save = () =>
    api.promptLibrary.edit(entry.id, draft).then(() => { setDraft(null); onSaved(); }).catch((error) => showBanner.error(error));
  return <><label class="field">
      <TextArea bare label={t("edit the saved prompt")} rows={rows} value={draft} onInput={(event) => setDraft(event.currentTarget.value)} /></label>
    {chat && <section class="regen" aria-label={t("ask the writer")}>
      <div class="cap">{t("ask the writer")}</div>
      <PromptChat prompt={draft} useLabel={t("put in the text box")} onUse={setDraft} />
      <span class="hint">{t("Changes only what you ask. Nothing is saved until you press save, and the old text is kept as a version.")}</span>
    </section>}
    <div class="plib-meta row gap-6"><span class="grow"></span>
      <button type="button" class="btn filled small" disabled={draft.trim() === ""} onClick={save}>{t("save")}</button>
      <button type="button" class="btn text small" onClick={() => setDraft(null)}>{t("cancel")}</button></div></>;
}

// The texts a saved prompt has had, newest first, the one picked to compare (an older one, unless
// there is none), and restoring it; restoring keeps the text it replaces, so it can be undone.
// A failed read or restore is a toast, or, `inline` (a dialog), `unread` and `problem` to say there.
type UsePromptVersionsOptions = { deps?: ReadonlyArray<unknown>; skip?: boolean; inline?: boolean; onRestored: () => void };

export function usePromptVersions(entry: { id: string }, { deps = [], skip = false, inline = false, onRestored }: UsePromptVersionsOptions) {
  const showBanner = useBanner();
  const { busy, problem, run } = useAction({ inline });
  const [picked, setPicked] = useState<string | null>(null); // the id of the version being compared
  const asked = useAnswer(() => (skip ? null : api.promptLibrary.versions(entry.id)), [entry.id, skip, ...deps],
    { onError: inline ? null : (error) => showBanner.error(error) });
  const versions = asked.answer && asked.answer.versions;
  const now = versions && versions[0];
  const chosen = versions && (versions.find((version) => version.id === picked) || versions[1] || versions[0]);
  const restore = () => {
    if (!chosen) return;
    void run(() => api.promptLibrary.restore(entry.id, chosen.id),
      { say: t("restored that version"), onDone: () => { setPicked(null); onRestored(); } });
  };
  return { versions, now, chosen, pick: setPicked, restore, busy, problem, unread: versions ? null : asked.error, reread: asked.reload };
}

export type PromptVersions = ReturnType<typeof usePromptVersions>;
type PromptVersion = Schema<"PromptVersions">["versions"][number];

type VersionWordsProps = { version: PromptVersion; number: number };

// "now", or "v3" with its note and when it was replaced.
function VersionWords({ version, number }: VersionWordsProps): JSX.Element {
  return <><b>{version.current ? t("now") : `v${number}`}</b>
    <span class="hint">{version.current ? t("current") : (version.note ? version.note + " · " : "") + t("replaced {when}", { when: savedOn(version.created) })}</span></>;
}

type VersionListProps = { versionPick: PromptVersions; line?: boolean };

// The versions as a list to pick from: "now", then v3, v2 ... with when each was replaced.
// `line` draws them on a timeline with a dot (the prompts place); without it, as a column of rows.
export function VersionList({ versionPick, line = false }: VersionListProps): JSX.Element {
  const { versions, chosen, pick } = versionPick;
  const all = versions || [];
  return <ol class={line ? "pline" : "plib-timeline"} aria-label={t("versions, newest first")}>
    {all.map((version, i) => {
      const words = <VersionWords version={version} number={all.length - i} />;
      return <li key={version.id}>
        <button type="button" class={(line ? "pline-row" : "plib-pick") + (version === chosen ? " on" : "")}
          aria-pressed={version === chosen} onClick={() => pick(version.id)}>
          {line ? <><span class="pline-dot"></span><span>{words}</span></> : words}
        </button></li>;
    })}
  </ol>;
}

export { PromptDiff } from "./prompt_diff.js";
