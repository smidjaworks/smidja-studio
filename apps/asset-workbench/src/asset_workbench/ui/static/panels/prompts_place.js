"use strict";

// The prompts place: the prompts saved from any project, in one list ("global"), or the
// prompts one saved project holds ("project"), picked from the projects there are. It has
// no batch to put a prompt into, so the global list is the drawer on the prompts step
// without its insert and replace, and a project's prompts can be saved to the global list.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { Segmented, SelectBox as Dropdown, TextField } from "../ui/components.js";
import { StylesPane, matching } from "../shared/prompt_panes.js";
import { PromptsBrowser } from "./prompts_browser.js";
import * as api from "../lib/api.js";
import { pref, setPref } from "../lib/prefs.js";
import { plural } from "../lib/format.js";

// Shared preferences: the place belongs to no project.
const SCOPE_PREF = "prompts_place.scope";
const PROJECT_PREF = "prompts_place.project";

// How the library tells two prompts apart: ignoring case and spacing.
const same = (text) => String(text).split(/\s+/).filter(Boolean).join(" ").toLowerCase();

// One saved project's prompts, read-only, each with a way into the global list.
function ProjectPane({ project, saved, onSaved }) {
  const showBanner = useBanner();
  const [data, setData] = useState(null);
  const [query, setQuery] = useState("");
  useEffect(() => {
    setData(null);
    api.projects.prompts(project.id).then(setData).catch((e) => showBanner(e, true));
  }, [project.id]);

  const held = new Set(saved.map((entry) => same(entry.prompt)));
  const save = (prompts) =>
    api.projects.savePromptsToLibrary(project.id, prompts)
      .then((r) => {
        const n = r.added.length;
        showBanner(n ? `saved ${plural(n, "prompt")} to the library` : "already in the library");
        return onSaved();
      })
      .catch((e) => showBanner(e, true));

  if (data === null) return html`<div class="hint">reading ${project.label}…</div>`;
  const shown = matching(data.prompts.map((p) => ({ ...p, project: "" })), query);
  const unsaved = shown.filter((p) => !held.has(same(p.prompt)));
  return html`<${TextField} bare type="search" className="plib-search" label="search this project's prompts"
      placeholder=${`search ${project.label}'s prompts`} value=${query}
      onInput=${(e) => setQuery(e.currentTarget.value)} />
    <div class="plib-meta">
      <span class="hint">${data.count} saved in ${project.label}</span>
      <span class="grow"></span>
      <button type="button" class="btn tonal small" disabled=${unsaved.length === 0}
        onClick=${() => save(unsaved)}>save ${unsaved.length} to the library</button>
    </div>
    <div class="plib-list">
      ${data.count === 0 && html`<div class="hint">Nothing saved in ${project.label} yet. Prompts show up here once
        that project's prompts step has saved a batch.</div>`}
      ${data.count > 0 && shown.length === 0 && html`<div class="hint">No prompt matches “${query.trim()}”.</div>`}
      ${shown.map((p, i) => html`<div class="plib-item" key=${i}>
        <div class="plib-text">${p.prompt}</div>
        <div class="plib-meta">
          <span class="hint">${p.label}</span>
          <span class="grow"></span>
          ${held.has(same(p.prompt))
            ? html`<span class="hint plib-saved">in the library</span>`
            : html`<button type="button" class="btn tonal small" onClick=${() => save([p])}>save to library</button>`}
        </div>
      </div>`)}
    </div>`;
}

export function PromptsPlace() {
  const showBanner = useBanner();
  const [scope, setScope] = useState(() => (pref(SCOPE_PREF) === "project" ? "project" : "global"));
  const [tab, setTab] = useState("prompts");
  const [total, setTotal] = useState(0); // how many prompts the library holds, whatever the search shows
  const [revision, setRevision] = useState(0); // up whenever the library changed, so the pane asks again
  const [entries, setEntries] = useState([]); // all of them, only for the project view's "in the library"
  const [styles, setStyles] = useState([]);
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(() => pref(PROJECT_PREF, null));
  const loadSaved = () => {
    setRevision((n) => n + 1);
    return api.promptLibrary.search("", { limit: 1 }).then((d) => setTotal(d.total)).catch((e) => showBanner(e, true));
  };
  const loadStyles = () => api.promptLibrary.styles().then((d) => setStyles(d.styles)).catch((e) => showBanner(e, true));
  useEffect(() => {
    loadSaved();
    loadStyles();
    api.projects.list().then((d) => setProjects(d.entries)).catch((e) => showBanner(e, true));
  }, []);
  useEffect(() => {
    if (scope === "project") api.promptLibrary.list().then((d) => setEntries(d.entries)).catch((e) => showBanner(e, true));
  }, [scope, revision]);

  // The remembered project may be gone; fall back to the open one, then the first.
  const project = projects.find((p) => p.id === projectId)
    || projects.find((p) => p.is_active) || projects[0] || null;
  const pickScope = (next) => { setScope(next); setPref(SCOPE_PREF, next, { scope: "global" }); };
  const pickProject = (id) => { setProjectId(id); setPref(PROJECT_PREF, id, { scope: "global" }); };

  return html`<section class="plib-page" aria-label="saved prompts">
    <div class="plib-head">
      <span class="plib-title">prompts</span>
      <span class="hint mono">${scope === "global" ? `${total} saved` : ""}</span>
      <${Segmented} label="whose prompts" value=${scope} onChange=${pickScope}
        options=${[["global", "global"], ["project", "project"]]} />
      ${scope === "global" && html`<${Segmented} label="what to show" value=${tab} onChange=${setTab}
        options=${[["prompts", "prompts"], ["styles", `styles ${styles.length}`]]} />`}
      ${scope === "project" && project && html`<${Dropdown} label="project" value=${project.id}
        onChange=${(e) => pickProject(e.currentTarget.value)}
        options=${projects.map((p) => [p.id, p.label])} />`}
      <span class="grow"></span>
      <span class="hint">${scope === "global" ? "saved from any project, shared by all" : "what that project saved"}</span>
    </div>
    ${scope === "global"
      ? tab === "prompts"
        ? html`<${PromptsBrowser} revision=${revision} onChanged=${loadSaved} />`
        : html`<div class="plib-narrow"><${StylesPane} styles=${styles}
            onRemove=${(style) => api.promptLibrary.removeStyle(style.id).then(loadStyles).catch((e) => showBanner(e, true))} /></div>`
      : project
      ? html`<div class="plib-narrow"><${ProjectPane} project=${project} saved=${entries} onSaved=${loadSaved} /></div>`
      : html`<div class="hint">No projects yet. Open one from the projects place.</div>`}
  </section>`;
}
