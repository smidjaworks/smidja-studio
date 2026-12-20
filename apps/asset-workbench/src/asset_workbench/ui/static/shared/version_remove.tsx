// Removing a set's versions (sets and characters canvas 2026-11-23, D1 and D2; the one set's D3,
// approved 2026-12-19): a form of rows, 680 wide. "keep newest", 1 to begin with, ticks every older
// version that can go; raised, it leaves that many of the newest unticked. Then one list, newest
// first, scrolling inside the dialog while its head and foot stay: a tick, the version and what
// made it, when, its size. A version that stays (the set's own frames, the current, what edit works
// on, what the current pick was made from, or a sheet, a catalog link or a library entry naming it;
// services/version_holds.py) is a locked row in its place saying why. The count is on the red
// button, what it frees in the foot. The set bar's "remove older versions…" opens it with the knob,
// a version row's × with only its own ticked, edit's versions tab with its ticked ones; the disk
// place's set row asks it for a set of any project.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { Check } from "../ui/toggles.js";
import { NumberField } from "../ui/fields.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import { DialogError } from "../ui/dialog_error.js";
import { DialogFoot } from "../ui/dialog_foot.js";
import { FormRow, FormRows } from "../ui/form_rows.js";
import { IconLock } from "../ui/icons.js";
import { HelpTip } from "../ui/help_tip.js";
import { useAction } from "../ui/action.js";
import { agoText, bytesText } from "../lib/format.js";
import { useAnswer } from "../lib/hooks.js";
import { toggled } from "../lib/collections.js";
import * as api from "../lib/api.js";
import { t, tc, tn } from "../lib/i18n.js";
import { versionLabel } from "./frameset_versions.js";

type Space = Answer<"getVersionSpace">;
type Kept = Schema<"VersionKept">;
type Versions = Answer<"getFrameSetVersions">;
// A version as the dialog lists it: its size, why it stays (null: it can go), what made it, when.
type VersionTick = Space["versions"][number] & { what: string; mark: string; at: string | null };

// A set whose versions go: the open set of the open game (no `project`), or a set of any known
// project by its folder.
export type VersionedSetRef = { name: string; project?: string | null };

export const versionSpaceOf = (set: VersionedSetRef): Promise<Space> =>
  (set.project ? api.framesets.versionSpace(set.project, set.name) : api.build.versionSpace());
const versionsOf = (set: VersionedSetRef): Promise<Versions> =>
  (set.project ? api.framesets.versions(set.project, set.name) : api.build.versions());
const forgetIn = (set: VersionedSetRef, numbers: number[]): Promise<Versions> =>
  (set.project ? api.framesets.forgetVersions(set.project, set.name, numbers) : api.build.forgetVersions(numbers));

// Why a version stays, in words, as edit's versions tab and a save's note say it ("kept: …").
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

// Why a version stays, as the dialog's locked row says it beside the lock ("the current").
function heldText(kept: Kept): string {
  const name = kept.name || "";
  if (kept.why === "first") return t("the set's own frames");
  if (kept.why === "current") return t("the current");
  if (kept.why === "edit") return t("edit works on it");
  if (kept.why === "pick") return t("the current pick was made from it");
  if (kept.why === "sheet") return t("sheet {name} uses it", { name });
  if (kept.why === "link") return t("{name} links it", { name });
  return t("{name} in assets was made from it", { name });
}

// The versions with their words, newest first, as the space lists them.
function ticksOf(space: Space, held: Versions): VersionTick[] {
  return space.versions.map((row): VersionTick => {
    const version = held.versions.find((each) => each.n === row.n);
    return { ...row, what: version ? version.what : "", mark: version ? version.mark || "" : "", at: version ? version.at ?? null : null };
  });
}

// The ones that can go past the newest `keep`, or only `only`, or those of `picked` that can.
function tickedOf(rows: VersionTick[], keep: number, only: number | null, picked: number[] | null): Set<number> {
  const wanted = (row: VersionTick, at: number) => (picked ? picked.includes(row.n) : only !== null ? row.n === only : at >= keep);
  return new Set(rows.filter((row, at) => !row.kept && wanted(row, at)).map((row) => row.n));
}

// The set's versions, "keep newest" and which are ticked; the knob ticks afresh as it changes.
function useVersionTicks(set: VersionedSetRef, only: number | null, picked: number[] | null, onFail: (error: Error) => void) {
  const [found] = useAnswer(() => Promise.all([versionSpaceOf(set), versionsOf(set)]), [set.project, set.name], { onError: onFail });
  const [keep, setKeep] = useState(1);
  const [ticked, setTicked] = useState<Set<number>>(() => new Set());
  const rows = found ? ticksOf(found[0], found[1]) : null;
  useEffect(() => { if (rows) setTicked(tickedOf(rows, keep, only, picked)); }, [found, keep]);
  return { rows, ticked, keep, setKeep, toggle: (n: number) => setTicked((before) => toggled(before, n)) };
}

type VersionRowProps = { row: VersionTick; isTicked: boolean; onToggle: () => void };

