"use strict";

// The game place's tags tab (tags canvas 2026-10-31, board 10): the open game's one vocabulary of
// tags, a row each, drawn like the pipelines tab. How many catalog items, assets, saved prompts and
// renders carry each tag; the old spellings kept for it ("also written as"); and the tags that
// look alike (pixel-art, pixelart, pixel art), offered for a merge or kept apart with *not the
// same*. Rename and merge rewrite the tag on everything and keep the old spelling, so typed later
// it saves as the kept tag; remove takes it off everything. *show in assets →* opens the assets
// on the tag.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { useBanner } from "../ui/banner.js";
import { useAction } from "../ui/action.js";
import { Segmented } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { SelectBox } from "../ui/select.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { IconPlus, IconSearch } from "../ui/icons.js";
import { EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { NameDialog } from "./name_dialog.js";
import { RemoveDialog } from "./remove_dialog.js";
import { setVocabulary } from "./tag_vocab.js";

const SHOWS = [
  ["all", w("all")],
  ["alike", w("look alike")],
  ["once", w("used once")],
];
const STORES = [
  ["catalog", w("catalog")],
  ["assets", w("assets")],
  ["prompts", w("prompts")],
  ["renders", w("renders")],
];

// The assets on one tag, in every review state.
export function assetsHref(tag) {
  const term = /\s/.test(tag) ? `tag:"${tag}"` : `tag:${tag}`;
  return "#/assets?" + new URLSearchParams({ state: "all", q: term }).toString();
}

// How many items a change rewrote, for its toast ("merged pixelart into pixel-art on 12 items").
function itemsOf(answer) {
  const n = Object.values(answer.done.changed || {}).reduce((a, b) => a + b, 0);
  return tn(n, "{n} item", "{n} items");
}

export function TagsTab() {
  const showBanner = useBanner();
  const [vocabulary, setOwn] = useState(null);
  const [query, setQuery] = useState("");
  const [show, setShow] = useState("all");
  const [asking, setAsking] = useState(null); // {kind: "new" | "rename" | "merge" | "remove", row}

  const apart = useAction();
  const quickMerge = useAction();
  const took = (answer) => { setOwn(answer); setVocabulary(answer); return answer; };
  useEffect(() => { api.tags.vocabulary().then(took).catch((e) => showBanner.error(e)); }, []);

  if (vocabulary === null) return html`<${Loading}>${t("reading the tags…")}<//>`;

  const groups = new Map(vocabulary.look_alike.map((g) => [g.tag, g.others]));
  const needle = query.trim().toLowerCase();
  const rows = vocabulary.tags
    .filter((row) => show === "all" || (show === "alike" ? groups.has(row.tag) : row.total === 1))
    .filter((row) => !needle || row.tag.includes(needle) || row.aliases.some((a) => a.includes(needle)));
  const once = vocabulary.tags.filter((row) => row.total === 1).length;
  const counts = { all: vocabulary.tags.length, alike: groups.size, once };

  const rename = (row, to) => api.tags.rename(row.tag, to).then((answer) => {
    took(answer);
    showBanner.done(t("renamed {tag} to {to} on {items}", { tag: row.tag, to: answer.done.tag, items: itemsOf(answer) }));
  });
  const merge = (tags, into) => api.tags.merge(tags, into).then((answer) => {
    took(answer);
    showBanner.done(t("merged {tags} into {into} on {items}", { tags, into, items: itemsOf(answer) }));
  });
  const remove = (row) => api.tags.remove(row.tag).then((answer) => {
    took(answer);
    showBanner.done(t("removed {tag}", { tag: row.tag }));
  });
  const make = (tag) => api.tags.make(tag).then((answer) => {
    took(answer);
    showBanner.done(t("{tag} is a tag of this game now", { tag: answer.done.tag }));
  });
  const keepApart = (row) => apart.run(() => api.tags.apart([row.tag, ...groups.get(row.tag)]), {
    onDone: (answer) => { took(answer); showBanner(t("{tags} stay apart", { tags: [row.tag, ...groups.get(row.tag)] })); },
  });
  const mergeGroup = (row) => quickMerge.run(() => merge(groups.get(row.tag), row.tag));

  return html`<div class="game-tab">
    <div class="game-tab-tools">
      <${TextField} bare type="search" className="fbar-search tags-search" label=${t("search tags")}
        placeholder=${t("search tags")} value=${query} onInput=${(e) => setQuery(e.currentTarget.value)} />
      <${Segmented} label=${t("show")} value=${show} onChange=${setShow}
        options=${SHOWS.map(([id, label]) => ({ value: id, label: html`${tw(label)} <span class="mono">${counts[id]}</span>` }))} />
      <span class="grow"></span>
      <button type="button" class="btn filled small" onClick=${() => setAsking({ kind: "new" })}>
        <${IconPlus} size="sm" /> ${t("new tag…")}</button>
    </div>
    ${vocabulary.tags.length === 0
      ? html`<${EmptyState} inline icon=${IconSearch} title=${t("no tags yet")}>${t("Tag a picture, a prompt or a catalog item, or make one here.")}<//>`
      : rows.length === 0
      ? html`<${NoMatch} inline onClear=${() => { setQuery(""); setShow("all"); }} clear=${t("show every tag")}>${t("no tag matches")}<//>`
      : html`<table class="disk-table pipes-table tags-table" aria-label=${t("tags")}>
          <thead><tr>
            <th scope="col">${t("tag")}</th><th scope="col">${t("also written as")}</th>
            ${STORES.map(([id, label]) => html`<th scope="col" key=${id}>${tw(label)}</th>`)}
            <th scope="col"><span class="sr-only">${t("actions")}</span></th>
          </tr></thead>
          <tbody>
            ${rows.map((row) => {
              const others = groups.get(row.tag);
              return html`<tr key=${row.tag}>
                <th scope="row">${row.tag}</th>
                <td>${others
                  ? html`<span class="badge warn" title=${t("{tags} are used as their own tags", { tags: others })}>${tn(others.length, "{n} looks alike", "{n} look alike")}</span>`
                  : html`<span class="hint">${row.aliases.length ? row.aliases.join(", ") : "–"}</span>`}</td>
                ${STORES.map(([id]) => html`<td class="mono" key=${id}>${row[id]}</td>`)}
                <td class="pipes-actions">
                  ${others && html`<button type="button" class="btn tonal small" disabled=${quickMerge.busy}
                    onClick=${() => mergeGroup(row)}>${tn(others.length, "merge {n} into {tag}", "merge {n} into {tag}", { tag: row.tag })}</button>
                    <button type="button" class="btn text small" disabled=${apart.busy} onClick=${() => keepApart(row)}>${t("not the same")}</button>`}
                  <button type="button" class="btn text small" onClick=${() => setAsking({ kind: "rename", row })}>${t("rename…")}</button>
                  ${vocabulary.tags.length > 1 && html`<button type="button" class="btn text small"
                    onClick=${() => setAsking({ kind: "merge", row })}>${t("merge into…")}</button>`}
                  ${row.assets > 0 && html`<a class="btn text small" href=${assetsHref(row.tag)}>${t("show in assets →")}</a>`}
                  <button type="button" class="btn text small danger-text" onClick=${() => setAsking({ kind: "remove", row })}>${t("remove…")}</button>
                </td>
              </tr>`;
            })}
          </tbody>
        </table>`}
    <p class="hint disk-note">${t("A merge rewrites the tag on every character, asset, prompt and render, and keeps the old spelling under \"also written as\": typed later, it saves as the kept tag.")}</p>
    ${asking && asking.kind === "new" && html`<${NameDialog} title=${t("new tag")} label=${t("tag")} max=${24}
      yes=${t("make tag")} onYes=${make} onClose=${() => setAsking(null)} />`}
    ${asking && asking.kind === "rename" && html`<${NameDialog} title=${t("rename {tag}", { tag: asking.row.tag })} label=${t("new name")}
      max=${24} value=${asking.row.tag} yes=${t("rename")} onYes=${(to) => rename(asking.row, to)} onClose=${() => setAsking(null)} />`}
    ${asking && asking.kind === "merge" && html`<${MergeDialog} row=${asking.row} tags=${vocabulary.tags}
      onMerge=${(into) => merge([asking.row.tag], into)} onClose=${() => setAsking(null)} />`}
    ${asking && asking.kind === "remove" && html`<${RemoveDialog} what=${asking.row.tag} kind=${t("tag")}
      lead=${t("Taken off:")}
      goes=${carriedBy(asking.row)}
      stays=${t("The pictures, prompts and catalog items stay; only the tag goes, with its old spellings and the auto-tag rules that add it.")}
      onConfirm=${() => remove(asking.row)} onClose=${() => setAsking(null)} />`}
  </div>`;
}

// What carries a tag, as the remove dialog's table; left out when nothing does (a tag made by hand).
function carriedBy(row) {
  const goes = STORES.map(([id, label]) => [tw(label), row[id]]).filter(([, n]) => n > 0);
  return goes.length ? goes : undefined;
}

// merge into…: the tag goes into another one, chosen from the game's tags.
function MergeDialog({ row, tags, onMerge, onClose }) {
  const [into, setInto] = useState("");
  const { busy, run } = useAction();
  const go = () => { if (into) run(() => onMerge(into), { onDone: onClose }); };
  const title = t("merge {tag} into…", { tag: row.tag });
  return html`<${Dialog} label=${title} size="small" locked=${busy} onClose=${onClose}>
    <${DialogHeader} title=${title} disabled=${busy} onClose=${onClose} />
    <div class="dialog-body">
      <p class="hint">${t("Every item tagged {tag} gets the tag chosen instead; {tag} is kept as an old spelling of it.", { tag: row.tag })}</p>
      <${SelectBox} label=${t("merge into")} value=${into} searchable placeholder=${t("choose a tag")}
        options=${tags.filter((other) => other.tag !== row.tag).map((other) => ({ value: other.tag, label: other.tag }))}
        onChange=${(e) => setInto(e.currentTarget.value)} />
    </div>
    <div class="dialog-footer">
      <button type="button" class="btn text" disabled=${busy} onClick=${onClose}>${t("cancel")}</button>
      <button type="button" class="btn filled" disabled=${busy || !into} onClick=${go}>${t("merge")}</button>
    </div>
  <//>`;
}
