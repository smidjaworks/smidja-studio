// The assets' filters panel (canvas 2026-12-31, F2): a drawer of folded groups, each a kind of term
// of the search. Folded, a group says what the search asks of it; open, it is a list to tick, with a
// find when there are many, and how the ticked ones count (any of them, all, none). The search's
// text is the one truth: a tick is read from it and written back (assets_filters_model.ts).

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { SEARCH_DELAY, useAnswer } from "../lib/hooks.js";
import { joined } from "../lib/format.js";
import { t, tw, w } from "../lib/i18n.js";
import { termsOf } from "../lib/query_text.js";
import { Drawer } from "../ui/drawer.js";
import { FoldSection, useFolds } from "../ui/fold_section.js";
import type { FoldProps } from "../ui/fold_section.js";
import { TextField } from "../ui/fields.js";
import { Check, Segmented } from "../ui/toggles.js";
import { runLabel } from "./gallery_scope_model.js";
import { chosenOf, isSame, saidOf, ticked, turned, wayOf, waysOf, WAYS } from "./assets_filters_model.js";
import type { Way } from "./assets_filters_model.js";

// How many of a group are listed at first and with each *show more*, and from how many on it has a find.
const LISTED = 12;
const MANY = 8;

type Row = { value: string; label: string; note?: string; count?: number };
type Text = { value: string; onChange: (value: string) => void };

type CountedGroup = { key: string; group: string; title: string; find: string };
// The groups the server counts, by the key of their term.
const COUNTED: ReadonlyArray<CountedGroup> = [
  { key: "character", group: "characters", title: w("character"), find: w("find a character") },
  { key: "run", group: "runs", title: w("run"), find: w("find a run by its day or prompt") },
  { key: "tag", group: "tags", title: w("tags"), find: w("find a tag") },
  { key: "tab", group: "tabs", title: w("generate tab"), find: w("find a tab") },
  { key: "pipeline", group: "pipelines", title: w("pipeline"), find: w("find a pipeline") },
  { key: "project", group: "projects", title: w("project"), find: w("find a project") },
];
type FixedGroup = { key: string; title: string; rows: ReadonlyArray<[string, string]> };
// The groups of a few known values.
const FIXED: ReadonlyArray<FixedGroup> = [
  { key: "date", title: w("date"), rows: [["today", w("today")], ["yesterday", w("yesterday")], ["week", w("this week")]] },
  { key: "size", title: w("size"), rows: [["square", w("square")], ["tall", w("tall")], ["wide", w("wide")], [">=1024", w("1024 px or more")]] },
  { key: "used", title: w("used"), rows: [["catalog", w("in the catalog")], ["board", w("on a board")], ["frameset", w("in a frame set")], ["none", w("unused")]] },
];
// The marks: a term of its own each, that says yes.
const MARKS: ReadonlyArray<[string, string]> = [
  ["starred", w("starred")], ["busy", w("busy background")], ["imported", w("from disk")], ["missing", w("file missing")],
];

type RowsProps = { rows: ReadonlyArray<Row>; isOn: (value: string) => boolean; onTick: (value: string) => void };

// The list to tick: each its name, a quiet note beside it and how many have it.
function FilterRows({ rows, isOn, onTick }: RowsProps): JSX.Element {
  return <div class="filter-rows">{rows.map((row) => (
    <Check key={row.value} checked={isOn(row.value)} onChange={() => onTick(row.value)} title={row.note} label={<>
      <span class="filter-name">{row.label}</span>{row.note && <span class="hint filter-note">{row.note}</span>}
      {row.count !== undefined && <span class="hint mono filter-count">{row.count}</span>}</>} />))}</div>;
}

// How the ticks of `key` count: as the search says it, else as last chosen here.
function useWay({ value, onChange }: Text, key: string) {
  const [chosen, setChosen] = useState<Way>("any");
  const said = wayOf(value, key);
  const hasOne = said === null && chosenOf(value, key).length > 0;
  const way = said ?? (hasOne && chosen === "none" ? "any" : chosen);
  const choose = (next: Way) => { setChosen(next); onChange(turned(value, key, way, next)); };
  return { way, choose };
}

type ListProps = Text & { term: string; title: string; rows: ReadonlyArray<Row>; find?: JSX.Element | null; more?: JSX.Element | null };

// An open group: the find, how the ticks count, the list, and how many it left out.
function FilterList({ term, title, rows, value, onChange, find = null, more = null }: ListProps): JSX.Element {
  const { way, choose } = useWay({ value, onChange }, term);
  const chosen = chosenOf(value, term, way === "none");
  return <>
    <div class="filter-tools">{find}
      <Segmented<Way> label={t("how {what} counts", { what: title })} value={way} onChange={choose}
        options={waysOf(term).map((id) => ({ value: id, label: tw(WAYS[id]) }))} /></div>
    <FilterRows rows={rows} isOn={(one) => chosen.some((held) => isSame(held, one))} onTick={(one) => onChange(ticked(value, term, one, way))} />
    {more}
  </>;
}

type Labels = (key: string, value: string) => string;
type CountedProps = Text & { of: CountedGroup; scope: string; tabNames: Record<string, string>; labelOf: Labels };

const NOTHING: Answer<"assetsCounts">["groups"][string] = { items: [], more: 0 };

