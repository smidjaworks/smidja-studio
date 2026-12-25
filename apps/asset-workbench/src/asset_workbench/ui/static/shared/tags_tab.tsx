// The game place's tags tab (tags canvas 2026-10-31, board 10): the open game's one vocabulary of
// tags, a row each, drawn like the pipelines tab. How many catalog items, assets, saved prompts and
// renders carry each tag; the old spellings kept for it ("also written as"); and the tags that
// look alike (pixel-art, pixelart, pixel art), offered for a merge or kept apart with *not the
// same*. Rename and merge rewrite the tag on everything and keep the old spelling, so typed later
// it saves as the kept tag; remove takes it off everything. *show in assets →* opens the assets
// on the tag. What it shows of the vocabulary is tags_tab_model.ts's.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { t, tn, tw } from "../lib/i18n.js";
import { unreadOf, useAnswer } from "../lib/hooks.js";
import { useBanner } from "../ui/banner.js";
import { useAction } from "../ui/action.js";
import type { Action } from "../ui/action.js";
import { Segmented, counted } from "../ui/toggles.js";
import { TextField } from "../ui/fields.js";
import { SelectBox } from "../ui/select.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { IconPlus, IconSearch } from "../ui/icons.js";
import { CouldNotLoad, EmptyState, Loading, NoMatch } from "../ui/empty.js";
import { NameDialog } from "./name_dialog.js";
import { RemoveDialog } from "./remove_dialog.js";
import { readVocabulary, setVocabulary, useVocabulary } from "./tag_vocab.js";
import { SHOWS, STORES, assetsHref, carriedBy, itemsOf, lookAlikes, shownRows, showCounts } from "./tags_tab_model.js";
import type { TagChange, TagRow, TagShow, Vocabulary } from "./tags_tab_model.js";
import { MAX_TAG_LENGTH } from "./tag_editor.js";


// What is being asked about: a new tag, or one row's rename, merge or removal.
type Asking = { kind: "new" } | { kind: "rename" | "merge" | "remove"; row: TagRow };

// The vocabulary every tag editor shares, read afresh as the tab opens, and the changes that
// rewrite it (each toasts what it did).
function useTags() {
  const showBanner = useBanner();
  const vocabulary = useVocabulary();
  const took = <T extends Vocabulary>(answer: T): T => { setVocabulary(answer); return answer; };
  // The tab says a failed first read itself; one over tags already shown is a toast.
  const read = useAnswer(readVocabulary, [], { onError: (error) => { if (vocabulary !== null) showBanner.error(error); } });
  const said = (answer: TagChange, sentence: string) => { took(answer); showBanner.done(sentence); };
  return {
    vocabulary, unread: unreadOf(read), took,
    rename: (row: TagRow, to: string) => api.tags.rename(row.tag, to).then((answer) =>
      said(answer, t("renamed {tag} to {to} on {items}", { tag: row.tag, to: answer.done.tag, items: itemsOf(answer) }))),
    merge: (tags: string[], into: string) => api.tags.merge(tags, into).then((answer) =>
      said(answer, t("merged {tags} into {into} on {items}", { tags, into, items: itemsOf(answer) }))),
    remove: (row: TagRow) => api.tags.remove(row.tag).then((answer) => said(answer, t("removed {tag}", { tag: row.tag }))),
    make: (tag: string) => api.tags.make(tag).then((answer) => said(answer, t("{tag} is a tag of this game now", { tag: answer.done.tag }))),
  };
}

type TagsToolsProps = {
  query: string; onQuery: (query: string) => void; show: TagShow; onShow: (show: TagShow) => void;
  counts: Record<TagShow, number>; onNew: () => void;
};

// The search, the show (all, look alike, used once) and the new tag button.
function TagsTools({ query, onQuery, show, onShow, counts, onNew }: TagsToolsProps): JSX.Element {
  return <div class="game-tab-tools row gap-10">
    <TextField bare type="search" className="fbar-search tags-search" label={t("search tags")}
      placeholder={t("search tags")} value={query} onInput={(event) => onQuery(event.currentTarget.value)} />
    <Segmented label={t("show")} value={show} onChange={onShow}
      options={SHOWS.map(([id, label]) => ({ value: id, label: counted(tw(label), counts[id]) }))} />
    <span class="grow"></span>
    <button type="button" class="btn filled small" onClick={onNew}>
      <IconPlus size="sm" /> {t("new tag…")}</button>
  </div>;
}

