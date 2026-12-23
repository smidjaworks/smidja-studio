// Searching the guide (design canvas 2026-11-17, T1): a field under the guide drawer's head and
// in the guide place's head. What is typed is looked for in every section of the guide
// (lib/guide_search.ts) as it is typed, and the hits drop down as the lists' list (`.dd-list`,
// ui/anchored_list.tsx's Options): each the section's heading, its page at the right and the
// words around the match under it, headed by how many were found. ↑↓ move, Enter opens the one
// lit, a click opens one, Escape closes the list (and a second Escape is the drawer's).

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { t, tn } from "../lib/i18n.js";
import type { GuidePlace } from "../lib/guide_link.js";
import { placeOfEntry, searchGuide, useGuideEntries } from "../lib/guide_search.js";
import type { GuideHit } from "../lib/guide_search.js";
import { hasLeft } from "../lib/pointer.js";
import { Options, activeOption, nextId, useAnchoredList, useScrollToHighlight } from "../ui/anchored_list.js";
import type { OptionRow } from "../ui/anchored_list.js";
import { queryWords } from "../lib/format.js";
import { IconSearch } from "../ui/icons.js";

// `text` with the first place `word` is found in it marked.
function marked(text: string, word: string): ComponentChildren {
  const at = word ? text.toLowerCase().indexOf(word) : -1;
  if (at < 0) return text;
  return <>{text.slice(0, at)}<b>{text.slice(at, at + word.length)}</b>{text.slice(at + word.length)}</>;
}

// The hits as the list draws them, under a head that says how many there are.
function hitRows(hits: ReadonlyArray<GuideHit>, query: string): OptionRow[] {
  const group = tn(hits.length, "{n} place says “{query}”", "{n} places say “{query}”", { query: query.trim() });
  const words = queryWords(query);
  return hits.map((hit, at) => ({
    value: String(at), label: hit.entry.title, desc: hit.entry.page_title, group,
    detail: marked(hit.snippet, words.find((word) => hit.snippet.toLowerCase().includes(word)) ?? ""),
  }));
}

type HitList = { isOpen: boolean; hi: number; setOpen: (isOpen: boolean) => void; setHi: (at: number) => void };

// The field's keys: arrows move the light (and open the list), Enter opens the hit lit, Escape
// closes the list, and goes on to whatever holds the field when the list was closed already.
function searchKeys(list: HitList, count: number, open: (at: number) => void) {
  return (event: KeyboardEvent) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      list.setOpen(true);
      if (count) list.setHi((list.hi + (event.key === "ArrowDown" ? 1 : -1) + count) % count);
    } else if (event.key === "Enter" && count) {
      event.preventDefault();
      open(list.hi);
    } else if (event.key === "Escape" && list.isOpen) {
      event.preventDefault();
      event.stopPropagation();
      list.setOpen(false);
    }
  };
}

type HitsProps = { listRef: RefObject<HTMLDivElement | null>; boxRef: RefObject<HTMLDivElement | null>; id: string;
  rows: OptionRow[]; list: HitList; query: string; isFailed: boolean; onOpen: (at: number) => void };

// `isFailed`: the guide's index could not be read, so nothing was searched.
function Hits({ listRef, boxRef, id, rows, list, query, isFailed, onOpen }: HitsProps): JSX.Element {
  const style = useAnchoredList(boxRef, listRef, true);
  useScrollToHighlight(listRef, true, list.hi);
  return (
    <Options listRef={listRef} id={id} style={style} rows={rows} hi={list.hi} hit={queryWords(query)[0] ?? ""}
      isOn={() => false} onHover={list.setHi} onPick={(row) => onOpen(Number(row.value))}
      empty={isFailed ? t("the guide could not be read") : t("nothing in the guide says “{query}”", { query: query.trim() })} />
  );
}

function useHitList(): HitList {
  const [isOpen, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  return { isOpen, hi, setOpen, setHi };
}

export function GuideSearch({ onPick }: { onPick: (place: GuidePlace) => void }): JSX.Element {
  const { value: entries, isFailed } = useGuideEntries();
  const [query, setQuery] = useState("");
  const list = useHitList();
  const [id] = useState(() => nextId("guide-hits"));
  const boxRef = useRef<HTMLDivElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const hits = searchGuide(entries, query);
  const isShown = list.isOpen && query.trim() !== "";
  const open = (at: number) => { if (hits[at]) { list.setOpen(false); onPick(placeOfEntry(hits[at].entry)); } };
  const handleInput = (event: Event) => { setQuery((event.currentTarget as HTMLInputElement).value); list.setHi(0); list.setOpen(true); };
  return (
    <div class="dd guide-search" onFocusOut={(event) => { if (hasLeft(event, boxRef.current?.parentElement)) list.setOpen(false); }}>
      <div class={"dd-box combo" + (isShown ? " open" : "")} ref={boxRef}>
        <IconSearch size="sm" />
        <input type="text" class="dd-input" value={query} placeholder={t("search the guide")} aria-label={t("search the guide")}
          role="combobox" aria-expanded={isShown} aria-controls={id} aria-autocomplete="list"
          aria-activedescendant={activeOption(id, isShown, list.hi, hits.length)} onInput={handleInput} onFocus={() => list.setOpen(true)}
          onKeyDown={searchKeys(list, hits.length, open)} />
      </div>
      {isShown && <Hits listRef={listRef} boxRef={boxRef} id={id} rows={hitRows(hits, query)} list={list} query={query} isFailed={isFailed} onOpen={open} />}
    </div>
  );
}