// An open group the server counts: the first of it, or the ones found by typing. What is chosen
// and not among them stands first, so a tick can always be taken away.
function CountedList({ of, scope, tabNames, labelOf, ...text }: CountedProps): JSX.Element {
  const [find, setFind] = useState("");
  const [listed, setListed] = useState(LISTED);
  const [answer] = useAnswer(() => api.assets.facets(scope || null, { of: [of.group], top: listed, find: find.trim() })
    .then((said) => ({ ...(said.groups[of.group] ?? NOTHING), find: find.trim() })), [scope, find.trim(), listed], { delay: SEARCH_DELAY });
  const [total, setTotal] = useState(0);
  const { items, more } = answer ?? NOTHING;
  useEffect(() => { if (answer && !answer.find) setTotal(items.length + more); }, [answer]);
  const noteOf = (one: (typeof items)[number]) => joined(one.tab && (tabNames[one.tab] || t("tab {id}", { id: one.tab })), one.prompt);
  const found = items.map((one): Row => ({ value: one.value, label: labelOf(of.key, one.value), count: one.count, note: noteOf(one) || undefined }));
  const chosen = [...chosenOf(text.value, of.key), ...chosenOf(text.value, of.key, true)]
    .filter((value) => !found.some((row) => isSame(row.value, value))).map((value): Row => ({ value, label: labelOf(of.key, value) }));
  const field = total > MANY || find ? <TextField bare type="search" className="fbar-find" label={tw(of.find)} placeholder={tw(of.find)} value={find}
    onInput={(event) => setFind(event.currentTarget.value)} /> : null;
  const note = (more > 0 || find) && <div class="filter-more"><span class="hint">{t("{n} of {total}", { n: items.length, total })}</span>
    {more > 0 && <button type="button" class="btn text small" onClick={() => setListed(listed + LISTED)}>{t("show more")}</button>}</div>;
  return <FilterList {...text} term={of.key} title={tw(of.title)} rows={[...chosen, ...found]} find={field} more={note || null} />;
}

type GroupProps = { fold: FoldProps; title: string; said: string; children: JSX.Element | null };

// A folded line: the group, and what the search asks of it.
function FilterGroup({ fold, title, said, children }: GroupProps): JSX.Element {
  return <FoldSection title={title} summary={said || t("any")} changed={said !== ""} open={fold.open} onOpen={fold.onOpen}>{fold.open ? children : null}</FoldSection>;
}

type MarksProps = Text & { fold: FoldProps; scope: string };

function MarksGroup({ value, onChange, fold, scope }: MarksProps): JSX.Element {
  const [answer] = useAnswer(() => (fold.open ? api.assets.facets(scope || null, { of: ["marks"] }) : null), [scope, fold.open], { delay: SEARCH_DELAY });
  const countOf = (key: string) => answer?.groups.marks?.items.find((one) => one.value === key)?.count;
  const isOn = (key: string) => chosenOf(value, key).some((said) => isSame(said, "yes"));
  const said = MARKS.filter(([key]) => isOn(key)).map(([, label]) => tw(label)).join(", ");
  return <FilterGroup fold={fold} title={t("marks")} said={said}>
    <FilterRows rows={MARKS.map(([key, label]) => ({ value: key, label: tw(label), count: countOf(key) }))}
      isOn={isOn} onTick={(key) => onChange(ticked(value, key, "yes", "any"))} /></FilterGroup>;
}

type FiltersPanelProps = Text & {
  // The search the counts are taken in: all of what is shown, the state picked too. The server
  // leaves a group's own terms out of it, so a count says what another tick would find.
  scope: string; tabNames: Record<string, string>; onClose: () => void;
};

export function FiltersPanel({ value, onChange, scope, tabNames, onClose }: FiltersPanelProps): JSX.Element {
  const text = { value, onChange };
  // What the search asked as the panel opened starts open, and stays so when its last tick goes.
  const [asked] = useState(() => termsOf(value).map((one) => (MARKS.some(([mark]) => mark === one.key) ? "marks" : one.key)));
  const { fold } = useFolds("assets.filters", { openAtFirst: (key) => asked.includes(key) });
  const fixedLabel = (rows: FixedGroup["rows"]) => (one: string) => { const row = rows.find(([id]) => isSame(id, one)); return row ? tw(row[1]) : one; };
  const labelOf: Labels = (key, one) => (key === "run" ? runLabel(one) : key === "tab" ? tabNames[one] || t("tab {id}", { id: one }) : one);
  return <Drawer className="assets-filters" label={t("filters")} title={t("filters")} hint={t("each one is a term in the search")} onClose={onClose}>
    {COUNTED.map((of) => <FilterGroup key={of.key} fold={fold(of.key)} title={tw(of.title)} said={saidOf(value, of.key, (one) => labelOf(of.key, one))}>
      <CountedList of={of} scope={scope} tabNames={tabNames} labelOf={labelOf} {...text} /></FilterGroup>)}
    <MarksGroup {...text} fold={fold("marks")} scope={scope} />
    {FIXED.map(({ key, title, rows }) => <FilterGroup key={key} fold={fold(key)} title={tw(title)} said={saidOf(value, key, fixedLabel(rows))}>
      <FilterList {...text} term={key} title={tw(title)} rows={rows.map(([id, label]) => ({ value: id, label: tw(label) }))} /></FilterGroup>)}
  </Drawer>;
}
