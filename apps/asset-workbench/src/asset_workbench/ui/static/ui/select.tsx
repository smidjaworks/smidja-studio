// One value from a list: SelectBox (bare) and Select (in a .knob row with its caption), and free
// text with suggestions: ComboBox and Combo (ui/select_combo.tsx, imported through here). Placed
// and keyed as anchored_list.tsx says.

import type { ComponentChildren, JSX, RefObject } from "preact";
import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { toggledIn } from "../lib/collections.js";
import { classes } from "../lib/format.js";
import { IconChevronDown } from "./icons.js";
import { t, tx } from "../lib/i18n.js";
import { hasLeft } from "../lib/pointer.js";
import {
  LIST_MAX, OptionDot, OptionThumb, Options, SEARCH_AFTER, activeOption, changed, labelText, matches, nextId, normalize, steppedRow, useAnchoredList, useScrollToHighlight,
} from "./anchored_list.js";
import type { OptionRow } from "./anchored_list.js";

export { ComboBox, Combo } from "./select_combo.js";

// The values chosen and whether a row is one of them, for one value or (`multiple`) several.
function chosenValues(value: unknown, multiple: boolean) {
  const values: string[] = multiple ? (Array.isArray(value) ? value : []).map(String) : [];
  const isOn = (row: OptionRow) =>
    multiple ? (row.value === "" ? values.length === 0 : values.includes(row.value)) : row.value === String(value);
  return { values, isOn };
}

// What the closed box reads: the value's label, or with `multiple` the one chosen, or the first
// and how many more.
function boxText(rows: OptionRow[], value: unknown, values: string[], multiple: boolean, placeholder: string): ComponentChildren {
  if (!multiple) {
    const current = rows.find((row) => row.value === String(value));
    if (!current) return String(value ?? "") || placeholder;
    if (!current.thumb && !current.dot) return current.label;
    return <>{current.thumb && <OptionThumb src={current.thumb} />}{current.dot && <OptionDot tone={current.dot} />}
      <span class="dd-value-text">{current.label}</span></>;
  }
  const chosen = rows.filter((row) => row.value !== "" && values.includes(row.value));
  if (chosen.length === 0) return placeholder;
  return chosen.length === 1 ? chosen[0].label : tx("{first} +{n}", { first: chosen[0].label, n: chosen.length - 1 });
}

// Typing jumps to the next row starting with what was typed, like a native select: keys typed
// this soon after each other add up.
const TYPED_TOGETHER_MS = 700;
function useTypeAhead(rows: OptionRow[], onFound: (row: OptionRow) => void) {
  const typed = useRef({ text: "", at: 0 });
  return (key: string) => {
    const now = Date.now();
    const sofar = typed.current;
    sofar.text = now - sofar.at < TYPED_TOGETHER_MS ? sofar.text + key.toLowerCase() : key.toLowerCase();
    sofar.at = now;
    const found = rows.find((row) => labelText(row).startsWith(sofar.text));
    if (found) onFound(found);
  };
}

type SelectState = {
  rows: OptionRow[];
  shown: OptionRow[];
  isOpen: boolean;
  highlight: number;
  setHighlight: (update: number | ((at: number) => number)) => void;
  hasSearch: boolean;
  multiple: boolean;
  show: (start?: string) => void;
  close: (refocus: boolean) => void;
  pick: (row: OptionRow) => void;
  typeAhead: (key: string) => void;
};

