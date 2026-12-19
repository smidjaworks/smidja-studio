// One prompt of the batch the prompts step writes (prompts.tsx), as a row of its table (prompts
// canvas 2026-10-31, P1B2): a box to select it, its number, label, the text on one line, its
// takes, where it stands, and its actions as icon buttons shown on the hovered row and the
// keyboard's. Enter or a click on it edits it in place (label, text, tags) under the row; the
// rewrite box and its refine loop sit under it too. A `<tbody>` each, so what opens under a row
// stays with it.
// What it does is the step's: `acts` hands over the step's handlers by name.

import { modelPrompt } from "../../lib/model_prompts.js";
import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { pad } from "../../lib/format.js";
import { Segmented, Check } from "../../ui/toggles.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { IconBookmark, IconCheck, IconCopy, IconRefine, IconRefresh, IconSparkles, IconTrash } from "../../ui/icons.js";
import { RowRender, RowTakes } from "../../shared/row_render.js";
import type { RowRenderState } from "../../shared/row_render.js";
import { AskField, PromptChat } from "../../shared/prompt_chat.js";
import { isBusy } from "../../state/refine.js";
import { RowSource } from "../clip_sources.js";
import type { PipelineShape } from "../clip_sources.js";
import { TagEditor } from "../../shared/tag_editor.js";
import { RefineOnRow } from "./refine_parts.js";
import type { RefineLoops, RefineSession } from "./refine_model.js";
import { SongEditor, SongLine } from "./prompt_song.js";
import { rowState, tagsOf } from "./prompts_model.js";
import type { BatchRow as Row } from "./prompts_model.js";

export { tagsOf } from "./prompts_model.js";

// The one-click nudges a row's rewrite offers, in the words the writer reads (nudge.*).
const QUICK_NUDGES = ["nudge.shorter", "nudge.pose", "nudge.detail", "nudge.element"];
const quickNudges = (): string[] => QUICK_NUDGES.map((id) => modelPrompt(id));
export const COLUMNS = 7;

// What a row does, by name: the step's handlers, each taking the row's place in the batch.
export type RowActs = {
  variationsOf: (at: number) => void;
  openRefine: (at: number) => void;
  keepOld: (at: number) => void;
  toggle: (at: number, key: "regen" | "culled") => void;
  editRow: (at: number, prompt: string, extra?: Partial<Row>) => void;
  tagRow: (at: number, change: (tags: string[]) => string[]) => void;
  applyEdited: (at: number, text: string) => void;
  rewrite: (at: number) => void;
  copyRow: (prompt: string) => void;
  saveToLibrary: (rows: Row[]) => unknown;
  removeRow: (at: number) => void;
  applyLoopProposal: (at: number, text: string) => void;
  choosePicture: (at: number) => void;
  select: (at: number, on: boolean) => void;
  startEdit: (at: number) => void;
  leaveEdit: (at: number, keep: boolean) => void;
  point: (at: number) => void;
};

type RowProps = {
  row: Row;
  at: number;
  rows: ReadonlyArray<Row>;
  loop: RefineSession | null;
  loops: RefineLoops;
  rr: RowRenderState;
  isMusic: boolean;
  shape: PipelineShape;
  isWriting: boolean;
  knownTags: ReadonlyArray<string>;
  target: string;
  rules: string;
  onGallery: () => void;
  acts: RowActs;
  isSelected: boolean;
  isCursor: boolean;
  isKept: boolean;
};

const isSongOf = (row: Row, isMusic: boolean): boolean => !!(isMusic || row.lyrics);
const hasRefined = (row: Row, loop: RefineSession | null): boolean =>
  !(loop && (isBusy(loop) || loop.unseen)) && !!(row.refine && row.refine.rounds.length > 0);

// What shows under a row's text: where it came from, rewriting, rewritten (and keep old), refined,
// a song's sections, a clip's picture.
function RowUnder({ row, at, rows, loop, isMusic, shape, isWriting, acts }: RowProps): JSX.Element | null {
  const isSong = isSongOf(row, isMusic);
  const isRefined = hasRefined(row, loop);
  if (!(row.origin || row.rewriting || (row.rewritten && row.old) || isRefined || row.source || (isSong && !row.editing))) return null;
  return <div class="prow-under">
    {row.origin && !row.rewritten && <><span class="newtag">{t("from assets")}</span><span class="hint">{row.origin}</span></>}
    {row.rewriting && <span class="hint">{t("rewriting…")}</span>}
    {row.rewritten && !row.rewriting && <span class="newtag">{t("rewritten")}</span>}
    {row.rewritten && row.old && <button type="button" class="btn text small" onClick={() => acts.keepOld(at)}>{t("keep old")}</button>}
    {isRefined && row.refine && <button type="button" class="btn text small" title={t("open the refine panel for this prompt")}
      onClick={() => acts.openRefine(at)}>{tn(row.refine.rounds.length, "refined · {n} round", "refined · {n} rounds")}</button>}
    {isSong && !row.editing && <SongLine lyrics={row.lyrics} />}
    {row.source && !row.editing && <RowSource source={row.source} rows={rows}
      used={shape.needsPicture} pipelineName={shape.preset && shape.preset.name.replace(/\.json$/, "")}
      disabled={isWriting} onChange={() => acts.choosePicture(at)} />}
  </div>;
}