type TagRowProps = {
  row: TagRow; others: string[] | undefined; canMerge: boolean; quickMerge: Action; apart: Action;
  onMergeGroup: () => void; onKeepApart: () => void; onAsk: (kind: "rename" | "merge" | "remove") => void;
};

// One tag: its look-alikes or old spellings, its counts, and what can be done with it.
function TagLine({ row, others, canMerge, quickMerge, apart, onMergeGroup, onKeepApart, onAsk }: TagRowProps): JSX.Element {
  return <tr>
    <th scope="row">{row.tag}</th>
    <td>{others
      ? <span class="badge warn" title={t("{tags} are used as their own tags", { tags: others })}>{tn(others.length, "{n} looks alike", "{n} look alike")}</span>
      : <span class="hint">{row.aliases.length ? row.aliases.join(", ") : "–"}</span>}</td>
    {STORES.map(([id]) => <td class="mono" key={id}>{row[id]}</td>)}
    <td class="pipes-actions">
      {others && <><button type="button" class="btn tonal small" disabled={quickMerge.busy}
        onClick={onMergeGroup}>{tn(others.length, "merge {n} into {tag}", "merge {n} into {tag}", { tag: row.tag })}</button>
        <button type="button" class="btn text small" disabled={apart.busy} onClick={onKeepApart}>{t("not the same")}</button></>}
      <button type="button" class="btn text small" onClick={() => onAsk("rename")}>{t("rename…")}</button>
      {canMerge && <button type="button" class="btn text small" onClick={() => onAsk("merge")}>{t("merge into…")}</button>}
      {row.assets > 0 && <a class="btn text small" href={assetsHref(row.tag)}>{t("show in assets →")}</a>}
      <button type="button" class="btn text small danger" onClick={() => onAsk("remove")}>{t("remove…")}</button>
    </td>
  </tr>;
}

type TagsTableProps = { rows: TagRow[]; groups: Map<string, string[]>; canMerge: boolean; tags: ReturnType<typeof useTags>; onAsk: (asking: Asking) => void };

// The table of tags, with a look-alike group's merge and keep-apart.
function TagsTable({ rows, groups, canMerge, tags, onAsk }: TagsTableProps): JSX.Element {
  const showBanner = useBanner();
  const apart = useAction();
  const quickMerge = useAction();
  const groupOf = (row: TagRow) => [row.tag, ...(groups.get(row.tag) || [])];
  const keepApart = (row: TagRow) => apart.run(() => api.tags.apart(groupOf(row)), {
    onDone: (answer) => { tags.took(answer); showBanner(t("{tags} stay apart", { tags: groupOf(row) })); },
  });
  return <table class="disk-table pipes-table tags-table" aria-label={t("tags")}>
    <thead><tr>
      <th scope="col">{t("tag")}</th><th scope="col">{t("also written as")}</th>
      {STORES.map(([id, label]) => <th scope="col" key={id}>{tw(label)}</th>)}
      <th scope="col"><span class="sr-only">{t("actions")}</span></th>
    </tr></thead>
    <tbody>
      {rows.map((row) => <TagLine key={row.tag} row={row} others={groups.get(row.tag)} canMerge={canMerge}
        quickMerge={quickMerge} apart={apart} onKeepApart={() => keepApart(row)}
        onMergeGroup={() => quickMerge.run(() => tags.merge(groups.get(row.tag) || [], row.tag))}
        onAsk={(kind) => onAsk({ kind, row })} />)}
    </tbody>
  </table>;
}

type TagDialogsProps = { asking: Asking; tags: ReturnType<typeof useTags>; all: TagRow[]; onClose: () => void };