// One version: its tick (a lock where it stays), what made it, when, and its size or why it stays.
function VersionRow({ row, isTicked, onToggle }: VersionRowProps): JSX.Element {
  const label = <><b class="mono">{versionLabel(row.n)}</b> {row.mark && <span class="chip mark">{row.mark}</span>} {row.what}</>;
  return (
    <tr class={"version-row" + (row.kept ? " kept" : "")}>
      <td class="version-row-box">{row.kept ? <span class="version-lock"><IconLock size="sm" /></span>
        : <Check checked={isTicked} ariaLabel={versionLabel(row.n)} onChange={onToggle} />}</td>
      <td class="version-row-what">{label}</td>
      {row.kept ? <td colspan={2} class="hint version-row-why">{heldText(row.kept)}</td>
        : <><td class="num hint">{agoText(row.at, { short: true })}</td><td class="num">{bytesText(row.bytes)}</td></>}
    </tr>
  );
}

type TickListProps = { rows: VersionTick[]; ticked: Set<number>; onToggle: (n: number) => void };

// The versions, newest first, in a list that scrolls inside the dialog, its head held.
function TickList({ rows, ticked, onToggle }: TickListProps): JSX.Element {
  return (
    <div class="form-rows-list">
      <table class="disk-table version-table" aria-label={t("versions")}>
        <thead><tr><th class="version-row-box"></th><th>{t("version")}</th><th class="num">{tc("version", "made")}</th><th class="num">{t("size")}</th></tr></thead>
        <tbody>{rows.map((row) => <VersionRow key={row.n} row={row} isTicked={ticked.has(row.n)} onToggle={() => onToggle(row.n)} />)}</tbody>
      </table>
    </div>
  );
}

type RemoveVersionsProps = {
  set: VersionedSetRef; only?: number | null; ticked?: number[] | null; onClose: () => void; onDone: (versions: Versions) => void;
};

// The question's name (what tests and a reader find it by) and the head's words.
function namesOf(set: VersionedSetRef, only: number | null, count: number): { label: string; title: string } {
  if (only !== null) return { label: t("remove v{n} of {set}?", { n: only, set: set.name }), title: t("remove v{n} of {set}", { n: only, set: set.name }) };
  return {
    label: tn(count, "remove {n} older version of {set}?", "remove {n} older versions of {set}?", { set: set.name }),
    title: t("remove older versions of {set}", { set: set.name }),
  };
}

// "remove older versions…" (or a version row's ×, `only`; or edit's versions tab, `ticked`): asks,
// then removes the ticked ones.
export function RemoveVersionsDialog({ set, only = null, ticked: picked = null, onClose, onDone }: RemoveVersionsProps): JSX.Element {
  const showBanner = useBanner();
  const { rows, ticked, keep, setKeep, toggle } = useVersionTicks(set, only, picked, (error) => { showBanner.error(error); onClose(); });
  const { busy, problem, run } = useAction({ inline: true });
  const chosen = (rows || []).filter((row) => !row.kept && ticked.has(row.n));
  const size = bytesText(chosen.reduce((sum, row) => sum + row.bytes, 0));
  const { label, title } = namesOf(set, only, chosen.length);
  const remove = () => run(() => forgetIn(set, chosen.map((row) => row.n)).then((versions) => {
    showBanner.done(tn(chosen.length, "removed {n} version, freed {size}", "removed {n} versions, freed {size}", { size }));
    onDone(versions);
  }));
  const handleKeep = (event: { currentTarget: { value: string } }) => { const typed = Number(event.currentTarget.value); if (Number.isInteger(typed) && typed >= 0) setKeep(typed); };
  return (
    <Dialog role="alertdialog" size="rows" className="remove-dialog" scrimClass="confirm" label={label} locked={busy} onClose={onClose}>
      <DialogHeader title={title} onClose={onClose} />
      <FormRows>
        {only === null && picked === null && <FormRow label={t("keep newest")} hint={t("the older ones go, unless something still uses them")} narrow>
          <span class="set-knob"><NumberField hideLabel label={t("keep newest")} value={keep} min={0} max={99} onInput={handleKeep} /></span></FormRow>}
        <FormRow label={<>{t("versions")}<HelpTip title={t("versions")} guide={{ page: "app-build", anchor: "removing-versions" }} /></>} hint={rows && tn(chosen.length, "{n} of {of} goes", "{n} of {of} go", { of: rows.length })} wide>
          {rows === null ? <p class="hint">{t("counting…")}</p> : <TickList rows={rows} ticked={ticked} onToggle={toggle} />}
        </FormRow>
        <DialogError error={problem} />
      </FormRows>
      <DialogFoot outcome={chosen.length > 0 ? t("frees {size}", { size }) : ""} undone onCancel={onClose} danger
        commit={tn(chosen.length, "remove {n} version", "remove {n} versions")} disabled={chosen.length === 0} busy={busy}
        busyLabel={t("removing…")} onCommit={remove} />
    </Dialog>
  );
}
