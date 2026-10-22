"use strict";

// The frame sets place: the sets of every project the workbench knows, open or not, with what
// each takes on disk, what was made from it and which catalog entries use it. It narrows to one
// project (?project=<id>, which the set bar's "manage sets…" sets), and a set can be opened in
// its build step or removed from here, in any project. Laid out as the library is: a grid of
// cards and a drawer for the one in focus.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { bytesText, plural } from "../lib/format.js";
import { setHashParams, useHashParam } from "../lib/route.js";
import { useBanner } from "../ui/banner.js";
import { SelectBox as Dropdown, TextField } from "../ui/components.js";
import { IconArrowRight, IconX } from "../ui/icons.js";
import { History } from "../shared/history.js";
import { ImageTile } from "../shared/imagetile.js";
import { RemoveSheet } from "../shared/removeset.js";
import * as api from "../lib/api.js";

const FILTERS = [
  { id: "all", label: "all" },
  { id: "derived", label: "made from another", test: (s) => !!s.from },
  { id: "unused", label: "unused", test: (s) => s.used_by.length === 0 && !s.parent_of },
];

const keyOf = (s) => `${s.path}\n${s.name}`;
const when = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "");

// The right-hand drawer: the facts about the set in focus, its history, and the ways on.
function SetDrawer({ set, onClose, onOpen, onRemove }) {
  const facts = [
    ["frames", set.count],
    ["on disk", set.bytes == null ? "—" : bytesText(set.bytes)],
    ["made from", set.from || "—"],
    ["updated", when(set.updated) || "—"],
  ];
  return html`<aside class="lib-drawer" aria-label="about this frame set">
    <div class="lib-drawer-head">
      <img alt="" src=${api.catalog.framesetThumbUrl(set.project_path, set.name, 160)} />
      <div class="lib-drawer-title">
        <b title=${set.path}>${set.name}</b>
        <span class="hint">${set.project}</span>
      </div>
      <button class="icon-btn" aria-label="close" title="close" onClick=${onClose}><${IconX} size=${14} /></button>
    </div>
    <dl class="fs-facts">
      ${facts.map(([label, value]) => html`<div key=${label}><dt>${label}</dt><dd>${value}</dd></div>`)}
    </dl>
    <div class="cap">used by</div>
    ${set.used_by.length === 0
      ? html`<div class="hint">No catalog entry links to this set.</div>`
      : html`<ul class="fs-used">${set.used_by.map((u) => html`<li key=${u}>${u}</li>`)}</ul>`}
    ${!set.external && html`<${History} key=${keyOf(set)} kind="frameset" id=${set.name} project=${set.project_path}
      empty="Not made from another set, and nothing has been made from it yet." />`}
    <div class="lib-drawer-actions">
      <button class="btn filled small" onClick=${() => onOpen(set)}>open in pick <${IconArrowRight} size=${12} /></button>
      ${!set.external && html`<button class="btn tonal small" onClick=${() => onRemove([set])}>remove…</button>`}
    </div>
  </aside>`;
}

