// Free text with suggestions: ComboBox (bare) and Combo (in a .knob row with its caption).
// Imported through ui/select.js.

import type { JSX, TargetedEvent } from "preact";
import { useRef, useState } from "../vendor/hooks.module.js";
import { IconChevronDown } from "./icons.js";
import { t } from "../lib/i18n.js";
import { Options, activeOption, changed, labelText, nextId, normalize, steppedRow, useAnchoredList, useScrollToHighlight } from "./anchored_list.js";
import type { OptionRow } from "./anchored_list.js";
import { IconButton } from "./icon_button.js";
import { classes } from "../lib/format.js";
import { hasLeft } from "../lib/pointer.js";

// The suggestions' open state, highlight (-1 for none) and whether they list everything: opened
// by the chevron (or an arrow key) they do, and typing narrows them.
function useSuggestions() {
  const [isOpen, setOpen] = useState(false);
  const [highlight, setHighlight] = useState(-1);
  const [isAll, setAll] = useState(false);
  const openAll = (isOpenNext: boolean) => {
    setAll(true);
    setHighlight(-1);
    setOpen(isOpenNext);
  };
  const close = () => {
    setOpen(false);
    setAll(false);
  };
  return { isOpen, setOpen, highlight, setHighlight, isAll, setAll, openAll, close };
}

type Suggestions = ReturnType<typeof useSuggestions>;

// The field's keys: arrows open the list and move the highlight, Enter takes the highlighted
// suggestion (else closes), Esc closes.
function comboKeyHandler(list: Suggestions, shown: OptionRow[], pick: (row: OptionRow) => void) {
  return (event: KeyboardEvent) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!list.isOpen) return list.openAll(true);
      if (shown.length) list.setHighlight((at) => steppedRow(event.key, at, shown.length));
    } else if (event.key === "Enter") {
      if (list.isOpen && list.highlight >= 0 && shown[list.highlight]) { event.preventDefault(); pick(shown[list.highlight]); }
      else list.setOpen(false);
    } else if (event.key === "Escape" && list.isOpen) {
      event.preventDefault();
      event.stopPropagation();
      list.setOpen(false);
    }
  };
}

type ComboBoxProps = {
  value: string;
  options: ReadonlyArray<Choice>;
  onInput: InputHandler;
  // A suggestion was taken, after `onInput` had it: for a field kept as it is picked.
  onPick?: (value: string) => void;
  placeholder?: string;
  label?: string;
};

// A text field with a list of suggestions. What is typed is the value, so a name
// that isn't on the list is accepted as it stands and tagged "custom".
export function ComboBox({ value, options, onInput, onPick, placeholder, label }: ComboBoxProps): JSX.Element {
  const rows = normalize(options);
  const text = String(value ?? "");
  const list = useSuggestions();
  const [id] = useState(() => nextId("dd-list"));
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  useScrollToHighlight(listRef, list.isOpen, list.highlight);
  const style = useAnchoredList(boxRef, listRef, list.isOpen);
  const needle = list.isAll ? "" : text.trim().toLowerCase();
  const shown = needle ? rows.filter((row) => labelText(row).includes(needle)) : rows;
  const isKnown = rows.some((row) => row.value === text);
  const pick = (row: OptionRow) => { onInput(changed(row.value)); onPick?.(row.value); list.close(); };
  const handleInput = (event: TargetedEvent<HTMLInputElement>) => {
    onInput(changed(event.currentTarget.value));
    list.setAll(false);
    list.setHighlight(-1);
    list.setOpen(rows.length > 0);
  };
  return (
    <div class="dd" ref={wrapRef}
      onFocusOut={(event) => { if (hasLeft(event, wrapRef.current)) list.close(); }}>
      <div class={"dd-box combo" + (list.isOpen ? " open" : "")} ref={boxRef}>
        <input type="text" class="dd-input" value={text} placeholder={placeholder}
          role="combobox" aria-expanded={list.isOpen} aria-controls={id} aria-label={label}
          aria-activedescendant={activeOption(id, list.isOpen, list.highlight, shown.length)}
          onInput={handleInput} onKeyDown={comboKeyHandler(list, shown, pick)} />
        {text && !isKnown && !list.isOpen && rows.length > 0 && <span class="dd-tag">{t("custom")}</span>}
        {rows.length > 0 && (
          <IconButton icon={IconChevronDown} look={classes("dd-chev split", list.isOpen && "up")} tabindex={-1}
            label={t("show options")} onMouseDown={(event) => { event.preventDefault(); list.openAll(!list.isOpen); }} />
        )}
      </div>
      {list.isOpen && shown.length > 0 && (
        <Options listRef={listRef} id={id} style={style} rows={shown} hi={list.highlight} onPick={pick} onHover={list.setHighlight}
          hit={needle} isOn={(row) => row.value === text} />
      )}
    </div>
  );
}

type ComboProps = {
  label: Children;
  title?: string;
  value: string;
  options: ReadonlyArray<Choice>;
  onInput: InputHandler;
  placeholder?: string;
};

export function Combo({ label, title, value, options, onInput, placeholder }: ComboProps): JSX.Element {
  return (
    <div class="knob" title={title}>
      <span class="knob-label">{label}</span>
      <ComboBox value={value} options={options} onInput={onInput}
        placeholder={placeholder} label={label as string} />
    </div>
  );
}
