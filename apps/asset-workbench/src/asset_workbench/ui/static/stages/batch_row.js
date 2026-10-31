"use strict";

// One prompt of the batch the prompts step writes (prompts.js), as a row of its table (prompts
// canvas 2026-10-31, P1B2): a box to select it, its number, label, the text on one line, its
// takes, where it stands, and its actions as icon buttons shown on the hovered row and the
// keyboard's. Enter or a click on it edits it in place (label, text, tags) under the row; the
// rewrite box and its refine loop sit under it too. A `<tbody>` each, so what opens under a row
// stays with it.
// What it does is the step's: `acts` hands over the step's handlers by name.

import { html } from "../lib/html.js";
import { t } from "../lib/i18n.js";
import { pad, plural } from "../lib/format.js";
import { Segmented, Check } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { IconBookmark, IconCheck, IconCopy, IconRefine, IconRefresh, IconSparkles, IconTrash } from "../ui/icons.js";
import { TagEditor } from "../shared/marks.js";
import { RowRender, RowTakes, renderStateOf } from "../shared/row_render.js";
import { AskField, PromptChat } from "../shared/prompt_chat.js";
import { RefineOnRow } from "./refine_panel.js";
import { isBusy } from "../state/refine.js";
import { RowSource } from "./clip_sources.js";
import { SongEditor, SongLine } from "./prompt_song.js";

const QUICK_NUDGES = ["shorter", "different pose", "more detail", "change the element"];
export const tagsOf = (row) => row.tags || [];
export const COLUMNS = 7;

// Where a row stands, for the state column: culled, kept (a render of it was kept in assets),
// rendered (or edited since), being rewritten, new, yours, from saved prompts; null for none.
export function rowState(row, rr, i, kept) {
  if (row.culled) return ["culled", t("culled")];
  if (row.rewriting) return ["busy", t("rewriting…")];
  if (kept) return ["kept", t("kept")];
  const rendered = renderStateOf(rr, i);
  if (rendered === "current") return ["rendered", t("rendered")];
  if (rendered === "edited") return ["edited", t("edited")];
  if (row.fresh) return ["new", row.rewritten ? t("rewritten") : t("new")];
  if (row.yours) return ["yours", t("yours")];
  if (row.from_library) return ["saved", t("saved")];
  return [null, ""];
}

