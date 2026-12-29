// What a sync writes, as the Godot tab and about's sync dialog list it (canvas 2026-12-22, A2): a row
// per thing in the game its files come from, which opens it, and under it, unfolded, a row per file.
// The chevron in the head unfolds or folds them all. What a row says is godot_model.ts's. Under the
// table stands what does not go (not_going.tsx).

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { t } from "../lib/i18n.js";
import { TreeFold } from "../ui/tree_row.js";
import { filesLine, sourceName, sourcesOf, sourceWord, stateBadge, stateOf, whatWord } from "./godot_model.js";
import type { Badge, OpenHit, SyncPlan, SyncRow, SyncSource } from "./godot_model.js";
import { NotGoing } from "./not_going.js";

const StateMark = ({ badge }: { badge: Badge }): JSX.Element => <span class={"badge " + badge.look}>{badge.word}</span>;

function FileRow({ row }: { row: SyncRow }): JSX.Element {
  return (
    <tr class="sync-file">
      <td></td>
      <td class="dim">{whatWord(row.what)}</td>
      <td class="mono">{row.path}</td>
      <td><StateMark badge={stateBadge(row.state)} /></td>
    </tr>
  );
}

type SourceRowsProps = { source: SyncSource; isOpen: boolean; onFold: (open: boolean) => void; onOpenHit: OpenHit };

function SourceRows({ source, isOpen, onFold, onOpenHit }: SourceRowsProps): JSX.Element {
  const { hit, rows } = source;
  const name = sourceName(source);
  return (
    <>
      <tr>
        <td><span class="sync-from">
          <TreeFold open={isOpen} onFold={onFold} label={name} />
          {hit
            ? <button type="button" class="cat-link-btn" title={t("open {name}", { name })} onClick={() => onOpenHit(hit)}>{name}</button>
            : <span class="dim">{name}</span>}
        </span></td>
        <td class="dim">{sourceWord(source)}</td>
        <td class="mono">{isOpen ? "" : filesLine(rows)}</td>
        <td><StateMark badge={stateOf(rows)} /></td>
      </tr>
      {isOpen && rows.map((row) => <FileRow key={row.path} row={row} />)}
    </>
  );
}

type SyncTableProps = { rows: ReadonlyArray<SyncRow>; held: SyncPlan["held"]; onOpenHit: OpenHit };

// The files, and under them what the sync leaves out and why.
export function SyncTable({ rows, held, onOpenHit }: SyncTableProps): JSX.Element {
  return <><SyncFiles rows={rows} isAll={held.length === 0} onOpenHit={onOpenHit} /><NotGoing held={held} /></>;
}

type SyncFilesProps = { rows: ReadonlyArray<SyncRow>; isAll: boolean; onOpenHit: OpenHit };

function SyncFiles({ rows, isAll, onOpenHit }: SyncFilesProps): JSX.Element {
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  if (rows.length === 0) return <p class="hint">{isAll ? t("Nothing to write: every file is as the workbench has it.") : t("Nothing to write.")}</p>;
  const sources = sourcesOf(rows);
  const isAllOpen = sources.every((source) => open.has(source.key));
  const fold = (key: string, isOpen: boolean): void =>
    setOpen((held) => new Set(isOpen ? [...held, key] : [...held].filter((each) => each !== key)));
  return (
    <div class="game-table-wrap"><table class="game-table" aria-label={t("files to sync")}>
      <thead><tr>
        <th><span class="sync-from">
          <TreeFold open={isAllOpen} onFold={(isOpen) => setOpen(new Set(isOpen ? sources.map((source) => source.key) : []))} label={t("every source")} />
          {t("comes from")}
        </span></th>
        <th>{t("what")}</th><th>{t("files")} res://…</th><th>{t("state")}</th>
      </tr></thead>
      <tbody>{sources.map((source) => (
        <SourceRows key={source.key} source={source} isOpen={open.has(source.key)} onFold={(isOpen) => fold(source.key, isOpen)} onOpenHit={onOpenHit} />
      ))}</tbody>
    </table></div>
  );
}
