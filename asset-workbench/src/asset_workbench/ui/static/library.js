"use strict";

// The library view: every image saved out of any project, in one place. It sits
// outside the project's steps, so it opens with no project loaded. Search, sort
// and a project pick narrow the list first; the star and tag filter, the bulk
// bar and the viewer then work on what is left, as they do in the gallery.

import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { useBanner } from "./banner.js";
import { IconExpand, IconTrash } from "./icons.js";
import { Lightbox } from "./lightbox.js";
import {
  Marks, NO_FILTER, NoMatch, SelectBox, StarButton, TagChips, tagsOf, useMarked,
} from "./marks.js";
import * as api from "./api.js";

const PAGE = 120;

const SORTS = [
  { id: "newest", label: "newest first" },
  { id: "oldest", label: "oldest first" },
  { id: "starred", label: "starred first" },
];

const byCreated = (a, b) => String(b.created || "").localeCompare(String(a.created || ""));

function sorted(list, how) {
  const copy = [...list];
  if (how === "oldest") return copy.sort((a, b) => -byCreated(a, b));
  if (how === "starred") return copy.sort((a, b) => Number(!!b.starred) - Number(!!a.starred) || byCreated(a, b));
  return copy.sort(byCreated);
}

function savedOn(iso) {
  const when = new Date(iso);
  return Number.isNaN(when.getTime())
    ? ""
    : when.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function LibraryView() {
  const showBanner = useBanner();
  const [entries, setEntries] = useState(null);
  const [query, setQuery] = useState("");
  const [project, setProject] = useState("all");
  const [sort, setSort] = useState("newest");
  const [missingOnly, setMissingOnly] = useState(false);
  const [limit, setLimit] = useState(PAGE);
  const [open, setOpen] = useState(null); // index into what is shown

  const load = () =>
    api.library.list().then((d) => setEntries(d.entries)).catch((e) => { setEntries([]); showBanner(e, true); });
  useEffect(() => { load(); }, []);

  const all = entries || [];
  const projects = [...new Set(all.map((e) => e.project).filter(Boolean))].sort();
  const missing = all.filter((e) => e.exists === false).length;
  const needle = query.trim().toLowerCase();

  // The tag counts and the star count follow these picks, so they say what is left.
  const narrowed = sorted(
    all.filter(
      (e) =>
        (project === "all" || e.project === project) &&
        (!missingOnly || e.exists === false) &&
        (!needle ||
          String(e.prompt || "").toLowerCase().includes(needle) ||
          String(e.project || "").toLowerCase().includes(needle) ||
          tagsOf(e).some((tag) => tag.includes(needle)))
    ),
    sort
  );
  const marked = useMarked(narrowed, setEntries, api.library.mark, showBanner);
  const narrowing = project !== "all" || missingOnly || needle !== "";
  const clearAll = () => {
    setQuery(""); setProject("all"); setMissingOnly(false); marked.setFilter(NO_FILTER);
  };

  const remove = (id) =>
    api.library.remove(id).then(load).catch((e) => showBanner(e, true));

  const shown = marked.shown;
  const visible = shown.slice(0, limit);
  const lightboxItems = open === null ? [] : shown.map((e) => ({ ...e, src: api.library.imageUrl(e.id) }));

  return html`<div class="stage library">
    <div class="stage-head">
      <span class="stage-title">library</span>
      <span class="count">${all.length} image${all.length === 1 ? "" : "s"}${projects.length > 0 &&
        ` · ${projects.length} project${projects.length === 1 ? "" : "s"}`}</span>
      <span class="grow"></span>
      <span class="hint">saved from the gallery, shared by every project</span>
    </div>
    <div class="stage-body">
      ${entries === null
        ? html`<div class="muted">loading…</div>`
        : all.length === 0
        ? html`<div class="no-match">
            <div class="no-match-title">nothing saved yet</div>
            <div class="hint">keep images in a project's gallery and press save kept; they land here for
              every project to use</div>
          </div>`
        : html`
          <div class="lib-tools">
            <label class="lib-search">
              <input type="search" aria-label="search prompts, tags and projects"
                placeholder="search prompts, tags, projects" value=${query}
                onInput=${(e) => setQuery(e.currentTarget.value)} />
            </label>
            <label class="lib-pick"><span>project</span>
              <select aria-label="project" value=${project} onChange=${(e) => setProject(e.currentTarget.value)}>
                <option value="all">all projects</option>
                ${projects.map((p) => html`<option key=${p} value=${p}>${p}</option>`)}
              </select></label>
            <label class="lib-pick"><span>sort</span>
              <select aria-label="sort" value=${sort} onChange=${(e) => setSort(e.currentTarget.value)}>
                ${SORTS.map((s) => html`<option key=${s.id} value=${s.id}>${s.label}</option>`)}
              </select></label>
            ${missing > 0 && html`<button type="button" class=${"fchip" + (missingOnly ? " on" : "")}
              aria-pressed=${missingOnly} onClick=${() => setMissingOnly(!missingOnly)}>
              file missing <span class="mono">${missing}</span></button>`}
          </div>
          <${Marks} marked=${marked} items=${narrowed} />
          ${shown.length === 0
            ? html`<${NoMatch} filter=${marked.filter} total=${all.length} narrowing=${narrowing}
                onClear=${clearAll} />`
            : html`<div class="gallery-grid">
                ${visible.map((entry) => html`<div key=${entry.id}
                  class=${"gallery-tile static" + (marked.selected.has(entry.id) ? " picked" : "") +
                    (entry.exists === false ? " missing" : "")}>
                  <div class="thumb">
                    <img loading="lazy" src=${api.library.thumbUrl(entry.id, 320)} alt=${entry.prompt} />
                    <${SelectBox} on=${marked.selected.has(entry.id)} onClick=${() => marked.toggleSelected(entry.id)} />
                    <${StarButton} on=${entry.starred}
                      onClick=${() => marked.apply([entry.id], { starred: !entry.starred })} />
                    ${entry.exists === false && html`<span class="missing-tag">file missing</span>`}
                  </div>
                  <div class="cap"><span class="name" title=${entry.project || ""}>${entry.project || ""}</span>
                    <span class="mono lib-date">${savedOn(entry.created)}</span></div>
                  <div class="cap tools">
                    <button class="btn text small" aria-label="enlarge and show details"
                      onClick=${() => setOpen(shown.indexOf(entry))}><${IconExpand} size=${13} /> details</button>
                    <button class="btn text small" onClick=${() => remove(entry.id)}>
                      <${IconTrash} size=${13} /> remove</button>
                  </div>
                  <${TagChips} tags=${entry.tags} />
                </div>`)}
              </div>
              ${shown.length > visible.length && html`<div class="lib-more">
                <button class="btn tonal" onClick=${() => setLimit(limit + PAGE)}>
                  show ${Math.min(PAGE, shown.length - visible.length)} more</button>
              </div>`}`}`}
    </div>
    ${open !== null && lightboxItems.length > 0 && html`<${Lightbox} items=${lightboxItems}
      index=${Math.min(open, lightboxItems.length - 1)} onIndex=${setOpen} onClose=${() => setOpen(null)}
      onMark=${(item, change) => marked.apply([item.id], change)}
      knownTags=${[...new Set(all.flatMap(tagsOf))]} />`}
  </div>`;
}