export function BatchRow({
  row, i, rows, loop, loops, rr, music, shape, writing, knownTags, target, rules, onGallery, acts,
  selected, cursor, kept,
}) {
  const {
    variationsOf, openRefine, keepOld, toggle, editRow, tagRow, useEdited, rewrite, copyRow, saveToLibrary, removeRow,
    useLoopProposal, choosePicture, select, startEdit, leaveEdit, point,
  } = acts;
  const [stateId, stateText] = rowState(row, rr, i, kept);
  const song = music || row.lyrics;
  const refined = !(loop && (isBusy(loop) || loop.unseen)) && row.refine && row.refine.rounds.length > 0;
  const under = row.rewriting || (row.rewritten && row.old) || refined || row.source || (song && !row.editing);
  const editKeys = (e) => {
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); leaveEdit(i, false); }
    else if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.target.tagName !== "INPUT") {
      e.preventDefault(); leaveEdit(i, true);
    }
  };
  return html`<tbody
    class=${"prow" + (row.editing ? " editing" : "") + (row.culled ? " culled" : "")
      + (row.fresh ? " fresh" : "") + (row.rewriting ? " rewriting" : "") + (selected ? " selected" : "") + (cursor ? " cursor" : "")}
    onMouseDown=${() => point(i)}>
    <tr class="prow-main">
      <td class="pt-sel"><${Check} ariaLabel=${t("select prompt {n}", { n: i + 1 })} checked=${selected}
        onChange=${(e) => select(i, e.currentTarget.checked)} /></td>
      <td class="pidx">${pad(i + 1)}</td>
      <td class="plabel" title=${row.axes?.length ? row.axes.join(" · ") : undefined}>${row.label}</td>
      <td class="pt-text">
        <div class=${"ptext" + (song ? " song-caption" : "")} title=${row.prompt}
          onClick=${() => !row.culled && !row.editing && startEdit(i)}>${row.prompt}</div>
        ${under && html`<div class="prow-under">
          ${row.rewriting && html`<span class="hint">${t("rewriting…")}</span>`}
          ${row.rewritten && !row.rewriting && html`<span class="newtag">${t("rewritten")}</span>`}
          ${row.rewritten && row.old && html`<button type="button" class="btn text small" onClick=${() => keepOld(i)}>keep old</button>`}
          ${refined && html`<button type="button" class="btn text small" title="open the refine panel for this prompt"
            onClick=${() => openRefine(i)}>refined · ${plural(row.refine.rounds.length, "round")}</button>`}
          ${song && !row.editing && html`<${SongLine} lyrics=${row.lyrics} />`}
          ${row.source && !row.editing && html`<${RowSource} source=${row.source} rows=${rows}
            used=${shape.needsPicture} pipelineName=${shape.preset && shape.preset.name.replace(/\.json$/, "")}
            disabled=${writing} onChange=${() => choosePicture(i)} />`}
        </div>`}
      </td>
      <td class="pt-takes"><${RowTakes} rr=${rr} at=${i} onOpen=${onGallery} compact /></td>
      <td class="pt-state">${stateId && html`<span class=${"pstate " + stateId}>${stateText}</span>`}</td>
      <td class="rowacts">
        <${RowRender} rr=${rr} at=${i} compact />
        ${!song && html`<button type="button" class="icon-btn" title="refine this prompt: render it, see what came out, improve it"
          aria-label="refine this prompt" disabled=${writing || !rr.ready || rr.states[i].slot == null}
          onClick=${() => openRefine(i)}><${IconRefine} size="sm" /></button>`}
        <button type="button" class="icon-btn" title="rewrite this prompt" aria-label="rewrite this prompt" disabled=${writing}
          onClick=${() => toggle(i, "regen")}><${IconRefresh} size="sm" /></button>
        ${(row.yours || row.from_library) && html`<button type="button" class="icon-btn" disabled=${writing}
          title=${t("write variations of this one")} aria-label=${t("write variations of this one")}
          onClick=${() => variationsOf(i)}><${IconSparkles} size="sm" /></button>`}
        <button type="button" class="icon-btn" title="copy" aria-label=${t("copy prompt {n}", { n: i + 1 })}
          onClick=${() => copyRow(row.prompt)}><${IconCopy} size="sm" /></button>
        <button type="button" class="icon-btn" title="add to saved prompts" aria-label="add to saved prompts"
          onClick=${() => saveToLibrary([row])}><${IconBookmark} size="sm" /></button>
        <button type="button" class=${"icon-btn pkeep" + (row.culled ? "" : " kept")} title="keep / cull"
          aria-label=${row.culled ? t("keep this prompt") : t("cull this prompt")} aria-pressed=${!row.culled}
          onClick=${() => toggle(i, "culled")}><${IconCheck} size="sm" /></button>
        <button type="button" class="icon-btn" title="remove this prompt" aria-label="remove this prompt"
          onClick=${() => removeRow(i)}><${IconTrash} size="sm" /></button>
      </td>
    </tr>
    ${(row.editing || row.regen || loop) && html`<tr class="prow-more"><td colspan=${COLUMNS}>
      ${row.editing && html`<div class="peditor" role="group" aria-label=${t("edit prompt {n}", { n: i + 1 })} onKeyDown=${editKeys}>
        <div class="peditor-fields">
          <label class="field peditor-label"><span>${t("label")}</span>
            <${TextField} bare ariaLabel=${t("label")} value=${row.label}
              onInput=${(e) => editRow(i, row.prompt, { label: e.currentTarget.value })} /></label>
          ${song
            // Not a <label>: the song editor holds buttons, which a label would name and click.
            ? html`<div class="field peditor-text"><span>${t("prompt")}</span>
                <${SongEditor} caption=${row.prompt} lyrics=${row.lyrics}
                  onCaption=${(text) => editRow(i, text)} onLyrics=${(lyrics) => editRow(i, row.prompt, { lyrics })} /></div>`
            : html`<label class="field peditor-text"><span>${t("prompt")}</span>
                <textarea autofocus aria-label=${t("the prompt's text")} value=${row.prompt}
                  onInput=${(e) => editRow(i, e.target.value)}></textarea></label>`}
        </div>
        <${TagEditor} tags=${tagsOf(row)} suggestions=${knownTags}
          onAdd=${(tag) => tagRow(i, (tags) => [...tags, tag])}
          onRemove=${(tag) => tagRow(i, (tags) => tags.filter((x) => x !== tag))} />
        ${row.axes?.length > 0 && html`<div class="paxes">${row.axes.map((a) => html`<span class="chip" key=${a}>${a}</span>`)}</div>`}
        <div class="peditor-foot">
          <span class="mono">${row.prompt.length} chars</span>
          ${row.old && html`<span class="hint">· ${t("an earlier version")}</span>
            <button type="button" class="btn text small" onClick=${() => keepOld(i)}>keep old</button>`}
          <span class="hint">· <kbd>Enter</kbd> ${t("saves")} · <kbd>Shift Enter</kbd> ${t("a new line")} · <kbd>Esc</kbd> ${t("leaves it as it was")}</span>
          <span class="grow"></span>
          <button type="button" class="btn text small" onClick=${() => leaveEdit(i, false)}>${t("cancel")}</button>
          <button type="button" class="btn tonal small" onClick=${() => leaveEdit(i, true)}>${t("done")}</button>
        </div>
      </div>`}
      ${loop && !row.editing && html`<${RefineOnRow} s=${loop} job=${loops.jobOf(loop)}
        onOpen=${() => openRefine(i)} onStop=${() => loops.stop(loop)}
        onDismiss=${() => loops.update(loop, { unseen: false })}
        onResume=${() => loops.resume(loop)} onDiscard=${() => loops.discard(loop)}
        onUse=${(text) => useLoopProposal(i, text)} />`}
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
          <button type="button" class="btn tonal small" disabled=${writing}
            onClick=${() => rewrite(i)}>rewrite this one</button>
        <//>
        <span class="hint">Only this prompt changes. The writer sees the others so the new one stays distinct.</span>`}
      </div>`}
    </td></tr>`}
  </tbody>`;
}