export function FrameSetsPlace({ version, onChanged, onOpenSet, onBack }) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  // The project the list is narrowed to (its id), kept in the address; none lists every project.
  const projectId = useHashParam("project");
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [focus, setFocus] = useState(null); // keyOf the set whose drawer is open
  const [selected, setSelected] = useState(new Set());
  const [removing, setRemoving] = useState(null); // the sets the remove sheet is for

  const load = () => api.framesets.overview().then(setData).catch((e) => showBanner(e, true));
  useEffect(() => { load(); }, [version]);

  if (data === null) return html`<div class="stage library"><div class="empty">loading…</div></div>`;

  const projects = data.projects;
  const narrowed = projects.find((p) => p.id === projectId) || null;
  const all = projects
    .filter((p) => !narrowed || p === narrowed)
    .flatMap((p) => p.sets.map((s) => ({ ...s, project: p.label, project_path: p.path, parent_of: p.sets.some((o) => o.from === s.name) })))
    .sort((a, b) => (b.updated || "").localeCompare(a.updated || ""));
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const matched = all.filter((s) => words.every((w) => `${s.name} ${s.project} ${s.from || ""}`.toLowerCase().includes(w)));
  const shown = matched.filter((s) => (FILTERS.find((f) => f.id === filter).test || (() => true))(s));
  const countOf = (f) => (f.test ? matched.filter(f.test).length : matched.length);
  const bytes = all.reduce((sum, s) => sum + (s.bytes || 0), 0);
  const focused = all.find((s) => keyOf(s) === focus) || null;
  const chosen = all.filter((s) => selected.has(keyOf(s)));
  const toggle = (s) => setSelected((prev) => {
    const next = new Set(prev);
    next.has(keyOf(s)) ? next.delete(keyOf(s)) : next.add(keyOf(s));
    return next;
  });
  const removable = (list) => list.filter((s) => !s.external).map((s) => ({ name: s.name, project: s.project_path }));
  const ask = (list) => { if (removable(list).length) setRemoving(removable(list)); };

  const done = (results) => {
    showBanner(`removed ${plural(results.length, "set")} and what was built from ${results.length === 1 ? "it" : "them"}`);
    setRemoving(null);
    setSelected(new Set());
    setFocus(null);
    load();
    onChanged();
  };

  return html`<div class="stage library">
    <div class="stage-head">
      <span class="stage-title">frame sets</span>
      <span class="count">${plural(all.length, "set")}${bytes > 0 && ` · ${bytesText(bytes)}`}${!narrowed && projects.length > 1 &&
        ` · ${plural(projects.length, "project")}`}</span>
      <span class="grow"></span>
      ${narrowed && data.active && narrowed.id === data.active.id && html`<button type="button" class="btn text small" onClick=${onBack}>← back to ${narrowed.label}</button>`}
      <span class="hint">the sets of every project, open or not</span>
    </div>
    <div class="lib-split">
    <div class="stage-body">
      <div class="lib-kinds" role="group" aria-label="which sets">
        ${FILTERS.map((f) => html`<button type="button" key=${f.id} class=${"fchip" + (filter === f.id ? " on" : "")}
          aria-pressed=${filter === f.id} onClick=${() => setFilter(f.id)}>${f.label} <span class="mono">${countOf(f)}</span></button>`)}
      </div>
      <div class="lib-tools">
        <div class="lib-search">
          <${TextField} label="search" value=${query} placeholder="name, project or the set it was made from"
            onInput=${(e) => setQuery(e.currentTarget.value)} />
        </div>
        <div class="lib-pick"><span>project</span>
          <${Dropdown} label="project" value=${narrowed ? narrowed.id : "all"}
            onChange=${(e) => setHashParams({ project: e.currentTarget.value === "all" ? null : e.currentTarget.value })}
            options=${[["all", "all projects"], ...projects.map((p) => [p.id, p.label])]} /></div>
      </div>
      ${chosen.length > 0 && html`<div class="bulk" role="group" aria-label="selected frame sets">
        <div class="bulk-row">
          <span class="bulk-count">${chosen.length} selected
            <button type="button" class="icon-btn" aria-label="clear selection" title="clear selection"
              onClick=${() => setSelected(new Set())}><${IconX} size=${12} /></button></span>
          <span class="grow"></span>
          <button type="button" class="btn danger small" onClick=${() => ask(chosen)}>remove ${chosen.length}…</button>
        </div>
      </div>`}
      ${shown.length === 0
        ? html`<div class="no-match">
            <div class="no-match-title">${all.length === 0 ? "no frame sets yet" : "no set matches"}</div>
            <div class="hint">${all.length === 0
              ? "Build one from kept renders in a project's gallery, or import a folder or a video."
              : "Clear the search or pick another filter."}</div>
          </div>`
        : html`<div class="gallery-grid">
            ${shown.map((s, at) => html`<${ImageTile} key=${keyOf(s)} item=${{ prompt: s.name }} at=${at} stacked
              src=${api.catalog.framesetThumbUrl(s.project_path, s.name, 320)} badge=${null}
              className=${"static" + (focus === keyOf(s) ? " focus" : "")}
              selected=${selected.has(keyOf(s))}
              onClick=${() => setFocus(focus === keyOf(s) ? null : keyOf(s))}
              onSelect=${s.external ? undefined : () => toggle(s)}
              caption=${html`<span class="name" title=${s.path}>${s.name}</span>
                <span class="mono lib-date">${plural(s.count, "frame")}${s.bytes != null && ` · ${bytesText(s.bytes)}`}</span>`}
              tools=${html`<span class="fs-where" title=${s.from ? `made from ${s.from}` : s.project}>${s.from ? `↩ ${s.from}` : s.project}</span>
                <button type="button" class="btn text small" aria-label=${`open ${s.name} in pick`}
                  onClick=${(e) => { e.stopPropagation(); onOpenSet({ project_path: s.project_path, set: s.name }); }}>open</button>`}
              onDelete=${s.external ? undefined : () => ask([s])} deleteLabel=${`remove ${s.name}`} deleteText="remove" />`)}
          </div>`}
    </div>
    ${focused && html`<${SetDrawer} set=${focused} onClose=${() => setFocus(null)}
      onOpen=${(s) => onOpenSet({ project_path: s.project_path, set: s.name })} onRemove=${ask} />`}
    </div>
    ${removing && html`<${RemoveSheet} sets=${removing} onClose=${() => setRemoving(null)} onDone=${done} />`}
  </div>`;
}
