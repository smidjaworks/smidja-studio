"use strict";

// One prompt of the batch the prompts step writes (prompts.js): its label and tags, its text (a
// click edits it), what it was made from, its refine loop and renders, the rewrite box, and the
// actions down its right.
// What it does is the step's: `acts` hands over the step's handlers by name.

import { html } from "../lib/html.js";
import { pad, plural } from "../lib/format.js";
import { Segmented } from "../ui/toggles.js";
import { IconBookmark, IconCheck, IconCopy, IconPencil, IconRefine, IconRefresh, IconTrash } from "../ui/icons.js";
import { TagEditor } from "../shared/marks.js";
import { RowRender, RowTakes } from "../shared/row_render.js";
import { AskField, PromptChat } from "../shared/prompt_chat.js";
import { RefineOnRow } from "./refine_panel.js";
import { isBusy } from "../state/refine.js";
import { RowSource } from "./clip_sources.js";
import { SongEditor, SongLine } from "./prompt_song.js";

const QUICK_NUDGES = ["shorter", "different pose", "more detail", "change the element"];
export const tagsOf = (row) => row.tags || [];

export function BatchRow({ row, i, rows, loop, loops, rr, music, shape, writing, knownTags, target, rules, onGallery, acts }) {
  const { variationsOf, openRefine, keepOld, toggle, editRow, tagRow, useEdited, rewrite, copyRow, saveToLibrary, removeRow, useLoopProposal, choosePicture } = acts;
  return html`<div
    class=${"prow" + (row.editing ? " editing" : "") + (row.culled ? " culled" : "")
      + (row.fresh ? " fresh" : "") + (row.rewriting ? " rewriting" : "")}>
    <div class="pidx">${pad(i + 1)}</div>
    <div class="pbody">
      <div class="phead"><span class="plabel">${row.label}</span>
        ${row.yours && html`<span class="yourtag">yours</span>`}
        ${row.from_library && html`<span class="yourtag" title="from saved prompts; variations written from it are filed under it">from saved prompts</span>`}
        ${(row.yours || row.from_library) && html`<button class="btn text small" disabled=${writing}
          onClick=${() => variationsOf(i)}>write variations of this one</button>`}
        ${!(loop && (isBusy(loop) || loop.unseen)) && row.refine && row.refine.rounds.length > 0 && html`<button class="btn text small"
          title="open the refine panel for this prompt" onClick=${() => openRefine(i)}>refined · ${plural(row.refine.rounds.length, "round")}</button>`}
        ${row.rewriting && html`<span class="hint">rewriting…</span>`}
        ${row.fresh && !row.rewriting && html`<span class="newtag">${row.rewritten ? "rewritten" : "new"}</span>`}
        ${row.rewritten && row.old && html`<button class="btn text small"
          onClick=${() => keepOld(i)}>keep old</button>`}</div>
      <div class=${"ptext" + (music || row.lyrics ? " song-caption" : "")}
        onClick=${() => !row.culled && toggle(i, "editing")}>${row.prompt}</div>
      ${(music || row.lyrics) && !row.editing && html`<${SongLine} lyrics=${row.lyrics} />`}
      ${row.source && !row.editing && html`<${RowSource} source=${row.source} rows=${rows}
        used=${shape.needsPicture} pipelineName=${shape.preset && shape.preset.name.replace(/\.json$/, "")}
        disabled=${writing} onChange=${() => choosePicture(i)} />`}
      ${!row.editing && tagsOf(row).length > 0 && html`<div class="tag-row">
        ${tagsOf(row).map((tag) => html`<span class="tag-chip" key=${tag}>${tag}</span>`)}</div>`}
      ${loop && !row.editing && html`<${RefineOnRow} s=${loop} job=${loops.jobOf(loop)}
        onOpen=${() => openRefine(i)} onStop=${() => loops.stop(loop)}
        onDismiss=${() => loops.update(loop, { unseen: false })}
        onResume=${() => loops.resume(loop)} onDiscard=${() => loops.discard(loop)}
        onUse=${(text) => useLoopProposal(i, text)} />`}
      ${!row.editing && html`<${RowTakes} rr=${rr} at=${i} onOpen=${onGallery} />`}
      <div class="peditor">
        ${music || row.lyrics
          ? html`<${SongEditor} caption=${row.prompt} lyrics=${row.lyrics}
              onCaption=${(text) => editRow(i, text)} onLyrics=${(lyrics) => editRow(i, row.prompt, { lyrics })} />`
          : html`<textarea value=${row.prompt} onInput=${(e) => editRow(i, e.target.value)}></textarea>`}
        <${TagEditor} tags=${tagsOf(row)} suggestions=${knownTags}
          onAdd=${(tag) => tagRow(i, (tags) => [...tags, tag])}
          onRemove=${(tag) => tagRow(i, (tags) => tags.filter((t) => t !== tag))} />
        <div class="peditor-foot">
          <span class="mono">${row.prompt.length} chars</span>
          <span class="grow"></span>
          <button class="btn tonal small" onClick=${() => toggle(i, "editing")}>done</button>
        </div>
      </div>
      ${row.regen && html`<div class="regen">
        <${Segmented} label="how to rewrite" value=${row.regenMode || "variation"}
          options=${[["variation", "new variation"], ["edit", "edit this one"]]}
          onChange=${(mode) => editRow(i, row.prompt, { regenMode: mode })} />
        ${row.regenMode === "edit"
          ? html`<${PromptChat} key=${row.rid} prompt=${row.prompt} target=${target} rules=${rules.trim()}
              quick=${QUICK_NUDGES} onUse=${(text) => useEdited(i, text)}>
              <button type="button" class="btn text small" onClick=${() => toggle(i, "regen")}>cancel</button>
            <//>
            <span class="hint">Keeps your wording and changes only what you ask. Keep asking until it is right, then use it.</span>`
          : html`<${AskField} label="what should change? (optional)" value=${row.nudge || ""}
          placeholder="no wings, a calmer pose" onInput=${(nudge) => editRow(i, row.prompt, { nudge })}
          quick=${QUICK_NUDGES} onQuick=${(nudge) => editRow(i, row.prompt, { nudge })}>
          <button type="button" class="btn text small" onClick=${() => toggle(i, "regen")}>cancel</button>
          <button type="button" class="btn filled small" disabled=${writing}
            onClick=${() => rewrite(i)}>rewrite this one</button>
        <//>
        <span class="hint">Only this prompt changes. The writer sees the others so the new one stays distinct.</span>`}
      </div>`}
      ${row.axes?.length
        ? html`<div class="paxes">${row.axes.map((a) => html`<span class="chip">${a}</span>`)}</div>`
        : ""}
    </div>
    <div class="rowacts">
      <${RowRender} rr=${rr} at=${i} />
      <button class="icon-btn" title="edit" onClick=${() => toggle(i, "editing")}>
        <${IconPencil} size="md" /></button>
      <button class="icon-btn" title="copy" onClick=${() => copyRow(row.prompt)}>
        <${IconCopy} size="md" /></button>
      <button class="icon-btn" title="add to saved prompts" aria-label="add to saved prompts"
        onClick=${() => saveToLibrary([row])}><${IconBookmark} size="md" /></button>
      <button class="icon-btn" title="rewrite this prompt" disabled=${writing}
        onClick=${() => toggle(i, "regen")}><${IconRefresh} size="md" /></button>
      ${!(music || row.lyrics) && html`<button class="icon-btn" title="refine this prompt: render it, see what came out, improve it"
        aria-label="refine this prompt" disabled=${writing || !rr.ready || rr.states[i].slot == null}
        onClick=${() => openRefine(i)}><${IconRefine} size="md" /></button>`}
      <button class=${"keep" + (row.culled ? " off" : "")} title="keep / cull"
        onClick=${() => toggle(i, "culled")}>
        <${IconCheck} size="sm" /><span>${row.culled ? "culled" : "keep"}</span></button>
      <button class="icon-btn" title="remove this prompt" aria-label="remove this prompt" onClick=${() => removeRow(i)}>
        <${IconTrash} size="md" /></button>
    </div>
  </div>`;
}
