"use strict";

// The assets place's search (assets canvas 2026-10-31, U4): one box of chips over the search
// grammar (catalog/library_query.py), the terms it offers as they are typed (keys, then values
// with their counts, from the server's facets), a *filters* panel that adds and takes away terms
// by hand, and *saved* (the collections, and saving this search). The text is the one truth: every
// control here reads its terms from it and writes them back into it, so a search typed by hand,
// picked from a panel or pasted from a link reads the same.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { QueryInput } from "../ui/query_input.js";
import { Chip } from "../ui/chip.js";
import { Drawer } from "../ui/drawer.js";
import { MenuButton } from "../ui/menus.js";
import { NameDialog } from "./name_dialog.js";
import { RemoveDialog } from "./remove_dialog.js";
import { IconSliders } from "../ui/icons.js";
import { runLabel } from "./gallery_scope.js";
import { t, tn, tw, w } from "../lib/i18n.js";

// The keys that stand as chips (library_query's terms). state: and kind: are the place's own
// controls, so they never show in the box.
export const SEARCH_KEYS = [
  "tag", "project", "label", "starred", "missing", "pipeline", "tab", "run", "seed", "busy", "date",
  "size", "w", "h", "bytes", "used", "from", "like", "character",
];
// The keys offered as the first letters are typed, with what each takes.
const KEY_HINTS = [
  ["tag", w("a tag")], ["project", w("the project it was made in")], ["pipeline", w("the pipeline that made it")],
  ["tab", w("a generate tab")], ["run", w("one run")], ["seed", w("a seed, or a..b")], ["starred", w("yes")],
  ["busy", w("yes: a busy background")], ["missing", w("yes: the file is gone")], ["date", w("today, week, a day, a..b")],
  ["size", w("square, tall, wide or >=N")], ["w", w(">N, <N or N pixels")], ["h", w(">N, <N or N pixels")],
  ["bytes", w(">2mb")], ["used", w("catalog, level, board, frameset or none")], ["character", w("a character's name")],
];

const TERM = /(-?)(?:([A-Za-z]+):)?(?:"([^"]*)"|(\S+))/g;

// A value as a term spells it: quoted when it holds a space.
export const term = (key, value) => `${key}:${/\s/.test(value) ? `"${value}"` : value}`;

// The terms of `text` as [{raw, minus, key, value}], in order.
export function termsOf(text) {
  return [...String(text ?? "").matchAll(TERM)].map(([raw, minus, key, quoted, bare]) => ({
    raw, minus: minus === "-", key: (key || "").toLowerCase(), value: (quoted ?? bare ?? "").trim(),
  }));
}

// The values `text` gives `key` (minus ones apart when `minus`).
export function valuesOf(text, key, minus = false) {
  return termsOf(text).filter((x) => x.key === key && x.minus === minus).map((x) => x.value);
}

// `text` with `key`'s terms (of that sign) replaced by one per value, at the end.
export function withValues(text, key, values, minus = false) {
  const kept = termsOf(text).filter((x) => !(x.key === key && x.minus === minus)).map((x) => x.raw);
  return [...kept, ...values.map((v) => (minus ? "-" : "") + term(key, v))].join(" ").trim();
}

// `text` with the term `raw` added, or taken out when it is there.
export function toggled(text, raw) {
  const all = termsOf(text).map((x) => x.raw);
  return (all.includes(raw) ? all.filter((r) => r !== raw) : [...all, raw]).join(" ").trim();
}

// How many terms of `text` are a filter (a key), not a word.
export const filterCount = (text) => termsOf(text).filter((x) => x.key).length;

// The box's offers: the keys as they are typed, then each key's values with how many hold it.
function offers(facets, tabNames) {
  const n = (count) => (count == null ? "" : String(count));
  const values = (key, rows, label = (v) => v) => rows.map(([value, count]) => ({
    value: term(key, value), label: `${key}:${label(value)}`, desc: n(count),
  }));
  return [
    ...KEY_HINTS.map(([key, what]) => ({ value: key + ":", label: key + ":", desc: tw(what), partial: true })),
    ...values("tag", facets.tags || []),
    ...values("project", (facets.projects || []).map((p) => (Array.isArray(p) ? p : [p, null]))),
    ...values("pipeline", facets.pipelines || []),
    ...values("tab", facets.tabs || [], (id) => (tabNames[id] ? `${id} (${tabNames[id]})` : id)),
    ...(facets.runs || []).map(([run, , count]) => ({ value: term("run", run), label: `run:${runLabel(run)}`, desc: n(count) })),
    ...["catalog", "level", "board", "frameset", "none"].map((v) => ({ value: term("used", v), label: `used:${v}`, desc: "" })),
    ...["today", "week"].map((v) => ({ value: term("date", v), label: `date:${v}`, desc: "" })),
    ...["square", "tall", "wide"].map((v) => ({ value: term("size", v), label: `size:${v}`, desc: "" })),
  ];
}

