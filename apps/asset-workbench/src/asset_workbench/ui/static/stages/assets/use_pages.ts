// The rows fitting a search in a sort order, a page at a time (as the library's were).

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import type { Toaster } from "../../ui/banner.js";
import { PAGE } from "./assets_model.js";
import type { Entry } from "./assets_model.js";
import { SEARCH_DELAY } from "../../lib/hooks.js";

// `next` says where the following page starts; null: there is none.
type Page = { key: string | null; entries: Entry[] | null; total: number; next: string | null; failed?: Error; problems?: Problem[] };
// What of a search could not be read, as the server says it.
export type Problem = Answer<"listAssets">["problems"][number];
type EntriesChange = Entry[] | null | ((now: Entry[]) => Entry[] | null);

export type Pages = {
  entries: Entry[] | null;
  total: number;
  hasMore: boolean;
  // Why the search shown could not be read, when nothing of it was.
  failed: Error | null;
  // What of the search read last could not be read.
  problems: Problem[];
  more: () => void;
  setEntries: (change: EntriesChange) => void;
  forget: (ids: Iterable<string>) => void;
  reload: () => void;
};

// The first page, asked again (after a pause while typing) as the search or the sort change, and
// as long as the page that was read when only the list moved. A search read already stays as it is
// when reading it again fails, and a toast says so.
function useFirstPage(q: string | null, sort: string, showBanner: Toaster, tick: number) {
  const key = `${sort}\n${q}`;
  const [page, setPage] = useState<Page>({ key: null, entries: null, total: 0, next: null });
  useEffect(() => {
    if (q === null) return undefined;
    let isCurrent = true;
    const isSame = page.key === key;
    const handleFailure = (error: Error) => {
      if (!isCurrent) return;
      if (isSame && !page.failed) showBanner.error(error);
      else setPage({ key, entries: [], total: 0, next: null, failed: error });
    };
    const run = () =>
      api.assets.read(q, { sort, many: isSame ? Math.max(PAGE, (page.entries || []).length) : PAGE })
        .then((d) => isCurrent && setPage({ key, entries: d.entries, total: d.total, next: d.next, problems: d.problems }))
        .catch(handleFailure);
    const timer = setTimeout(run, isSame || page.key === null ? 0 : SEARCH_DELAY);
    return () => { isCurrent = false; clearTimeout(timer); };
  }, [key, tick]);
  return { key, page, setPage };
}

const NO_PROBLEMS: Problem[] = [];

export function usePages(q: string | null, sort: string, showBanner: Toaster): Pages {
  const [tick, setTick] = useState(0);
  const { key, page, setPage } = useFirstPage(q, sort, showBanner, tick);
  const isAsking = useRef(false);
  const more = () => {
    if (isAsking.current || page.key !== key || !page.next) return;
    isAsking.current = true;
    api.assets.search(q, { sort, limit: PAGE, after: page.next })
      .then((d) => setPage((now) => {
        if (now.key !== key) return now;
        const held = new Set((now.entries || []).map((e) => e.id));
        return { ...now, entries: [...(now.entries || []), ...d.entries.filter((e) => !held.has(e.id))], total: d.total, next: d.next };
      }))
      .catch((e) => showBanner.error(e))
      .finally(() => { isAsking.current = false; });
  };
  const setEntries = (change: EntriesChange) =>
    setPage((now) => ({ ...now, entries: typeof change === "function" ? change(now.entries || []) : change }));
  // Rows that no longer fit the search (kept under to review, say) leave the loaded page, and the
  // total with them; the next page still starts where this one ended.
  const forget = (ids: Iterable<string>) => setPage((now) => {
    const gone = new Set(ids);
    const entries = (now.entries || []).filter((e) => !gone.has(e.id));
    return { ...now, entries, total: Math.max(0, now.total - ((now.entries || []).length - entries.length)) };
  });
  return {
    entries: page.key === null || page.key !== key && page.entries === null ? null : page.entries,
    total: page.total,
    hasMore: !!page.next,
    failed: page.failed ?? null,
    problems: page.problems ?? NO_PROBLEMS,
    more, setEntries, forget,
    reload: () => setTick((n) => n + 1),
  };
}
