// The game place's disk tab (panels/game.tsx): what the open game takes on disk, by source (its folder, each footage folder), by set and by
// what holds the bytes (the set's frames, versions, cutouts, sheets and animations), and what a prune
// could free. Which rules decide that is the server's (features/core/prune.py); this page draws
// whatever rows come back.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { bytesText } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { PruneSheet } from "../shared/prunesheet.js";
import { RemoveVersionsDialog } from "../shared/version_remove.js";
import type { VersionedSetRef } from "../shared/version_remove.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { CouldNotLoad, EmptyState, Loading } from "../ui/empty.js";
import { IconDisk } from "../ui/icons.js";
import { t, tc, tn } from "../lib/i18n.js";

type DiskSet = Schema<"DiskSet">;
type DiskKind = keyof Schema<"DiskKinds">;
type DiskSource = Schema<"DiskOverview">["projects"][number];
// A source as the table shows it: its sets largest first, and what a prune could free in it.
type SizedSource = DiskSource & { free: number };
type Pruned = Answer<"pruneIntermediates">;

const kindBytes = (set: DiskSet, ...kinds: DiskKind[]): number | null =>
  (set.kinds ? kinds.reduce((sum, kind) => sum + (set.kinds?.[kind] ?? 0), 0) : null);
const cell = (bytes: number | null): string => (bytes === null || bytes === 0 ? "–" : bytesText(bytes));
const sum = <T,>(list: T[], by: (item: T) => number): number => list.reduce((total, item) => total + by(item), 0);

// What a prune could free in a set, split by how the rules rate it: `ready` is what the sheet
// ticks for you, `way` what is only the way back to something.
function freeable(set: DiskSet): { ready: number; way: number } {
  const of = (test: (item: DiskSet["prunable"][number]) => boolean): number => sum(set.prunable.filter(test), (item) => item.bytes);
  return { ready: of((item) => item.risk !== "way-back"), way: of((item) => item.risk === "way-back") };
}

// Each source with its sets largest first and what it could free, the largest source first.
function sizedSources(overview: Answer<"getDiskOverview"> | null): SizedSource[] {
  if (!overview) return [];
  return overview.projects.map((source) => ({
    ...source,
    sets: [...source.sets].sort((a, b) => (b.bytes || 0) - (a.bytes || 0)),
    free: sum(source.sets, (set) => freeable(set).ready) + source.other,
  })).sort((a, b) => b.bytes - a.bytes);
}

function FreeCell({ ready, way }: { ready: number; way: number }): JSX.Element {
  if (!ready && !way) return <span class="hint">{tc("disk", "none")}</span>;
  return (
    <span>
      {ready > 0 && <span class="disk-free">{bytesText(ready)}</span>}
      {way > 0 && <span class="hint">{ready > 0 ? " + " : ""}{t("{size} source, not ticked", { size: bytesText(way) })}</span>}
    </span>
  );
}

type DiskTabProps = { game: string | null; version: number; onChanged: () => void };

// The overview, measured again after a prune, and which prune sheet is open ({project?}).
function useDiskTab(version: number, onChanged: () => void) {
  const showBanner = useBanner();
  const asked = useAnswer(() => api.disk.overview(), [version], { onErrorShown: showBanner.error });
  const { answer: overview, reload: load } = asked;
  const [pruning, setPruning] = useState<{ project?: string; name: string } | null>(null);
  // A set row's "remove older versions…" (sets canvas 2026-11-23, D2): the set bar's question.
  const [versioning, setVersioning] = useState<VersionedSetRef | null>(null);
  const versionsGone = (): void => { setVersioning(null); load(); onChanged(); };
  const done = (answer: Pruned): void => {
    showBanner(answer.freed > 0
      ? tn(new Set(answer.pruned.map((item) => item.project)).size, "freed {size} from {n} project", "freed {size} from {n} projects",
        { size: bytesText(answer.freed) })
      : t("nothing to free"));
    setPruning(null);
    load();
    onChanged();
  };
  return { overview, failed: asked.error, load, pruning, setPruning, done, versioning, setVersioning, versionsGone };
}