// The row's icon buttons: render, refine, rewrite, variations, copy, save, keep or cull, remove.
function RowActions({ row, at, rr, isMusic, isWriting, acts }: RowProps): JSX.Element {
  return <td class="rowacts">
    <RowRender rr={rr} at={at} compact />
    {!isSongOf(row, isMusic) && <button type="button" class="icon-btn" title={t("refine this prompt: render it, see what came out, improve it")}
      aria-label={t("refine this prompt")} disabled={isWriting || !rr.isReady || rr.states[at].slot == null}
      onClick={() => acts.openRefine(at)}><IconRefine size="sm" /></button>}
    <button type="button" class="icon-btn" title={t("rewrite this prompt")} aria-label={t("rewrite this prompt")} disabled={isWriting}
      onClick={() => acts.toggle(at, "regen")}><IconRefresh size="sm" /></button>
    {(row.yours || row.from_library) && <button type="button" class="icon-btn" disabled={isWriting}
      title={t("write variations of this one")} aria-label={t("write variations of this one")}
      onClick={() => acts.variationsOf(at)}><IconSparkles size="sm" /></button>}
    <button type="button" class="icon-btn" title={t("copy")} aria-label={t("copy prompt {n}", { n: at + 1 })}
      onClick={() => acts.copyRow(row.prompt)}><IconCopy size="sm" /></button>
    <button type="button" class="icon-btn" title={t("add to saved prompts")} aria-label={t("add to saved prompts")}
      onClick={() => acts.saveToLibrary([row])}><IconBookmark size="sm" /></button>
    <button type="button" class={"icon-btn pkeep" + (row.culled ? "" : " kept")} title={t("keep / cull")}
      aria-label={row.culled ? t("keep this prompt") : t("cull this prompt")} aria-pressed={!row.culled}
      onClick={() => acts.toggle(at, "culled")}><IconCheck size="sm" /></button>
    <button type="button" class="icon-btn" title={t("remove this prompt")} aria-label={t("remove this prompt")}
      onClick={() => acts.removeRow(at)}><IconTrash size="sm" /></button>
  </td>;
}

function RowMain(props: RowProps): JSX.Element {
  const { row, at, rr, isMusic, isKept, onGallery, acts, isSelected } = props;
  const [stateId, stateText] = rowState(row, rr, at, isKept);
  return <tr class="prow-main">
    <td class="pt-sel"><Check ariaLabel={t("select prompt {n}", { n: at + 1 })} checked={isSelected}
      onChange={(event) => acts.select(at, (event.currentTarget as HTMLInputElement).checked)} /></td>
    <td class="pidx">{pad(at + 1)}</td>
    <td class="plabel" title={row.axes?.length ? row.axes.join(" · ") : undefined}>{row.label}</td>
    <td class="pt-text">
      <div class={"ptext" + (isSongOf(row, isMusic) ? " song-caption" : "")} title={row.prompt}
        onClick={() => !row.culled && !row.editing && acts.startEdit(at)}>{row.prompt}</div>
      <RowUnder {...props} />
    </td>
    <td class="pt-takes"><RowTakes rr={rr} at={at} onOpen={onGallery} compact /></td>
    <td class="pt-state">{stateId && <span class={"pstate " + stateId}>{stateText}</span>}</td>
    <RowActions {...props} />
  </tr>;
}