// The select's keys: arrows open it and move the highlight, Enter (space without a search) picks,
// Esc and Tab close, shift+Delete removes the lit row when it can be removed (its × is the
// pointer's), and a letter on a closed box searches, or jumps to a row.
function selectKeyHandler(select: SelectState, isDisabled: boolean) {
  const { shown, isOpen, highlight, hasSearch } = select;
  return (event: KeyboardEvent) => {
    if (isDisabled) return;
    const key = event.key;
    if (key === "ArrowDown" || key === "ArrowUp") {
      event.preventDefault();
      if (!isOpen) return select.show();
      if (shown.length) select.setHighlight((at) => steppedRow(key, at, shown.length));
    } else if ((key === "Home" || key === "End") && isOpen && !hasSearch) {
      event.preventDefault();
      select.setHighlight(key === "Home" ? 0 : shown.length - 1);
    } else if (isOpen && (key === "Enter" || (key === " " && !hasSearch))) {
      event.preventDefault();
      if (shown[highlight]) select.pick(shown[highlight]);
    } else if (key === "Delete" && event.shiftKey && isOpen && shown[highlight]?.remove) {
      event.preventDefault();
      shown[highlight].remove?.onRemove();
    } else if (key === "Escape" && isOpen) {
      event.preventDefault();
      event.stopPropagation(); // a dialog under it closes on Escape too
      select.close(true);
    } else if (key === "Tab" && isOpen) {
      select.close(false);
    } else if (!isOpen && key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey && key !== " ") {
      if (hasSearch) { event.preventDefault(); return select.show(key); }
      if (!select.multiple) select.typeAhead(key); // typing never ticks a row by itself
    }
  };
}

type SelectBoxCommon = {
  value: unknown;
  options: ReadonlyArray<Choice>;
  label?: string;
  disabled?: boolean;
  searchable?: boolean;
  variant?: "box" | "chip";
  placeholder?: string;
  className?: string;
  size?: "sm" | "md";
};
// One value answers `onChange` as an input would; several (`multiple`) answer `onPick` the values.
type SelectBoxProps = SelectBoxCommon & (
  | { multiple?: false; onChange: InputHandler }
  | { multiple: true; onPick: (values: string[]) => void });

