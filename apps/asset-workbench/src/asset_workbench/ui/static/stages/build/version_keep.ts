// After a save of the open set (TODO canvas 2026-11-24, 3A and 3B): what its `replace` came to, in
// words for the done toast, and *after each save keep the newest N* (edit's versions tab, a global
// pref `edit.versions.keep`, off by default), which removes the older versions past the newest N
// that nothing holds. `POST /build/versions/forget` is all or none, so only versions the space
// answer says can go are sent.

import * as api from "../../lib/api.js";
import { pref, setPref } from "../../lib/prefs.js";
import { t, tn } from "../../lib/i18n.js";
import { keptText } from "../../shared/version_remove.js";

export type KeepNewest = { on: boolean; n: number };
type Replaced = Schema<"VersionReplaced">;
type Space = Answer<"getVersionSpace">;

const PREF = "edit.versions.keep";
const OFF: KeepNewest = { on: false, n: 3 };
const isKeep = (value: unknown): boolean =>
  !!value && typeof value === "object" && typeof (value as KeepNewest).n === "number";

export const keepNewestNow = (): KeepNewest => pref<KeepNewest>(PREF, OFF, isKeep);
export const rememberKeepNewest = (keep: KeepNewest): void => setPref(PREF, keep, { scope: "global" });

// What a save asked to replace came to: "replaced v5", or "v5 kept: sheet fox uses it".
export function replacedText(replaced: Replaced): string {
  if (!replaced.kept) return t("replaced v{n}", { n: replaced.n });
  return t("v{n} {kept}", { n: replaced.n, kept: keptText(replaced.kept) });
}

// The versions past the newest `keep` that nothing holds, newest first.
export function pastNewest(space: Space, keep: number): number[] {
  const newestFirst = [...space.versions].sort((a, b) => b.n - a.n);
  return newestFirst.slice(Math.max(0, keep)).filter((row) => !row.kept).map((row) => row.n);
}

// After a save: the older versions past the newest N removed, when the switch is on; answers how
// many went (0 when off, or none could go). A refused trim (another tab took one meanwhile)
// leaves every version as it was: the save itself stands, so it is not a failure of the save.
export async function trimVersions(): Promise<number> {
  const keep = keepNewestNow();
  if (!keep.on) return 0;
  try {
    const gone = pastNewest(await api.build.versionSpace(), keep.n);
    if (gone.length) await api.build.forgetVersions(gone);
    return gone.length;
  } catch (error) {
    return 0;
  }
}

// The toast's words for a trim: nothing when none went.
export const trimmedText = (count: number): string =>
  (count ? tn(count, "removed {n} older version", "removed {n} older versions") : "");