// The filters panel: each kind of filter as a row of chips that add or take away a term.
// Tags are offered twice: as a tag, and as "not" the tag.
function FiltersPanel({ value, onChange, facets, tabNames, onClose }) {
  const on = (raw) => termsOf(value).some((x) => x.raw === raw);
  const chip = (raw, label, count) => html`<${Chip} key=${raw} on=${on(raw)} count=${count}
    onClick=${() => onChange(toggled(value, raw))}>${label}<//>`;
  const section = (title, chips) => chips.length > 0 && html`<div class="assets-filter">
    <div class="cap">${title}</div><div class="tag-row">${chips}</div></div>`;
  const tags = facets.tags || [];
  return html`<${Drawer} className="assets-filters" label=${t("filters")} title=${t("filters")}
      hint=${t("each one is a term in the search")} onClose=${onClose}>
    ${section(t("project"), (facets.projects || []).map((p) => (Array.isArray(p) ? p : [p, null]))
      .map(([name, count]) => chip(term("project", name), name, count)))}
    ${section(t("generate tab"), (facets.tabs || []).map(([id, count]) => chip(term("tab", id), tabNames[id] || t("tab {id}", { id }), count)))}
    ${section(t("run"), (facets.runs || []).slice(0, 12).map(([run, , count]) => chip(term("run", run), runLabel(run), count)))}
    ${section(t("pipeline"), (facets.pipelines || []).map(([name, count]) => chip(term("pipeline", name), name, count)))}
    ${section(t("tags"), tags.map(([tag, count]) => chip(term("tag", tag), tag, count)))}
    ${section(t("not tags"), tags.map(([tag]) => chip("-" + term("tag", tag), t("not {tag}", { tag }))))}
    ${section(t("marks"), [
      chip("starred:yes", t("starred"), facets.matched ? facets.matched.starred : undefined),
      chip("busy:yes", t("busy background")),
      chip("missing:yes", t("file missing"), facets.missing || undefined),
    ])}
    ${section(t("date"), [chip("date:today", t("today")), chip("date:yesterday", t("yesterday")), chip("date:week", t("this week"))])}
    ${section(t("size"), [chip("size:square", t("square")), chip("size:tall", t("tall")), chip("size:wide", t("wide")),
      chip("size:>=1024", t("1024 px or more"))])}
    ${section(t("used"), [chip("used:catalog", t("in the catalog")), chip("used:level", t("in a level")), chip("used:board", t("on a board")),
      chip("used:frameset", t("in a frame set")), chip("used:none", t("unused"))])}
  <//>`;
}

// The search box with its filters and saved searches. `facets` are the server's counts;
// `collections` [{id, name, query, count}]; `onSave(name)` keeps the typed search (true once kept).
export function AssetsSearch({ value, onChange, facets, tabNames = {}, collections = [], onSave, onRemove }) {
  const [panel, setPanel] = useState(false);
  const [naming, setNaming] = useState(false);
  const [removing, setRemoving] = useState(null);
  const typed = value.trim();
  const count = filterCount(value);
  const saved = [
    ...collections.map((c) => ({ id: "c:" + c.id, label: c.name, desc: [c.count, c.query].filter((x) => x != null && x !== "").join(" · "), on: c.query === typed })),
    ...(collections.length ? ["divider"] : []),
    { id: "save", label: t("save this search…"), disabled: typed === "" || collections.some((c) => c.query === typed) },
    ...(collections.length ? [{ id: "remove", label: t("remove a saved search…"), disabled: !collections.some((c) => c.query === typed) }] : []),
  ];
  const pickSaved = (id) => {
    if (id === "save") setNaming(true);
    else if (id === "remove") setRemoving(collections.find((c) => c.query === typed) || null);
    else {
      const found = collections.find((c) => "c:" + c.id === id);
      if (found) onChange(found.query === typed ? "" : found.query);
    }
  };
  return html`<div class="assets-search">
    <div class="assets-search-box">
      <${QueryInput} label=${t("search the assets")} value=${value} onChange=${onChange} keys=${SEARCH_KEYS}
        suggestions=${offers(facets, tabNames)}
        placeholder=${t("search, or tag:fox pipeline:flux seed:40..60 date:week")} />
    </div>
    <${Chip} className="assets-filters-btn" expanded=${panel} count=${count || undefined}
      title=${t("add a filter by hand")} onClick=${() => setPanel(!panel)}><${IconSliders} size="sm" /> ${t("filters")}<//>
    <${MenuButton} caret label=${t("saved")} title=${t("saved searches")} items=${saved} onPick=${pickSaved} />
    ${panel && html`<${FiltersPanel} value=${value} onChange=${onChange} facets=${facets} tabNames=${tabNames}
      onClose=${() => setPanel(false)} />`}
    ${naming && html`<${NameDialog} title=${t("save this search")} label=${t("name")} yes=${t("save")}
      onYes=${(name) => onSave(name)} onClose=${() => setNaming(false)} />`}
    ${removing && html`<${RemoveDialog} what=${t("the saved search “{name}”", { name: removing.name })} kind=${t("saved search")}
      stays=${t("Only its name goes: what it finds stays, and it can be typed again.")}
      onConfirm=${() => onRemove(removing)} onClose=${() => setRemoving(null)} />`}
  </div>`;
}

// What a run is called in a group's head: its time, and the tab it ran in.
export function runTitle(run, tab, tabNames) {
  const when = run ? runLabel(run) : t("no run");
  return tab && tabNames[tab] ? `${when} · ${tabNames[tab]}` : when;
}

export const countText = (n) => tn(n, "{n} asset", "{n} assets");
