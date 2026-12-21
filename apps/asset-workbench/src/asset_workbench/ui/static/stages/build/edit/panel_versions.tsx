// The versions tab (TODO canvas 2026-11-24, 3B): the open set's versions newest first, each with its
// mark, what made it and its size on disk (`GET /build/versions/space.json`), the current lit. An
// older one is made the current here as in the set bar's version select (`onMakeCurrent`); a tick on
// each one that can go, and "remove N versions…" asks with the host's RemoveVersionsDialog with
// those ticked (`onRemove`). One that stays says why (keptText). Under the list, *after each save
// keep the newest N* (stages/build/version_keep.ts, a global pref, off by default).

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { Check, checkedOf, Switch } from "../../../ui/toggles.js";
import { NumberField } from "../../../ui/fields.js";
import { useAnswer } from "../../../lib/hooks.js";
import { toggled } from "../../../lib/collections.js";
import { bytesText } from "../../../lib/format.js";
import * as api from "../../../lib/api.js";
import { t, tn } from "../../../lib/i18n.js";
import { keptText } from "../../../shared/version_remove.js";
import { versionLabel } from "../../../shared/frameset_versions.js";
import { keepNewestNow, rememberKeepNewest } from "../version_keep.js";
import type { KeepNewest } from "../version_keep.js";
import { Body, TabFoot } from "./panel_parts.js";

type Versions = Answer<"getVersions">;
type Version = Versions["versions"][number];
type SpaceRow = Answer<"getVersionSpace">["versions"][number];

export type VersionsTabProps = {
  held: Versions | null; set: string | null; busy: boolean;
  onMakeCurrent: ((n: number) => void) | null; onRemove: ((numbers: number[]) => void) | null;
};

// What the tab's title says: "v5 of 5".
export const versionsSummary = (held: Versions | null): string =>
  (held ? t("v{n} of {count}", { n: held.current, count: held.versions.length }) : "");

// Each version's size and why it stays, read again as the versions change.
function useSpace(held: Versions | null): Map<number, SpaceRow> | null {
  const [space] = useAnswer(() => (held ? api.build.versionSpace() : null),
    [held && held.current, held && held.versions.length], { empty: null });
  return space ? new Map(space.versions.map((row) => [row.n, row])) : null;
}

type RowProps = {
  version: Version; row: SpaceRow | undefined; isCurrent: boolean; ticked: boolean; busy: boolean;
  onToggle: () => void; onMakeCurrent: ((n: number) => void) | null;
};

// One version on two lines: its tick (none to give while it stays), its words and its size; under
// them why it stays, or "make current".
function VersionRow({ version, row, isCurrent, ticked, busy, onToggle, onMakeCurrent }: RowProps): JSX.Element {
  const kept = row ? row.kept : null;
  const canGo = !!row && !kept;
  const canSwitch = !isCurrent && !!onMakeCurrent;
  return (
    <li class={"version-tick" + (isCurrent ? " on" : kept ? " kept" : "")}>
      <Check checked={canGo && ticked} disabled={!canGo} ariaLabel={versionLabel(version.n)} onChange={onToggle}
        label={<><b class="mono">{versionLabel(version.n)}</b> <span class="chip mark">{version.mark}</span> <span class="version-what" title={version.what}>{version.what}</span></>} />
      <span class="mono version-size">{row ? bytesText(row.bytes) : ""}</span>
      {(kept || canSwitch) && <span class="version-more">
        {kept && <span class="hint version-kept">{keptText(kept)}</span>}
        {canSwitch && <button type="button" class="btn text small" disabled={busy} onClick={() => onMakeCurrent!(version.n)}>{t("make current")}</button>}
      </span>}
    </li>
  );
}

// *after each save keep the newest N*: a switch and its number, kept for every set.
function KeepNewestRow(): JSX.Element {
  const [keep, setKeep] = useState<KeepNewest>(keepNewestNow);
  const change = (patch: Partial<KeepNewest>) => { const next = { ...keep, ...patch }; setKeep(next); rememberKeepNewest(next); };
  return (
    <div class="keep-row">
      <Switch label={t("after each save keep the newest")} checked={keep.on} onChange={(e) => change({ on: checkedOf(e) })} />
      <NumberField label={t("versions kept")} hideLabel min="1" max="99" value={keep.n} stepper={false}
        onInput={(e) => { const n = Number(e.currentTarget.value); if (n >= 1) change({ n: Math.round(n) }); }} />
    </div>
  );
}

export function VersionsTab({ held, set, busy, onMakeCurrent, onRemove }: VersionsTabProps): JSX.Element {
  const space = useSpace(held);
  const [ticked, setTicked] = useState<Set<number>>(() => new Set());
  if (!held || !set) return <Body><p class="panel-hint">{t("a picture edited on its own keeps no versions")}</p></Body>;
  const chosen = held.versions.filter((v) => ticked.has(v.n) && space && space.get(v.n) && !space.get(v.n)!.kept).map((v) => v.n);
  const total = space ? [...space.values()].reduce((sum, row) => sum + row.bytes, 0) : null;
  return (
    <>
      <div class="ptabs-scope"><span class="hint">
        {[set, tn(held.versions.length, "{n} version", "{n} versions"), total !== null ? bytesText(total) : ""].filter(Boolean).join(" · ")}
      </span></div>
      <Body className="versions-tab">
        <ul class="version-ticks" aria-label={t("versions")}>
          {held.versions.map((version) => <VersionRow key={version.n} version={version} row={space ? space.get(version.n) : undefined}
            isCurrent={version.n === held.current} ticked={ticked.has(version.n)} busy={busy}
            onToggle={() => setTicked((was) => toggled(was, version.n))} onMakeCurrent={onMakeCurrent} />)}
        </ul>
        <p class="panel-hint">{t("tick older versions to remove them; the current, the set's own frames and what a sheet uses stay")}</p>
        <KeepNewestRow />
        {onRemove && <TabFoot>
          <button type="button" class="btn tonal small stopper" disabled={busy || chosen.length === 0} onClick={() => onRemove(chosen)}>
            {chosen.length ? tn(chosen.length, "remove {n} version…", "remove {n} versions…") : t("remove…")}</button>
        </TabFoot>}
      </Body>
    </>
  );
}
