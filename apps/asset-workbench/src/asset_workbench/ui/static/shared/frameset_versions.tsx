// A frame set's versions (build places rethink canvas 2026-11-17, K2 and O): `useSetVersions` holds
// them, the one whose frames are shown and *make it the current*, for the assets band and the
// viewer alike; `SetVersions` draws them in the viewer as one history card per version, newest
// first, the current one marked. A click on one plays its frames on the stage; *make it the
// current* on an older one goes back to it, a version on top (versions.py), and *show the
// current* returns to what the set is now.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { useAnswer } from "../lib/hooks.js";
import { agoText } from "../lib/format.js";
import { Thumb } from "./thumb.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";

type Versions = Answer<"getFrameSetVersions">;
type Version = Schema<"SetVersion">;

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
    .then((answer) => { versions.setAnswer(answer); setShown(null); showBanner.done(t("{what} is the current", { what: answer.made.what })); })
    .catch(showBanner.error);
  const frameUrl = (at: number, width: number) => api.framesets.thumbUrl(set.project_path, set.name, width, at, on);
  return { held, shown, on, setShown, count: version ? version.count : set.count, makeCurrent, frameUrl };
}

// A version's line under its name: what it was made by, and whether it is the current one.
function metaOf(version: Version, held: Versions): string {
  const marks = [
    version.n === held.current && t("the current"),
    version.n === held.edit_base && version.n !== held.current && t("edit works on it"),
    version.detail,
  ].filter(Boolean);
  return marks.join(" · ") || tn(version.count, "{n} frame", "{n} frames");
}

function VersionCard({ version, held, project, name, isShown, onShow }: { version: Version; held: Versions; project: string; name: string; isShown: boolean; onShow: () => void }): JSX.Element {
  return (
    <div class={"hist-card" + (isShown ? " on" : "")}>
      <button type="button" class="hist-card-main" aria-pressed={isShown} title={t("play this version's frames")} onClick={onShow}>
        <span class="hist-thumb" style="--hist-thumb:40px">
          <Thumb src={api.framesets.thumbUrl(project, name, 80, 0, version.n)} /></span>
        <span class="hist-card-text">
          <span class="hist-card-title"><b class="mono">{versionLabel(version.n)}</b> {version.what}</span>
          <span class="hist-card-meta">{metaOf(version, held)}</span>
        </span>
        <span class="hist-card-when mono">{version.at ? agoText(version.at, { short: true }) : ""}</span>
      </button>
    </div>
  );
}

// `versions` is the set's `useSetVersions`; `onShow` hears the version to play, null for the current one.
type SetVersionsProps = { project: string; name: string; versions: SetVersionsState; onShow: (n: number | null) => void };

export function SetVersions({ project, name, versions, onShow }: SetVersionsProps): JSX.Element | null {
  const { held, shown } = versions;
  if (!held) return null;
  const isOlder = shown !== null && shown !== held.current;
  return (
    <section class="lbx-block">
      <div class="lbx-label">{t("versions")} <span class="hint">{held.versions.length}</span></div>
      {held.versions.map((version) => <VersionCard key={version.n} version={version} held={held} project={project} name={name}
        isShown={(shown ?? held.current) === version.n} onShow={() => onShow(version.n === held.current ? null : version.n)} />)}
      {isOlder && <div class="fs-version-acts">
        <button type="button" class="btn tonal small" onClick={() => versions.makeCurrent(shown)}>{t("make v{n} the current", { n: shown })}</button>
        <button type="button" class="btn text small" onClick={() => onShow(null)}>{t("show the current")}</button>
      </div>}
    </section>
  );
}
