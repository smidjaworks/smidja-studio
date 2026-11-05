// The game place's disk tab (panels/game.tsx): what the open game takes on disk, by source (its folder, each footage folder), by set and by
// what holds the bytes (the set's frames, picks, cutouts, sheets and animations), and what a prune
// could free. Which rules decide that is the server's (features/core/prune.py); this page draws
// whatever rows come back.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { bytesText, plural } from "../lib/format.js";
import { useBanner } from "../ui/banner.js";
import { PruneSheet } from "../shared/prunesheet.js";
import * as api from "../lib/api.js";
import { useAnswer } from "../lib/hooks.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { IconDisk } from "../ui/icons.js";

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
  if (!ready && !way) return <span class="hint">none</span>;
  return (
    <span>
      {ready > 0 && <span class="disk-free">{bytesText(ready)}</span>}
      {way > 0 && <span class="hint">{ready > 0 ? " + " : ""}{bytesText(way)} source, not ticked</span>}
    </span>
  );
}

type DiskTabProps = { game: string | null; version: number; onChanged: () => void };

// The overview, measured again after a prune, and which prune sheet is open ({project?}).
function useDiskTab(version: number, onChanged: () => void) {
  const showBanner = useBanner();
  const [overview, , load] = useAnswer(() => api.disk.overview(), [version], { onError: (e) => showBanner.error(e) });
  const [pruning, setPruning] = useState<{ project?: string } | null>(null);
  const done = (answer: Pruned): void => {
    showBanner(answer.freed > 0
      ? `freed ${bytesText(answer.freed)} from ${plural(new Set(answer.pruned.map((item) => item.project)).size, "project")}`
      : "nothing to free");
    setPruning(null);
    load();
    onChanged();
  };
  return { overview, pruning, setPruning, done };
}

export function DiskTab({ game, version, onChanged }: DiskTabProps): JSX.Element {
  const { overview, pruning, setPruning, done } = useDiskTab(version, onChanged);
  const sources = sizedSources(overview);
  const total = sum(sources, (source) => source.bytes);
  return (
    <div class="game-tab">
      <div class="game-tab-tools">
        <span class="hint">{overview !== null && `${bytesText(total)} · ${plural(sources.length, "source")} · `}what {game || "this game"} takes, and what can be made again</span>
        <span class="grow"></span>
        <button type="button" class="btn filled small" disabled={overview === null} onClick={() => setPruning({})}>prune…</button>
      </div>
      <div>
        {overview === null
          ? <Loading>measuring the folders…</Loading>
          : sources.length === 0
            ? <EmptyState icon={IconDisk} title="nothing on disk yet">The game's frames, picks, cutouts and sheets
              show here with the room they take.</EmptyState>
            : <DiskTable sources={sources} onPrune={(source) => setPruning({ project: source.path })} />}
      </div>
      {pruning && <PruneSheet project={pruning.project ?? null} onClose={() => setPruning(null)} onDone={done} />}
    </div>
  );
}

function DiskTable({ sources, onPrune }: { sources: SizedSource[]; onPrune: (source: SizedSource) => void }): JSX.Element {
  const free = sum(sources, (source) => source.free);
  return (
    <>
      <table class="disk-table" aria-label="disk use by source and frame set">
        <thead><tr>
          <th scope="col">source / set</th><th scope="col" class="num">frames</th><th scope="col" class="num">picks</th>
          <th scope="col" class="num">cutouts</th><th scope="col" class="num">sheet</th><th scope="col" class="num">total</th>
          <th scope="col">can be made again</th>
        </tr></thead>
        <tbody>
          {sources.map((source) => <SourceRows key={source.id} source={source} onPrune={() => onPrune(source)} />)}
        </tbody>
      </table>
      {free > 0
        ? <p class="hint disk-note">Up to {bytesText(free)} can be made again. Sets other sets were made from are listed,
          never ticked for you.</p>
        : <EmptyState inline icon={IconDisk} title="nothing to make again">Every folder here is a source; pruning
          would lose work.</EmptyState>}
    </>
  );
}

function SetRow({ set }: { set: DiskSet }): JSX.Element {
  return (
    <tr class="disk-set">
      <th scope="row"><span title={set.from ? `made from ${set.from}` : set.name}>{set.name}</span> <span class="hint">{plural(set.count, "frame")}</span></th>
      <td class="num">{cell(kindBytes(set, "frames"))}</td>
      <td class="num">{cell(kindBytes(set, "picks"))}</td>
      <td class="num">{cell(kindBytes(set, "cutouts"))}</td>
      <td class="num">{cell(kindBytes(set, "sheets", "animations"))}</td>
      <td class="num">{set.external ? <span class="hint">a folder</span> : bytesText(set.bytes ?? 0)}</td>
      <td><FreeCell {...freeable(set)} /></td>
    </tr>
  );
}

function SourceRows({ source, onPrune }: { source: SizedSource; onPrune: () => void }): JSX.Element {
  return (
    <>
      <tr class="disk-project">
        <th scope="row" colspan={5}><b>{source.label}</b> <span class="hint">{plural(source.sets.length, "set")}</span></th>
        <td class="num"><b>{bytesText(source.bytes)}</b></td>
        <td>{source.free > 0
          ? <button type="button" class="btn tonal small" onClick={onPrune}>prune {bytesText(source.free)}…</button>
          : <span class="hint">none</span>}</td>
      </tr>
      {source.sets.map((set) => <SetRow key={set.name} set={set} />)}
      {source.other > 0 && <tr class="disk-set">
        <th scope="row"><span class="hint">caches the stages keep</span></th>
        <td class="num">–</td><td class="num">–</td><td class="num">–</td><td class="num">–</td>
        <td class="num">{bytesText(source.other)}</td>
        <td><FreeCell ready={source.other} way={0} /></td>
      </tr>}
    </>
  );
}