// The open state, the search and the highlight of a SelectBox, and what a pick does.
function useSelectBox(props: SelectBoxProps, boxRef: RefObject<HTMLElement | null>) {
  const { value, options, searchable, multiple = false } = props;
  const rows = normalize(options);
  const [isOpen, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(0);
  const [query, setQuery] = useState("");
  const hasSearch = searchable ?? rows.length > SEARCH_AFTER;
  const needle = query.trim().toLowerCase();
  const shown = hasSearch ? rows.filter((row) => matches(row, needle)) : rows;
  const { values, isOn } = chosenValues(value, multiple);
  const show = (start = "") => {
    setQuery(start);
    const from = start ? rows.filter((row) => matches(row, start.toLowerCase())) : rows;
    setHighlight(Math.max(0, start ? 0 : from.findIndex(isOn)));
    setOpen(true);
  };
  const close = (refocus: boolean) => {
    setOpen(false);
    setQuery("");
    if (refocus && boxRef.current) boxRef.current.focus();
  };
  const pick = (row: OptionRow) => {
    if (!props.multiple) { props.onChange(changed(row.value)); close(true); return; }
    // Several values: a row ticks or unticks, the "" row clears; the list stays open for more.
    props.onPick(row.value === "" ? [] : toggledIn(values, row.value));
  };
  // Typing picks only in a box of one (the keys never call it for several).
  const typeAhead = useTypeAhead(rows, (row) => { if (!props.multiple) props.onChange(changed(row.value)); });
  const state: SelectState = { rows, shown, isOpen, highlight, setHighlight, hasSearch, multiple, show, close, pick, typeAhead };
  return { ...state, query, setQuery, needle, values, isOn };
}

// The bare select, for forms that lay out their own label (the settings dialog). An option
// may carry a second line (`detail`), words it is found by (`search`), a `group` it is headed
// under (rows of a group follow each other) and `action` for a last row that does rather than chooses. A long list opens
// with a search field (`searchable` forces it either way). `variant="chip"` draws the box as
// a filter-bar chip, lit when a value other than "" is chosen; `placeholder` names "".
// `multiple` takes an array of values and answers `onPick` the new one: a pick ticks or unticks its row and the list
// stays open, the row whose value is "" (when there is one) clears them all, and the box reads
// the one chosen, or the first and how many more. An option's `thumb` (a picture's address) is drawn
// small before its label, in the list and in the closed box (a frame set's version); its `icon` (a
// pipeline's kind) is a mark before its label in the list; its `dot` (a ComfyUI host's, whether it
// answers) stands before the label in both. A chip's list is no wider than LIST_MAX:
// a long label is cut with …, its `desc` (a count) stays on the line. `size` is the box's height on
// the control scale: md (the default) beside buttons and fields, sm in a dense bar or row.
export function SelectBox(props: SelectBoxProps): JSX.Element {
  const { value, label, disabled, variant = "box", placeholder = "", className = "", multiple = false, size = "md" } = props;
  const [id] = useState(() => nextId("dd-list"));
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const boxRef = useRef<HTMLButtonElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const searchRef = useRef<HTMLInputElement | null>(null);
  const select = useSelectBox(props, boxRef);
  const { isOpen, rows, values } = select;
  useScrollToHighlight(listRef, isOpen, select.highlight);
  const isChip = variant === "chip";
  const style = useAnchoredList(boxRef, listRef, isOpen, isChip ? LIST_MAX : undefined);
  useEffect(() => { if (isOpen && select.hasSearch && searchRef.current) searchRef.current.focus(); }, [isOpen]);
  const isLit = multiple ? values.length > 0 : !!value;
  const lit = activeOption(id, isOpen, select.highlight, select.shown.length);
  const search = select.hasSearch && (
    <input ref={searchRef} type="text" class="dd-search" value={select.query}
      placeholder={t("search")} aria-label={t("search {what}", { what: label || t("options") })} aria-controls={id}
      aria-activedescendant={lit}
      onInput={(event) => { select.setQuery(event.currentTarget.value); select.setHighlight(0); }} />
  );
  // Focus leaving the whole control (a click elsewhere, Tab) closes the list; the list itself
  // takes focus when its scrollbar is used, so that does not.
  const handleFocusOut = (event: FocusEvent) => {
    if (isOpen && hasLeft(event, wrapRef.current)) select.close(false);
  };
  return (
    <div class={classes("dd", isChip && "dd-chip", className)} ref={wrapRef}
      onKeyDown={selectKeyHandler(select, !!disabled)} onFocusOut={handleFocusOut}>
      <button type="button" ref={boxRef} disabled={disabled} role="combobox"
        class={isChip ? "fchip dd-chipbox" + (isLit ? " on" : "") + (isOpen ? " open" : "") : "dd-box" + (size === "sm" ? " small" : "") + (isOpen ? " open" : "")}
        aria-haspopup="listbox" aria-expanded={isOpen} aria-controls={id} aria-activedescendant={lit} aria-label={label} data-value={multiple ? values.join(",") : String(value ?? "")}
        onClick={() => (isOpen ? select.close(false) : select.show())}>
        <span class="dd-value">{boxText(rows, value, values, multiple, placeholder)}</span>
        <span class={"dd-chev" + (isOpen ? " up" : "")}><IconChevronDown size={isChip ? "sm" : "md"} /></span>
      </button>
      {isOpen && rows.length > 0 && (
        <Options listRef={listRef} id={id} style={style} rows={select.shown} hi={select.highlight} onPick={select.pick} onHover={select.setHighlight}
          hit={select.needle} search={search} empty={t("nothing matches “{query}”", { query: select.query.trim() })}
          isOn={select.isOn} multiple={multiple} />
      )}
    </div>
  );
}

// `help` (a HelpTip) stands after the caption.
type SelectProps = {
  label: Children;
  title?: string;
  value: unknown;
  options: ReadonlyArray<Choice>;
  onChange: InputHandler;
  disabled?: boolean;
  searchable?: boolean;
  help?: Children;
};

export function Select({ label, title, value, options, onChange, disabled, searchable, help }: SelectProps): JSX.Element {
  return (
    <div class="knob" title={title}>
      <span class="knob-label">{label}{help}</span>
      <SelectBox value={value} options={options} onChange={onChange}
        label={label as string} disabled={disabled} searchable={searchable} />
    </div>
  );
}