export function DiskTab({ game, version, onChanged }: DiskTabProps): JSX.Element {
  const { overview, failed, load, pruning, setPruning, done, versioning, setVersioning, versionsGone } = useDiskTab(version, onChanged);
  const sources = sizedSources(overview);
  const total = sum(sources, (source) => source.bytes);
  return (
    <div class="game-tab stack">
      <div class="game-tab-tools row gap-10">
        <span class="hint">{overview !== null && `${bytesText(total)} · ${tn(sources.length, "{n} source", "{n} sources")} · `}{game
          ? t("what {game} takes, and what can be made again", { game }) : t("what this game takes, and what can be made again")}</span>
        <span class="grow"></span>
        <button type="button" class="btn filled small" disabled={overview === null} onClick={() => setPruning({ name: game || t("this game") })}>{t("prune…")}</button>
      </div>
      <div>
        {overview === null && failed
          ? <CouldNotLoad title={t("the folders could not be measured")} error={failed} onRetry={load} />
          : overview === null
          ? <Loading>{t("measuring the folders…")}</Loading>
          : sources.length === 0
            ? <EmptyState icon={IconDisk} title={t("nothing on disk yet")}>{t("The game's frames, versions, cutouts and sheets show here with the room they take.")}</EmptyState>
            : <DiskTable sources={sources} onPrune={(source) => setPruning({ project: source.path, name: source.label })} onVersions={setVersioning} />}
      </div>
      {pruning && <PruneSheet project={pruning.project ?? null} name={pruning.name} onClose={() => setPruning(null)} onDone={done} />}
      {versioning && <RemoveVersionsDialog set={versioning} onClose={() => setVersioning(null)} onDone={versionsGone} />}
    </div>
  );
}

type DiskTableProps = { sources: SizedSource[]; onPrune: (source: SizedSource) => void; onVersions: (set: VersionedSetRef) => void };

function DiskTable({ sources, onPrune, onVersions }: DiskTableProps): JSX.Element {
  const free = sum(sources, (source) => source.free);
  return (
    <>
      <table class="disk-table" aria-label={t("disk use by source and frame set")}>
        <thead><tr>
          <th scope="col">{t("source / set")}</th><th scope="col" class="num">{t("frames")}</th><th scope="col" class="num">{t("versions")}</th>
          <th scope="col" class="num">{t("cutouts")}</th><th scope="col" class="num">{t("sheet")}</th><th scope="col" class="num">{t("total")}</th>
          <th scope="col">{t("can be made again")}</th>
        </tr></thead>
        <tbody>
          {sources.map((source) => <SourceRows key={source.id} source={source} onPrune={() => onPrune(source)}
            onVersions={(name) => onVersions({ name, project: source.path })} />)}
        </tbody>
      </table>
      {free > 0
        ? <p class="hint disk-note">{t("Up to {size} can be made again. Sets other sets were made from are listed, never ticked for you.",
          { size: bytesText(free) })}</p>
        : <EmptyState inline icon={IconDisk} title={t("nothing to make again")}>{t("Every folder here is a source; pruning would lose work.")}</EmptyState>}
    </>
  );
}

// A set's versions and, when it has any, "remove older versions…" (the set bar's question).
function VersionsCell({ set, onVersions }: { set: DiskSet; onVersions: () => void }): JSX.Element {
  const bytes = kindBytes(set, "versions");
  return (
    <td class="num">{cell(bytes)}{bytes ? <button type="button" class="btn text small disk-versions"
      title={t("each version's size; the ones in use stay")} onClick={onVersions}>{t("remove older versions…")}</button> : null}</td>
  );
}

function SetRow({ set, onVersions }: { set: DiskSet; onVersions: () => void }): JSX.Element {
  return (
    <tr class="disk-set">
      <th scope="row"><span title={set.from ? t("made from {name}", { name: set.from }) : set.name}>{set.name}</span> <span class="hint">{tn(set.count, "{n} frame", "{n} frames")}</span></th>
      <td class="num">{cell(kindBytes(set, "frames"))}</td>
      <VersionsCell set={set} onVersions={onVersions} />
      <td class="num">{cell(kindBytes(set, "cutouts"))}</td>
      <td class="num">{cell(kindBytes(set, "sheets", "animations"))}</td>
      <td class="num">{set.external ? <span class="hint">{t("a folder")}</span> : bytesText(set.bytes ?? 0)}</td>
      <td><FreeCell {...freeable(set)} /></td>
    </tr>
  );
}

type SourceRowsProps = { source: SizedSource; onPrune: () => void; onVersions: (name: string) => void };

function SourceRows({ source, onPrune, onVersions }: SourceRowsProps): JSX.Element {
  return (
    <>
      <tr class="disk-project">
        <th scope="row" colspan={5}><b>{source.label}</b> <span class="hint">{tn(source.sets.length, "{n} set", "{n} sets")}</span></th>
        <td class="num"><b>{bytesText(source.bytes)}</b></td>
        <td>{source.free > 0
          ? <button type="button" class="btn tonal small" onClick={onPrune}>{t("prune {size}…", { size: bytesText(source.free) })}</button>
          : <span class="hint">{tc("disk", "none")}</span>}</td>
      </tr>
      {source.sets.map((set) => <SetRow key={set.name} set={set} onVersions={() => onVersions(set.name)} />)}
      {source.other > 0 && <tr class="disk-set">
        <th scope="row"><span class="hint">{t("caches the stages keep")}</span></th>
        <td class="num">–</td><td class="num">–</td><td class="num">–</td><td class="num">–</td>
        <td class="num">{bytesText(source.other)}</td>
        <td><FreeCell ready={source.other} way={0} /></td>
      </tr>}
    </>
  );
}
