// A search box whose `key:value` terms (`tag:idle`, `-tag:old`, `project:"fox girl"`) stand as
// chips, each with an x, ahead of the free words being typed. The text is the value: `onChange`
// gets the whole search string, chips and words, and the same string typed in by hand means
// the same. A term becomes a chip when it is finished (a space after it, Enter, or picked from
// the list); Backspace in an empty box turns the last chip back into text to edit. `keys` are
// the words that make a term a chip; `suggestions` are options ("tag:idle", with a `desc` such
// as a count) offered under the box as the last word is typed; a `partial` one ("tag:") is a key
// that goes into the box to be finished rather than a chip. A chip reads its key dim and its value
// bright, and a minus term (`-tag:old`) is drawn as one that takes away. Tab takes the offer lit.
// `unread` are the terms, as typed, that whoever searches could not read: once finished, each
// stands as an amber chip with a warning sign, whatever its key. `onTyping` hears the word being
// typed, which is not finished yet ("" once it is, or the box is left), so nothing is said of it.
// `valueText(key, value)` answers what a chip shows for a value that is an id.

import type { JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { TagChip } from "./chip.js";
import { IconWarn } from "./icons.js";
import { termsOf } from "../lib/query_text.js";
import { classes } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { hasLeft } from "../lib/pointer.js";
import { Options, activeOption, nextId, normalize, steppedRow, useAnchoredList, useScrollToHighlight } from "./anchored_list.js";
import type { OptionRow } from "./anchored_list.js";

const SHOWN_MAX = 8;

type Known = { keys: ReadonlyArray<string>; unread: ReadonlyArray<string> };

// The finished `key:value` terms of `text` (the chips), those that could not be read among them,
// and the rest, as words.
function splitQuery(text: string, { keys, unread }: Known): { chips: string[]; rest: string } {
  const terms = termsOf(text);
  const isChip = (one: (typeof terms)[number]) => (keys.includes(one.key) && one.value !== "") || unread.includes(one.raw);
  return { chips: terms.filter(isChip).map((one) => one.raw), rest: terms.filter((one) => !isChip(one)).map((one) => one.raw).join(" ") };
}

const flatten = (text: unknown): string => String(text ?? "").trim().split(/\s+/).join(" ");
const whole = (chips: string[], draft: string): string => flatten([...chips, draft].join(" "));

type ValueText = (key: string, value: string) => string;
type QueryChipProps = { chip: string; isUnread: boolean; valueText?: ValueText; onRemove: () => void };

// A chip's words: its key dim, its value bright (quotes dropped), and its x; a warning sign before
// one that could not be read.
function QueryChip({ chip, isUnread, valueText = (_key, value) => value, onRemove }: QueryChipProps): JSX.Element {
  const [one] = termsOf(chip);
  const shown = one.values.map((value) => valueText(one.key, value));
  const words = (
    <>
      {isUnread && <IconWarn size="sm" />}
      <span class="query-chip-key">{(one.minus ? "-" : "") + one.key}:</span>
      <span class="query-chip-value">{shown.join(shown.some((words) => words.includes(" ")) ? ", " : ",")}</span>
    </>
  );
  return (
    <TagChip tag={words} className={classes("query-chip", one.minus && "minus", isUnread && "unread")} removeLabel={t("remove {what}", { what: chip })}
      onRemove={(event) => { event.stopPropagation(); onRemove(); }} />
  );
}

// The chips and the words being typed, kept in step with `value`: a search set from outside (a
// saved one applied, the last one restored) replaces what is here.
function useQueryText(value: string, known: Known, onChange: (value: string) => void) {
  const [chips, setChips] = useState<string[]>(() => splitQuery(value, known).chips);
  const [draft, setDraft] = useState(() => splitQuery(value, known).rest);
  useEffect(() => {
    if (flatten(value) === whole(chips, draft)) return;
    const next = splitQuery(value, known);
    setChips(next.chips);
    setDraft(next.rest);
  }, [value]);
  const set = (nextChips: string[], nextDraft: string) => {
    setChips(nextChips);
    setDraft(nextDraft);
    onChange(whole(nextChips, nextDraft));
  };
  // Finished terms in `text` become chips; an open quote means the term is not finished.
  const settle = (text: string) => {
    if ((text.match(/"/g) || []).length % 2) return set(chips, text);
    const made = splitQuery(text, known);
    set([...chips, ...made.chips], made.rest ? made.rest + " " : "");
  };
  return { chips, draft, set, settle };
}

// The suggestions for the word being typed (all of them when asked for by an arrow key), not
// those already chips; a "-" typed first turns them into their negations ("-tag:idle").
function suggestionsFor(suggestions: ReadonlyArray<Choice> | undefined, chips: string[], needle: string, isAll: boolean): OptionRow[] {
  const sign = needle.startsWith("-") ? "-" : "";
  return normalize(suggestions)
    .map((row) => (sign ? { ...row, value: sign + row.value, label: sign + row.label } : row))
    .filter((row) => !chips.includes(row.value) && (isAll || (needle && row.value.toLowerCase().includes(needle))))
    .slice(0, SHOWN_MAX);
}

type QueryList = {
  shown: OptionRow[];
  isVisible: boolean;
  isOpen: boolean;
  hasSuggestions: boolean;
  highlight: number;
  setHighlight: (update: number | ((at: number) => number)) => void;
  openAll: () => void;
  setOpen: (isOpen: boolean) => void;
};

// The box's keys: arrows open the list and move through it, Tab and Enter take the lit offer (Enter
// else finishes the words), Esc closes, Backspace in an empty box edits the last chip again.
function queryKeyHandler(list: QueryList, text: ReturnType<typeof useQueryText>, pick: (row: OptionRow) => void) {
  const { shown, isVisible, highlight } = list;
  return (event: KeyboardEvent) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      if (!list.hasSuggestions) return;
      event.preventDefault();
      if (!isVisible) return list.openAll();
      list.setHighlight((at) => steppedRow(event.key, at, shown.length));
    } else if (event.key === "Tab" && isVisible && !event.shiftKey) {
      event.preventDefault();
      pick(shown[highlight >= 0 ? highlight : 0]);
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (isVisible && highlight >= 0 && shown[highlight]) pick(shown[highlight]);
      else if (text.draft.trim()) text.settle(text.draft + " ");
      list.setOpen(false);
    } else if (event.key === "Escape" && list.isOpen) {
      event.preventDefault();
      event.stopPropagation();
      list.setOpen(false);
    } else if (event.key === "Backspace" && text.draft === "" && text.chips.length > 0) {
      event.preventDefault();
      text.set(text.chips.slice(0, -1), text.chips[text.chips.length - 1]);
    }
  };
}

// What typing, a pick and a chip's x do to the text and the list.
function queryActions(text: ReturnType<typeof useQueryText>, fragment: string, list: { reset: (isOpen: boolean) => void }, inputRef: RefObject<HTMLInputElement | null>) {
  const focus = () => { if (inputRef.current) inputRef.current.focus(); };
  const pick = (row: OptionRow) => {
    const before = text.draft.slice(0, text.draft.length - fragment.length);
    if (row.partial) {
      text.set(text.chips, before + row.value);
      list.reset(true);
      focus();
      return;
    }
    text.set([...text.chips, row.value], before);
    list.reset(false);
  };
  const type = (typed: string) => {
    if (/\s$/.test(typed)) text.settle(typed); else text.set(text.chips, typed);
    list.reset(true);
  };
  const drop = (chip: string) => {
    text.set(text.chips.filter((kept) => kept !== chip), text.draft);
    focus();
  };
  return { pick, type, drop };
}

type QueryInputProps = {
  value: string;
  onChange: (value: string) => void;
  keys?: ReadonlyArray<string>;
  suggestions?: ReadonlyArray<Choice>;
  placeholder?: string;
  label?: string;
  unread?: ReadonlyArray<string>;
  onTyping?: (word: string) => void;
  valueText?: ValueText;
};

const NONE: ReadonlyArray<string> = [];

export function QueryInput({ value, onChange, keys = NONE, suggestions, placeholder, label, unread = NONE, onTyping, valueText }: QueryInputProps): JSX.Element {
  const text = useQueryText(value, { keys, unread }, onChange);
  const [isFocused, setFocused] = useState(false);
  const [isOpen, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(-1);
  const [isAll, setAll] = useState(false);
  const [id] = useState(() => nextId("dd-list"));
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const fragment = /(\S*)$/.exec(text.draft)?.[1] ?? "";
  const needle = fragment.toLowerCase();
  const typing = isFocused ? fragment : "";
  useEffect(() => { if (onTyping) onTyping(typing); }, [typing]);
  // Told of only after it was finished: the word becomes its chip now.
  useEffect(() => { if (!typing && termsOf(text.draft).some((one) => unread.includes(one.raw))) text.settle(text.draft); }, [typing, unread.join(" ")]);
  const shown = suggestionsFor(suggestions, text.chips, needle, isAll);
  const isVisible = isOpen && shown.length > 0;
  useScrollToHighlight(listRef, isVisible, highlight);
  const style = useAnchoredList(boxRef, listRef, isVisible);
  const reset = (isOpenNext: boolean) => { setAll(false); setHighlight(-1); setOpen(isOpenNext); };
  const actions = queryActions(text, fragment, { reset }, inputRef);
  const list: QueryList = {
    shown, isVisible, isOpen, highlight, setHighlight, setOpen, hasSuggestions: !!suggestions && suggestions.length > 0,
    openAll: () => { setAll(true); setOpen(true); setHighlight(-1); },
  };
  return (
    <div class="dd query" ref={wrapRef}
      onFocusOut={(event) => { if (hasLeft(event, wrapRef.current)) { setOpen(false); setAll(false); setFocused(false); } }} onFocusIn={() => setFocused(true)}>
      <div class={"dd-box combo query-box" + (isVisible ? " open" : "")} ref={boxRef} onClick={() => inputRef.current && inputRef.current.focus()}>
        {text.chips.map((chip) => <QueryChip key={chip} chip={chip} isUnread={unread.includes(chip)} valueText={valueText} onRemove={() => actions.drop(chip)} />)}
        <input type="text" class="dd-input" ref={inputRef} value={text.draft}
          placeholder={text.chips.length ? "" : placeholder} role="combobox" aria-expanded={isVisible}
          aria-controls={id} aria-activedescendant={activeOption(id, isVisible, highlight, shown.length)} aria-label={label} autocomplete="off" spellcheck={false}
          onInput={(event) => actions.type(event.currentTarget.value)} onKeyDown={queryKeyHandler(list, text, actions.pick)} />
      </div>
      {isVisible && (
        <Options listRef={listRef} id={id} style={style} rows={shown} hi={highlight}
          onPick={actions.pick} onHover={setHighlight} hit={needle} isOn={() => false} />
      )}
    </div>
  );
}
