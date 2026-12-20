// A frame set's versions (build places rethink canvas 2026-11-17, K2 and O; one control since the
// dialog consistency canvas 2026-11-18, 2B): `useSetVersions` holds them, the one whose frames are
// shown and *make it the current*, for the assets band and the viewer alike. `VersionSelect` is the
// one way a version is chosen, in edit's set bar too: a SelectBox whose options carry the version's
// first frame, its name and what made it, newest first. In the viewer and the band a choice plays
// that version's frames; *make it the current* on an older one switches to it, no version made
// (versions.py), and *show the current* returns to what the set is now.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { SelectBox } from "../ui/select.js";
import { Captioned } from "../ui/fields.js";
import { useAnswer } from "../lib/hooks.js";
import { agoText, bytesText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";

type Versions = Answer<"getFrameSetVersions">;
type Version = Schema<"SetVersion">;
// What each version takes on disk and why it stays (shared/version_remove.tsx).
export type VersionSpace = Answer<"getVersionSpace">;

// How a version is named wherever it is listed.
export const versionLabel = (n: number): string => `v${n}`;

export type SetVersionsState = {
  held: Versions | null;
  // The version chosen to be shown, null for the current one; `on` is the one shown either way.
  shown: number | null;
  on: number | null;
  setShown: (n: number | null) => void;
  // The shown version's frame count (the set's own while the versions are read).
  count: number;
  makeCurrent: (n: number) => Promise<unknown>;
  frameUrl: (at: number, width: number) => string;
};

type VersionedSet = { project_path: string; name: string; count: number; external?: boolean };

// A set's versions and the one shown; a folder opened as it is has none.
export function useSetVersions(set: VersionedSet): SetVersionsState {
  const showBanner = useBanner();
  const versions = useAnswer(() => (set.external ? null : api.framesets.versions(set.project_path, set.name)),
    [set.project_path, set.name], { onError: showBanner.error });
  const [shown, setShown] = useState<number | null>(null);
  const held = versions.answer;
  // Nothing chosen is the current version: its frames play, not the set's first.
  const on = held ? (shown ?? held.current) : null;
  const version = held && on !== null ? held.versions.find((each) => each.n === on) ?? null : null;
  const makeCurrent = (n: number) => api.framesets.makeCurrent(set.project_path, set.name, n)
    .then((answer) => { versions.setAnswer(answer); setShown(null); showBanner.done(t("v{n} is the current", { n: answer.made.n })); })
    .catch(showBanner.error);
  const frameUrl = (at: number, width: number) => api.framesets.thumbUrl(set.project_path, set.name, width, at, on);
  return { held, shown, on, setShown, count: version ? version.count : set.count, makeCurrent, frameUrl };
}

// A version's line under its name: whether it is the current one or edit's, what made it, and when.
function metaOf(version: Version, held: Versions): string {
  const marks = [
    version.n === held.current && t("the current"),
    version.n === held.edit_base && version.n !== held.current && t("edit works on it"),
    version.detail,
    version.at && agoText(version.at, { short: true }),
  ].filter(Boolean);
  return marks.join(" · ") || tn(version.count, "{n} frame", "{n} frames");
}

// A version's size on disk and its ×, when the place shows them (`space`, `onRemove`; D1): a
// version that stays (the first, the current, edit's, one a sheet or link names) has no ×.
function spaceParts(n: number, space?: VersionSpace | null, onRemove?: (n: number) => void): Partial<Exclude<Choice, string | number | unknown[]>> {
  const row = space ? space.versions.find((each) => each.n === n) : undefined;
  if (!row) return {};
  const remove = onRemove && !row.kept ? { label: t("remove v{n}", { n }), onRemove: () => onRemove(n) } : undefined;
  return { desc: bytesText(row.bytes), remove };
}

// The versions as a SelectBox's options, newest first: each with its first frame (`thumbOf(n)`),
// its name, its kind as a small mono tag (`.chip.mark`: import, pick, edit, nobg, h64…; sets and
// characters canvas 2026-11-22, A1) and what made it, and its line; with `space` its size, and
// with `onRemove` an × on each one that can go.
function versionChoices(held: Versions, thumbOf: (n: number) => string, space?: VersionSpace | null, onRemove?: (n: number) => void): Choice[] {
  return held.versions.map((version) => ({
    value: String(version.n), thumb: thumbOf(version.n), detail: metaOf(version, held),
    label: <><b class="mono">{versionLabel(version.n)}</b> <span class="chip mark">{version.mark}</span> {version.what}</>,
    search: `${versionLabel(version.n)} ${version.mark} ${version.what}`,
    ...spaceParts(version.n, space, onRemove),
  }));
}

type VersionSelectProps = {
  held: Versions; value: number; thumbOf: (n: number) => string; onChange: (n: number) => void; className?: string;
  space?: VersionSpace | null; onRemove?: (n: number) => void; size?: "sm" | "md";
};

// The one way a set's version is chosen: in edit's set bar, the assets band and the viewer alike.
// What a choice does is the place's own; the set bar also shows each version's size and an × on
// the ones that can go (`space`, `onRemove`).
export function VersionSelect({ held, value, thumbOf, onChange, className = "", space, onRemove, size }: VersionSelectProps): JSX.Element {
  return <SelectBox label={t("version")} size={size} className={"version-select" + (className ? " " + className : "")} value={String(value)}
    options={versionChoices(held, thumbOf, space, onRemove)} onChange={(event) => onChange(Number(event.currentTarget.value))} />;
}

// `versions` is the set's `useSetVersions`; `onShow` hears the version to play, null for the current
// one. `variant` is where it stands: a viewer's `block` (a labelled section, with the way back to
// the current), or the assets band's `band` (a captioned row).
type SetVersionsProps = {
  project: string; name: string; versions: SetVersionsState; onShow: (n: number | null) => void; variant?: "band" | "block";
};

// A set's versions: the select, and on an older one *make it the current*.
export function SetVersions({ project, name, versions, onShow, variant = "block" }: SetVersionsProps): JSX.Element | null {
  const { held, shown } = versions;
  if (!held) return null;
  const on = shown ?? held.current;
  const isOlder = on !== held.current;
  const select = <VersionSelect held={held} value={on} thumbOf={(n) => api.framesets.thumbUrl(project, name, variant === "band" ? 56 : 80, 0, n)}
    onChange={(n) => onShow(n === held.current ? null : n)} />;
  const makeCurrent = isOlder && <button type="button" class="btn tonal small" onClick={() => versions.makeCurrent(on)}>
    {t("make v{n} the current", { n: on })}</button>;
  if (variant === "band") return <div class="fs-band-versions"><Captioned label={t("version")}>{select}</Captioned>{makeCurrent}</div>;
  return (
    <section class="lbx-block">
      <div class="lbx-label">{t("versions")} <span class="hint">{held.versions.length}</span></div>
      {select}
      {isOlder && <div class="fs-version-acts">
        {makeCurrent}
        <button type="button" class="btn text small" onClick={() => onShow(null)}>{t("show the current")}</button>
      </div>}
    </section>
  );
}
