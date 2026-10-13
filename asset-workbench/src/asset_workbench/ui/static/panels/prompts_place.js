"use strict";

// The prompts place: what was saved from any project, to read, tag-filter and remove.
// It has no batch to insert into, so it is the drawer on the prompts step without its
// insert and replace; the same panes, so the two never drift apart.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { PromptsPane, StylesPane } from "../shared/prompt_panes.js";
import * as api from "../lib/api.js";

export function PromptsPlace() {
  const showBanner = useBanner();
  const [tab, setTab] = useState("prompts");
  const [entries, setEntries] = useState([]);
  const [styles, setStyles] = useState([]);
  const loadSaved = () => api.promptLibrary.list().then((d) => setEntries(d.entries)).catch((e) => showBanner(e, true));
  const loadStyles = () => api.promptLibrary.styles().then((d) => setStyles(d.styles)).catch((e) => showBanner(e, true));
  useEffect(() => { loadSaved(); loadStyles(); }, []);

  const tabButton = (id, label, count) => html`<button type="button" role="tab" aria-selected=${tab === id}
    class=${"fchip" + (tab === id ? " on" : "")} onClick=${() => setTab(id)}>${label} <span class="mono">${count}</span></button>`;
  return html`<section class="plib plib-page" aria-label="saved prompts">
    <div class="plib-head">
      <span class="plib-title">prompts</span>
      <span class="hint">saved from any project</span>
    </div>
    <div class="plib-tabs" role="tablist">${tabButton("prompts", "prompts", entries.length)}${tabButton("styles", "styles", styles.length)}</div>
    ${tab === "prompts"
      ? html`<${PromptsPane} entries=${entries}
          onRemove=${(entry) => api.promptLibrary.remove(entry.id).then(loadSaved).catch((e) => showBanner(e, true))}
          onUntag=${(entry, tag) => api.promptLibrary.tag(entry.id, { remove_tags: [tag] }).then(loadSaved).catch((e) => showBanner(e, true))} />`
      : html`<${StylesPane} styles=${styles}
          onRemove=${(style) => api.promptLibrary.removeStyle(style.id).then(loadStyles).catch((e) => showBanner(e, true))} />`}
  </section>`;
}