// The editor in place: label, the text (or a song's caption and lyrics), tags, and how to leave.
function RowEditor({ row, at, isMusic, knownTags, acts }: RowProps): JSX.Element {
  const handleKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); acts.leaveEdit(at, false); }
    else if (event.key === "Enter" && !event.shiftKey && !event.isComposing && (event.target as HTMLElement).tagName !== "INPUT") {
      event.preventDefault(); acts.leaveEdit(at, true);
    }
  };
  return <div class="peditor" role="group" aria-label={t("edit prompt {n}", { n: at + 1 })} onKeyDown={handleKeyDown}>
    <div class="peditor-fields">
      <label class="field peditor-label"><span>{t("label")}</span>
        <TextField bare ariaLabel={t("label")} value={row.label}
          onInput={(event) => acts.editRow(at, row.prompt, { label: event.currentTarget.value })} /></label>
      {isSongOf(row, isMusic)
        // Not a <label>: the song editor holds buttons, which a label would name and click.
        ? <div class="field peditor-text"><span>{t("prompt")}</span>
            <SongEditor caption={row.prompt} lyrics={row.lyrics}
              onCaption={(text) => acts.editRow(at, text)} onLyrics={(lyrics) => acts.editRow(at, row.prompt, { lyrics })} /></div>
        : <TextArea label={t("prompt")} ariaLabel={t("the prompt's text")} autoFocus value={row.prompt}
            onInput={(event) => acts.editRow(at, event.currentTarget.value)} />}
    </div>
    <TagEditor tags={tagsOf(row)} suggestions={knownTags}
      onAdd={(tag) => acts.tagRow(at, (tags) => [...tags, tag])}
      onRemove={(tag) => acts.tagRow(at, (tags) => tags.filter((x) => x !== tag))} />
    {(row.axes?.length ?? 0) > 0 && <div class="paxes">{row.axes.map((axis) => <span class="chip" key={axis}>{axis}</span>)}</div>}
    <div class="peditor-foot">
      <span class="mono">{t("{n} chars", { n: row.prompt.length })}</span>
      {row.old && <><span class="hint">· {t("an earlier version")}</span>
        <button type="button" class="btn text small" onClick={() => acts.keepOld(at)}>{t("keep old")}</button></>}
      <span class="hint">· <kbd>enter</kbd> {t("saves")} · <kbd>shift enter</kbd> {t("a new line")} · <kbd>esc</kbd> {t("leaves it as it was")}</span>
      <span class="grow"></span>
      <button type="button" class="btn text small" onClick={() => acts.leaveEdit(at, false)}>{t("cancel")}</button>
      <button type="button" class="btn tonal small" onClick={() => acts.leaveEdit(at, true)}>{t("done")}</button>
    </div>
  </div>;
}

// The rewrite box: a new variation (with what should change), or edit this one by talking to the writer.
function RowRewrite({ row, at, target, rules, isWriting, acts }: RowProps): JSX.Element {
  const cancel = <button type="button" class="btn text small" onClick={() => acts.toggle(at, "regen")}>{t("cancel")}</button>;
  return <div class="regen">
    <Segmented label={t("how to rewrite")} value={row.regenMode || "variation"}
      options={[["variation", t("new variation")], ["edit", t("edit this one")]]}
      onChange={(mode) => acts.editRow(at, row.prompt, { regenMode: mode })} />
    {row.regenMode === "edit"
      ? <><PromptChat key={row.rid} prompt={row.prompt} target={target} rules={rules.trim()}
            quick={quickNudges()} onUse={(text) => acts.applyEdited(at, text)}>
            {cancel}
          </PromptChat>
          <span class="hint">{t("Keeps your wording and changes only what you ask. Keep asking until it is right, then use it.")}</span></>
      : <><AskField label={t("what should change? (optional)")} value={row.nudge || ""}
            placeholder={t("no wings, a calmer pose")} onInput={(nudge) => acts.editRow(at, row.prompt, { nudge })}
            quick={quickNudges()} onQuick={(nudge) => acts.editRow(at, row.prompt, { nudge })}>
            {cancel}
            <button type="button" class="btn tonal small" disabled={isWriting}
              onClick={() => acts.rewrite(at)}>{t("rewrite this one")}</button>
          </AskField>
          <span class="hint">{t("Only this prompt changes. The writer sees the others so the new one stays distinct.")}</span></>}
  </div>;
}

// What opens under the row: the editor, its refine loop, the rewrite box.
function RowMore(props: RowProps): JSX.Element | null {
  const { row, at, loop, loops, acts } = props;
  if (!(row.editing || row.regen || loop)) return null;
  return <tr class="prow-more"><td colspan={COLUMNS}>
    {row.editing && <RowEditor {...props} />}
    {loop && !row.editing && <RefineOnRow loop={loop} job={loops.jobOf(loop)}
      onOpen={() => acts.openRefine(at)} onStop={() => loops.stop(loop)}
      onDismiss={() => loops.update(loop, { unseen: false })}
      onResume={() => loops.resume(loop)} onDiscard={() => loops.discard(loop)}
      onUse={(text) => acts.applyLoopProposal(at, text)} />}
    {row.regen && <RowRewrite {...props} />}
  </td></tr>;
}

export function BatchRow(props: RowProps): JSX.Element {
  const { row, at, acts, isSelected, isCursor } = props;
  return <tbody
    class={"prow" + (row.editing ? " editing" : "") + (row.culled ? " culled" : "")
      + (row.fresh ? " fresh" : "") + (row.rewriting ? " rewriting" : "") + (isSelected ? " selected" : "") + (isCursor ? " cursor" : "")}
    onMouseDown={() => acts.point(at)}>
    <RowMain {...props} />
    <RowMore {...props} />
  </tbody>;
}
