// @ts-check
"use strict";

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { IconX } from "./icons.js";
import { t } from "../lib/i18n.js";
import { Options, nextId, normalize, useAnchoredList, useScrollToHighlight } from "./anchored_list.js";

// A search box whose `key:value` terms (`tag:idle`, `-tag:old`, `project:"fox girl"`) stand as
// chips, each with an x, ahead of the free words being typed. The text is the value: `onChange`
// gets the whole search string, chips and words, and the same string typed in by hand means
// the same. A term becomes a chip when it is finished (a space after it, Enter, or picked from
// the list); Backspace in an empty box turns the last chip back into text to edit. `keys` are
// the words that make a term a chip; `suggestions` are options ("tag:idle", with a `desc` such
// as a count) offered under the box as the last word is typed; a `partial` one ("tag:") is a key
// that goes into the box to be finished rather than a chip. A chip reads its key dim and its value
// bright, and a minus term (`-tag:old`) is drawn as one that takes away. Tab takes the offer lit.
const QUERY_TERM = /(-?)(?:([A-Za-z]+):)?(?:"([^"]*)"|(\S+))/g;

function splitQuery(text, keys) {
  const chips = [];
  const rest = [];
  for (const [raw, minus, key, quoted, bare] of String(text ?? "").matchAll(QUERY_TERM)) {
    const name = (key || "").toLowerCase();
    const value = (quoted ?? bare ?? "").trim();
    (keys.includes(name) && value && (!minus || name !== "label") ? chips : rest).push(raw);
  }
  return { chips, rest: rest.join(" ") };
}

// A chip's words: its key dim, its value bright (quotes dropped).
/** @param {string} chip */
function chipText(chip) {
  const at = chip.indexOf(":");
  if (at < 0) return chip;
  const value = chip.slice(at + 1).replace(/^"|"$/g, "");
  return html`<span class="query-chip-key">${chip.slice(0, at + 1)}</span><span class="query-chip-value">${value}</span>`;
}

const flatten = (text) => String(text ?? "").trim().split(/\s+/).join(" ");

/**
 * @param {{
 *   value: string,
 *   onChange: (value: string) => void,
 *   keys?: ReadonlyArray<string>,
 *   suggestions?: any,
 *   placeholder?: string,
 *   label?: string,
 * }} props
 */
export function QueryInput({ value, onChange, keys, suggestions, placeholder, label }) {
  const [chips, setChips] = useState(() => splitQuery(value, keys).chips);
  const [draft, setDraft] = useState(() => splitQuery(value, keys).rest);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(-1);
  const [all, setAll] = useState(false);
  const [id] = useState(() => nextId("dd-list"));
  const wrapRef = useRef(null);
  const boxRef = useRef(null);
  const listRef = useRef(null);
  const inputRef = useRef(null);
  const whole = (c, d) => flatten([...c, d].join(" "));
  // A search set from outside (a saved one applied, the last one restored) replaces what is here.
  useEffect(() => {
    if (flatten(value) === whole(chips, draft)) return;
    const next = splitQuery(value, keys);
    setChips(next.chips);
    setDraft(next.rest);
  }, [value]);

  const fragment = /(\S*)$/.exec(draft)?.[1] ?? "";
  const needle = fragment.toLowerCase();
  // A "-" typed first turns the suggestions into their negations ("-tag:idle").
  const sign = needle.startsWith("-") ? "-" : "";
  const shown = normalize(suggestions)
    .map((r) => (sign ? { ...r, value: sign + r.value, label: sign + r.label } : r))
    .filter((r) => !chips.includes(r.value) && (all || (needle && r.value.toLowerCase().includes(needle))))
    .slice(0, 8);
  const visible = open && shown.length > 0;
  useScrollToHighlight(listRef, visible, hi);
  const style = useAnchoredList(boxRef, listRef, visible);

  const set = (nextChips, nextDraft) => {
    setChips(nextChips);
    setDraft(nextDraft);
    onChange(whole(nextChips, nextDraft));
  };
  // Finished terms in `text` become chips; an open quote means the term is not finished.
  const settle = (text) => {
    if ((text.match(/"/g) || []).length % 2) return set(chips, text);
    const made = splitQuery(text, keys);
    set([...chips, ...made.chips], made.rest ? made.rest + " " : "");
  };
  const pick = (row) => {
    const before = draft.slice(0, draft.length - fragment.length);
    if (row.partial) {
      set(chips, before + row.value);
      setAll(false); setHi(-1); setOpen(true);
      if (inputRef.current) inputRef.current.focus();
      return;
    }
    set([...chips, row.value], before);
    setOpen(false); setAll(false); setHi(-1);
  };
  const typed = (text) => {
    if (/\s$/.test(text)) settle(text); else set(chips, text);
    setAll(false); setHi(-1); setOpen(true);
  };
  const drop = (chip) => {
    set(chips.filter((c) => c !== chip), draft);
    if (inputRef.current) inputRef.current.focus();
  };

  const keysDown = (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!suggestions || !suggestions.length) return;
      e.preventDefault();
      if (!visible) { setAll(true); setOpen(true); setHi(-1); return; }
      setHi((h) => (h + (e.key === "ArrowDown" ? 1 : -1) + shown.length) % shown.length);
    } else if (e.key === "Tab" && visible && !e.shiftKey) {
      e.preventDefault();
      pick(shown[hi >= 0 ? hi : 0]);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (visible && hi >= 0 && shown[hi]) pick(shown[hi]);
      else if (draft.trim()) settle(draft + " ");
      setOpen(false);
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      e.stopPropagation();
      setOpen(false);
    } else if (e.key === "Backspace" && draft === "" && chips.length > 0) {
      e.preventDefault();
      set(chips.slice(0, -1), chips[chips.length - 1]);
    }
  };

  return html`<div class="dd query" ref=${wrapRef}
      onFocusOut=${(e) => { if (!(wrapRef.current && wrapRef.current.contains(e.relatedTarget))) { setOpen(false); setAll(false); } }}>
    <div class=${"dd-box combo query-box" + (visible ? " open" : "")} ref=${boxRef}
      onClick=${() => inputRef.current && inputRef.current.focus()}>
      ${chips.map((chip) => html`<span class=${"tag-chip live query-chip" + (chip.startsWith("-") ? " minus" : "")} key=${chip}>${chipText(chip)}
        <button type="button" aria-label=${t("remove {what}", { what: chip })} onClick=${(e) => { e.stopPropagation(); drop(chip); }}>
          <${IconX} size="xs" /></button></span>`)}
      <input type="text" class="dd-input" ref=${inputRef} value=${draft}
        placeholder=${chips.length ? "" : placeholder} role="combobox" aria-expanded=${visible}
        aria-controls=${id} aria-label=${label} autocomplete="off" spellcheck="false"
        onInput=${(e) => typed(e.currentTarget.value)} onKeyDown=${keysDown} />
    </div>
    ${visible && html`<${Options} listRef=${listRef} id=${id} style=${style} rows=${shown} hi=${hi}
      onPick=${pick} onHover=${setHi} hit=${needle} isOn=${() => false} />`}
  </div>`;
}
