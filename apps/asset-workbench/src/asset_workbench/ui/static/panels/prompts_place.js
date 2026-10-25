"use strict";

// The prompts place: the open game's saved prompts, and its styles. It has no batch to put a
// prompt into, so the list is the drawer on the prompts step without its insert and replace.
// Each game keeps its own list; "copy from another game…" brings prompts over (canvas
// 2026-10-24, S3).

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/components.js";
import { StylesPane } from "../shared/prompt_panes.js";
import { CopyFromGame } from "../shared/copy_from_game.js";
import { PromptsBrowser } from "./prompts_browser.js";
import * as api from "../lib/api.js";
import { PageHead } from "../ui/page_head.js";

export function PromptsPlace({ game }) {
  const showBanner = useBanner();
  const [tab, setTab] = useState("prompts");
  const [total, setTotal] = useState(0); // how many prompts the library holds, whatever the search shows
  const [revision, setRevision] = useState(0); // up whenever the library changed, so the pane asks again
  const [styles, setStyles] = useState([]);
  const [copying, setCopying] = useState(false);
  const loadSaved = () => {
    setRevision((n) => n + 1);
    return api.promptLibrary.search("", { limit: 1 }).then((d) => setTotal(d.total)).catch((e) => showBanner.error(e));
  };
  const loadStyles = () => api.promptLibrary.styles().then((d) => setStyles(d.styles)).catch((e) => showBanner.error(e));
  useEffect(() => {
    loadSaved();
    loadStyles();
  }, []);

  return html`<section class="plib-page" aria-label="saved prompts">
    <${PageHead} title="prompts" count=${`${total} saved`} hint=${`saved in ${game || "this game"}`}>
      <${Segmented} label="what to show" value=${tab} onChange=${setTab}
        options=${[["prompts", "prompts"], ["styles", `styles ${styles.length}`]]} />
      <button type="button" class="btn tonal small" onClick=${() => setCopying(true)}>copy from another game…</button>
    <//>
    ${tab === "prompts"
      ? html`<${PromptsBrowser} revision=${revision} onChanged=${loadSaved} />`
      : html`<div class="plib-narrow"><${StylesPane} styles=${styles}
          onRemove=${(style) => api.promptLibrary.removeStyle(style.id).then(loadStyles).catch((e) => showBanner.error(e))} /></div>`}
    ${copying && html`<${CopyFromGame} kind="prompts" onCopied=${loadSaved} onClose=${() => setCopying(false)} />`}
  </section>`;
}