// The dialog the row (or the new tag button) asked for.
function TagDialogs({ asking, tags, all, onClose }: TagDialogsProps): JSX.Element {
  if (asking.kind === "new") return <NameDialog title={t("new tag")} label={t("tag")} max={MAX_TAG_LENGTH}
    yes={t("make tag")} onYes={tags.make} onClose={onClose} />;
  const row = asking.row;
  if (asking.kind === "rename") return <NameDialog title={t("rename {tag}", { tag: row.tag })} label={t("new name")}
    max={MAX_TAG_LENGTH} value={row.tag} yes={t("rename")} onYes={(to: string) => tags.rename(row, to)} onClose={onClose} />;
  if (asking.kind === "merge") return <MergeDialog row={row} tags={all} onMerge={(into) => tags.merge([row.tag], into)} onClose={onClose} />;
  return <RemoveDialog what={row.tag} kind={t("tag")} lead={t("Taken off:")} goes={carriedBy(row)}
    stays={t("The pictures, prompts and catalog items stay; only the tag goes, with its old spellings and the auto-tag rules that add it.")}
    onConfirm={() => tags.remove(row)} onClose={onClose} />;
}

export function TagsTab(): JSX.Element {
  const tags = useTags();
  const [query, setQuery] = useState("");
  const [show, setShow] = useState<TagShow>("all");
  const [asking, setAsking] = useState<Asking | null>(null);
  const vocabulary = tags.vocabulary;
  if (vocabulary === null && tags.unread) {
    return <CouldNotLoad title={t("the tags could not be read")} error={tags.unread.error} onRetry={tags.unread.retry} />;
  }
  if (vocabulary === null) return <Loading>{t("reading the tags…")}</Loading>;
  const groups = lookAlikes(vocabulary);
  const rows = shownRows(vocabulary, groups, show, query);
  return <div class="game-tab stack">
    <TagsTools query={query} onQuery={setQuery} show={show} onShow={setShow} counts={showCounts(vocabulary, groups)}
      onNew={() => setAsking({ kind: "new" })} />
    {vocabulary.tags.length === 0
      ? <EmptyState inline icon={IconSearch} title={t("no tags yet")}>{t("Tag a picture, a prompt or a catalog item, or make one here.")}</EmptyState>
      : rows.length === 0
      ? <NoMatch inline onClear={() => { setQuery(""); setShow("all"); }} clear={t("show every tag")}>{t("no tag matches")}</NoMatch>
      : <TagsTable rows={rows} groups={groups} canMerge={vocabulary.tags.length > 1} tags={tags} onAsk={setAsking} />}
    <p class="hint disk-note">{t("A merge rewrites the tag on every character, asset, prompt and render, and keeps the old spelling under \"also written as\": typed later, it saves as the kept tag.")}</p>
    {asking && <TagDialogs asking={asking} tags={tags} all={vocabulary.tags} onClose={() => setAsking(null)} />}
  </div>;
}

type MergeDialogProps = { row: TagRow; tags: TagRow[]; onMerge: (into: string) => Promise<unknown>; onClose: () => void };

// merge into…: the tag goes into another one, chosen from the game's tags.
function MergeDialog({ row, tags, onMerge, onClose }: MergeDialogProps): JSX.Element {
  const [into, setInto] = useState("");
  const { busy: isBusy, problem, run } = useAction({ inline: true });
  const go = () => { if (into) run(() => onMerge(into), { onDone: onClose }); };
  const title = t("merge {tag} into…", { tag: row.tag });
  return <Dialog label={title} size="rows" locked={isBusy} onClose={onClose}>
    <DialogHeader title={title} onClose={onClose} />
    <FormRows>
      <FormRow label={t("merge into")}>
        <SelectBox label={t("merge into")} value={into} searchable placeholder={t("choose a tag")}
          options={tags.filter((other) => other.tag !== row.tag).map((other) => ({ value: other.tag, label: other.tag }))}
          onChange={(event) => setInto(event.currentTarget.value)} /></FormRow>
      <DialogError error={problem} />
    </FormRows>
    <DialogFoot outcome={t("items tagged {tag} take the tag chosen · {tag} kept as an old spelling", { tag: row.tag })}
      onCancel={onClose} commit={t("merge")} disabled={!into} busy={isBusy} onCommit={go} />
  </Dialog>;
}
