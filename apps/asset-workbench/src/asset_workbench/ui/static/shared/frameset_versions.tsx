// A frame set's versions in its viewer (build places rethink canvas 2026-11-17, K2): one history
// card per version, newest first, the current one marked. A click on one plays its frames on the
// stage (`onShow`); *make it the current* on an older one goes back to it, a version on top
// (versions.py), and *show the current* returns to what the set is now.

import type { JSX } from "preact";
import { useBanner } from "../ui/banner.js";
import { useAnswer } from "../lib/hooks.js";
import { agoText } from "../lib/format.js";
import * as api from "../lib/api.js";
import { t, tn } from "../lib/i18n.js";

type Versions = Answer<"getFrameSetVersions">;
type Version = Schema<"SetVersion">;

// `onShow` hears the version to play (its number and frame count), null for the current one.
export type ShownVersion = { n: number; count: number };
type SetVersionsProps = { project: string; name: string; shown: number | null; onShow: (version: ShownVersion | null) => void };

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
          <img loading="lazy" alt="" src={api.catalog.framesetThumbUrl(project, name, 80, 0, version.n)} /></span>
        <span class="hist-card-text">
          <span class="hist-card-title"><b class="mono">v{version.n}</b> {version.what}</span>
          <span class="hist-card-meta">{metaOf(version, held)}</span>
        </span>
        <span class="hist-card-when mono">{version.at ? agoText(version.at, { short: true }) : ""}</span>
      </button>
    </div>
  );
}

export function SetVersions({ project, name, shown, onShow }: SetVersionsProps): JSX.Element | null {
  const showBanner = useBanner();
  const versions = useAnswer(() => api.framesets.versions(project, name), [project, name], { onError: showBanner.error });
  const held = versions.answer;
  if (!held) return null;
  const isOlder = shown !== null && shown !== held.current;
  const makeCurrent = () => api.framesets.makeCurrent(project, name, shown as number) // an older one is shown
    .then((answer) => { versions.setAnswer(answer); onShow(null); showBanner.done(t("{what} is the current", { what: answer.made.what })); })
    .catch(showBanner.error);
  return (
    <section class="lbx-block">
      <div class="lbx-label">{t("versions")} <span class="hint">{held.versions.length}</span></div>
      {held.versions.map((version) => <VersionCard key={version.n} version={version} held={held} project={project} name={name}
        isShown={(shown ?? held.current) === version.n} onShow={() => onShow(version.n === held.current ? null : { n: version.n, count: version.count })} />)}
      {isOlder && <div class="fs-version-acts">
        <button type="button" class="btn tonal small" onClick={makeCurrent}>{t("make v{n} the current", { n: shown })}</button>
        <button type="button" class="btn text small" onClick={() => onShow(null)}>{t("show the current")}</button>
      </div>}
    </section>
  );
}
