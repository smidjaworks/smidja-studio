// Removing a set's versions (sets and characters canvas 2026-11-23, D1 and D2): the shared
// RemoveDialog with a tick per version and its size, the ones that stay locked with why (the
// set's own frames, the current, what edit works on, what the current pick was made from, or a
// sheet, a catalog link or a library entry naming it; services/version_holds.py), and what the
// ticked ones free. The set bar's "remove older versions…" ticks every one that can go, a
// version row's × only its own; the disk place's set row asks it for a set of any project.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { Check } from "../ui/toggles.js";
import { bytesText } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { toggled } from "../lib/collections.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";
import { RemoveDialog } from "./remove_dialog.js";
import { versionLabel } from "./frameset_versions.js";

type Space = Answer<"getVersionSpace">;
type Kept = Schema<"VersionKept">;
type Versions = Answer<"getFrameSetVersions">;
// A version as the dialog lists it: its size, why it stays (null: it can go), what made it.
type VersionTick = Space["versions"][number] & { what: string; mark: string };

// A set whose versions go: the open set of the open game (no `project`), or a set of any known
// project by its folder.
export type VersionedSetRef = { name: string; project?: string | null };

export const versionSpaceOf = (set: VersionedSetRef): Promise<Space> =>
  (set.project ? api.framesets.versionSpace(set.project, set.name) : api.build.versionSpace());
const versionsOf = (set: VersionedSetRef): Promise<Versions> =>
  (set.project ? api.framesets.versions(set.project, set.name) : api.build.versions());
const forgetIn = (set: VersionedSetRef, numbers: number[]): Promise<Versions> =>
  (set.project ? api.framesets.forgetVersions(set.project, set.name, numbers) : api.build.forgetVersions(numbers));

// Why a version stays, in words.
export function keptText(kept: Kept): string {
  const name = kept.name || "";
  if (kept.why === "first") return t("kept: the set's own frames");
  if (kept.why === "current") return t("kept: the current");
  if (kept.why === "edit") return t("kept: edit works on it");
  if (kept.why === "pick") return t("kept: the current pick was made from it");
  if (kept.why === "sheet") return t("kept: sheet {name} uses it", { name });
  if (kept.why === "link") return t("kept: {name} links it", { name });
  return t("kept: {name} in assets was made from it", { name });
}

// The versions with their words, the ones that can go first, each part newest first.
function ticksOf(space: Space, held: Versions): VersionTick[] {
  const rows = space.versions.map((row): VersionTick => {
    const version = held.versions.find((each) => each.n === row.n);
    return { ...row, what: version ? version.what : "", mark: version ? version.mark || "" : "" };
  });
  return [...rows.filter((row) => !row.kept), ...rows.filter((row) => row.kept)];
}

// The set's versions and which are ticked: every one that can go, only `only`, or those of `picked`
// that can (edit's versions tab, TODO canvas 2026-11-24, 3B).
function useVersionTicks(set: VersionedSetRef, only: number | null, picked: number[] | null, onFail: (error: Error) => void) {
  const [found] = useAnswer(() => Promise.all([versionSpaceOf(set), versionsOf(set)]), [set.project, set.name], { onError: onFail });
  const [ticked, setTicked] = useState<Set<number>>(() => new Set());
  const rows = found ? ticksOf(found[0], found[1]) : null;
  useEffect(() => {
    const wanted = (n: number) => (picked ? picked.includes(n) : only === null || n === only);
    if (rows) setTicked(new Set(rows.filter((row) => !row.kept && wanted(row.n)).map((row) => row.n)));
  }, [found]);
  return { rows, ticked, toggle: (n: number) => setTicked((before) => toggled(before, n)) };
}

type TickListProps = { rows: VersionTick[]; ticked: Set<number>; onToggle: (n: number) => void };

// A tick per version, its size, and why the locked ones stay.
function TickList({ rows, ticked, onToggle }: TickListProps): JSX.Element {
  return (
    <ul class="version-ticks" aria-label={t("versions")}>
      {rows.map((row) => <li key={row.n} class={"version-tick" + (row.kept ? " kept" : "")}>
        <Check checked={!row.kept && ticked.has(row.n)} disabled={!!row.kept} ariaLabel={versionLabel(row.n)} onChange={() => onToggle(row.n)}
          label={<><b class="mono">{versionLabel(row.n)}</b> <span class="chip mark">{row.mark}</span> {row.what}</>} />
        <span class="mono version-size">{bytesText(row.bytes)}</span>
        <span class="hint version-kept">{row.kept ? keptText(row.kept) : ""}</span>
      </li>)}
    </ul>
  );
}

type RemoveVersionsProps = {
  set: VersionedSetRef; only?: number | null; ticked?: number[] | null; onClose: () => void; onDone: (versions: Versions) => void;
};

// "remove older versions…" (or a version row's ×, `only`; or edit's versions tab, `ticked`): asks,
// then removes the ticked ones.
export function RemoveVersionsDialog({ set, only = null, ticked: picked = null, onClose, onDone }: RemoveVersionsProps): JSX.Element {
  const showBanner = useBanner();
  const { rows, ticked, toggle } = useVersionTicks(set, only, picked, (error) => { showBanner.error(error); onClose(); });
  const chosen = (rows || []).filter((row) => !row.kept && ticked.has(row.n));
  const size = bytesText(chosen.reduce((sum, row) => sum + row.bytes, 0));
  const title = only !== null ? t("remove v{n} of {set}?", { n: only, set: set.name })
    : tn(chosen.length, "remove {n} older version of {set}?", "remove {n} older versions of {set}?", { set: set.name });
  const remove = () => forgetIn(set, chosen.map((row) => row.n)).then((versions) => {
    showBanner.done(tn(chosen.length, "removed {n} version, freed {size}", "removed {n} versions, freed {size}", { size }));
    onDone(versions);
  });
  return (
    <RemoveDialog title={title} action={tn(chosen.length, "remove {n} version", "remove {n} versions")} disabled={chosen.length === 0}
      onConfirm={remove} onClose={onClose}>
      <p>{t("frees {size}. Their frames go; the versions list forgets them. The numbers are never used again.", { size })}</p>
      {rows === null ? <p class="hint">{t("counting…")}</p> : <TickList rows={rows} ticked={ticked} onToggle={toggle} />}
    </RemoveDialog>
  );
}
