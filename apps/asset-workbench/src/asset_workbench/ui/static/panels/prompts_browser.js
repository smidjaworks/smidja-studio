"use strict";

// The saved prompts on the prompts place: a list on the left, the picked prompt on the right with its
// text, tags, versions and variations. The drawer on the prompts step keeps its own panes
// (shared/prompt_panes.tsx); this one has no batch to put a prompt into, so it is for reading,
// keeping tidy and writing variations from.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { hashParams } from "../lib/route.js";
import * as api from "../lib/api.js";
import { copyText } from "../lib/download.js";
import { useBanner } from "../ui/banner.js";
import { Chip } from "../ui/chip.js";
import { IconBookmark, IconCopy, IconPencil } from "../ui/icons.js";
import {
  PromptDiff,
  PromptSearch,
  PromptText,
  SearchEmpty,
  ShowMore,
  VersionList,
  savedOn,
  usePromptSearch,
  usePromptVersions,
} from "../shared/prompt_parts.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptyState } from "../ui/empty.js";
import { PageHead } from "../ui/page_head.js";
import { PromptRow } from "../shared/prompt_row.js";
import { ItemMenu } from "../shared/item_menu.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { TagEditor } from "../shared/tag_editor.js";

const nameOf = (entry) => entry.label || entry.prompt.slice(0, 40);
const history = (entry) =>
  [entry.variations > 0 && `${entry.variations} var`, entry.versions > 0 && `v${entry.versions + 1}`].filter(Boolean).join(" · ");

export function PromptsBrowser({ revision, onChanged }) {
  const search = usePromptSearch({ revision, prefKey: "prompts_place.query" });
  // The prompt the address names (the ctrl+K palette opens one so), else none yet.
  const [pickedId, setPickedId] = useState(() => hashParams().item ?? null);
  const changed = () => { search.changed(); onChanged(); };
  const { entries } = search;
  // The prompt open on the right: the one picked, else the first the list shows.
  const picked = entries.find((e) => e.id === pickedId) || entries[0] || null;

  return html`<div class="pbrowse">
    <div class="pbrowse-list">
      <${PromptSearch} search=${search} />
      <div class="pbrowse-items" role="listbox" aria-label="saved prompts">
        <${SearchEmpty} search=${search} />
        ${entries.map((entry) => html`<${PromptRow} key=${entry.id} className="pitem" render=${entry.render}
          title=${nameOf(entry)} text=${entry.prompt} meta=${history(entry)}
          selected=${!!picked && picked.id === entry.id} onPick=${() => setPickedId(entry.id)} />`)}
        <${ShowMore} search=${search} />
      </div>
    </div>
    ${picked
      ? html`<${PromptDetail} key=${picked.id} entry=${picked} facets=${search.facets} revision=${revision + search.tick}
          onChanged=${changed} onPick=${setPickedId} />`
      : html`<div class="pdetail pdetail-empty"><${EmptyState} icon=${IconBookmark} title="no prompt picked">Pick a saved
          prompt to see its text, versions and variations.<//></div>`}
  </div>`;
}

function PromptDetail({ entry, facets, revision, onChanged, onPick }) {
  const showBanner = useBanner();
  const fail = (e) => showBanner.error(e);
  const [draft, setDraft] = useState(null); // the text being edited, or null
  const [gone, setGone] = useState(false); // removed: its versions are no longer asked for
  const [asking, setAsking] = useState(false);
  const v = usePromptVersions(entry, { deps: [entry.prompt, revision], skip: gone, onRestored: onChanged });

  const [kids] = useAnswer(() => (gone ? null : api.promptLibrary.search("", { parent: entry.id }).then((d) => d.entries)),
    [entry.id, entry.prompt, revision, gone], { initial: [], onError: fail });

  const versions = v.versions || [];
  const tags = entry.tags || [];
  const retag = (change) => api.promptLibrary.tag(entry.id, change).then(onChanged).catch(fail);
  const remove = () => { setGone(true); return api.promptLibrary.remove(entry.id).then(onChanged).catch((e) => { setGone(false); fail(e); }); };
  const makeRoot = () => api.promptLibrary.setParent(entry.id, null).then(onChanged).catch(fail);

  return html`<section class="pdetail" aria-label=${"saved prompt " + nameOf(entry)}>
    <${PageHead} className="pdetail-head" title=${nameOf(entry)}
      hint=${`${entry.project || ""}${entry.project ? " · " : ""}saved ${savedOn(entry.created)}`}>
      <button type="button" class="icon-btn" aria-label="copy the prompt" title="copy"
        onClick=${() => copyText(entry.prompt).then((ok) => ok && showBanner.done("prompt copied"))}><${IconCopy} size="md" /></button>
      <button type="button" class="icon-btn" aria-label="edit the text" title="edit; the old text is kept as a version"
        onClick=${() => setDraft(entry.prompt)}><${IconPencil} size="md" /></button>
      <${ItemMenu} label=${"more for " + nameOf(entry)} onRemove=${() => setAsking(true)} />
    <//>
    ${asking && html`<${RemoveDialog} what="this saved prompt" kind="prompt" stays="Renders made from it stay."
      onConfirm=${remove} onClose=${() => setAsking(false)} />`}
    ${entry.parent_id && html`<div class="hint">a variation of another saved prompt ·
      <${Chip} onClick=${makeRoot}>make it a prompt of its own<//></div>`}

    <${PromptText} entry=${entry} draft=${draft} setDraft=${setDraft} onSaved=${onChanged} className="pdetail-text" rows="4" chat=${true} />

    <${TagEditor} tags=${tags} suggestions=${facets.tags.map(([tag]) => tag)}
      onAdd=${(tag) => retag({ add_tags: [tag] })} onRemove=${(tag) => retag({ remove_tags: [tag] })} />

    <div class="pdetail-cols">
      <div>
        <div class="cap">versions</div>
        ${versions.length <= 1 && html`<div class="hint">One text so far. Editing keeps the old one here.</div>`}
        ${versions.length > 1 && html`<${VersionList} versionPick=${v} line=${true} />
        ${v.chosen && !v.chosen.current && html`<${PromptDiff} before=${v.chosen.prompt} after=${v.now.prompt} className="pdiff" />
        <div class="plib-meta"><button type="button" class="btn tonal small" onClick=${v.restore}>restore this version</button></div>`}`}
      </div>
      <div>
        <div class="cap">variations ${kids.length > 0 && html`<span class="mono">${kids.length}</span>`}</div>
        ${kids.length === 0 && html`<${EmptyState} inline icon=${IconCopy} title="no variations">Write variations of it on the
          prompts step, or file another saved prompt here.<//>`}
        <div class="pkids">
          ${kids.map((kid) => html`<${PromptRow} key=${kid.id} className="pitem" role=${null} render=${kid.render}
            title=${nameOf(kid)} text=${kid.prompt} onPick=${() => onPick(kid.id)} />`)}
        </div>
      </div>
    </div>
  </section>`;
}
