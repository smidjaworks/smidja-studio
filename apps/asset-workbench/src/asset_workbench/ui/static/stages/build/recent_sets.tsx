// A frame place with no set open (editor tabs canvas 2026-12-22, Q2 B): under the tab row, the sets
// closed lately, newest first, to open again on the mode they were left on, as the games page
// lists the games opened lately (its *opened 3 days ago*, here *closed …*); then the ways to
// assets. With none closed lately, Q2 A's start: the doors to a clip, a set, a folder.

import type { JSX } from "preact";
import { EmptyState } from "../../ui/empty.js";
import { IconFilm } from "../../ui/icons.js";
import { ListRow, ListRows } from "../../ui/list_row.js";
import { agoText } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { SetThumb, framesOf } from "./set_tabs.js";
import type { BuildState } from "./build_setbar.js";
import type { BuildBase } from "./build.js";
import type { OpenSetTabs } from "./use_open_sets.js";
import type { Recent } from "./open_tabs.js";

// How many of the sets closed lately are offered.
const SHOWN = 6;

type NothingOpenProps = { build: BuildBase; state: BuildState; tabs: OpenSetTabs };

function RecentRow({ state, recent, onOpen }: { state: BuildState; recent: Recent; onOpen: () => void }): JSX.Element {
  const set = state.sets.find((one) => one.name === recent.name);
  const kind = [recent.version && `v${recent.version}`, recent.mark].filter(Boolean).join(" · ");
  const when = agoText(recent.at);
  const line = [set && tn(framesOf(state, set), "{n} frame", "{n} frames"), when && t("closed {when}", { when })].filter(Boolean).join(" · ");
  return <ListRow lead={<SetThumb name={recent.name} />} name={recent.name} kind={kind || undefined} line={line} onOpen={onOpen} />;
}

// To the assets, on a kind of theirs (the clips, the frame sets).
const toAssets = (build: BuildBase, kind: string) => () => build.props.onBack?.({ place: "assets", params: { state: "all", kind } });

export function NothingOpen({ build, state, tabs }: NothingOpenProps): JSX.Element {
  const names = new Set(state.sets.map((set) => set.name));
  const recent = (tabs.open ? tabs.open.recent : []).filter((one) => names.has(one.name)).slice(0, SHOWN);
  if (!recent.length) {
    return <EmptyState className="start-build nothing-open" icon={IconFilm} title={t("no frame set open")}
      action={<div class="start-doors">
        <button type="button" class="btn filled" onClick={toAssets(build, "clip")}>{t("pick frames from a clip →")}</button>
        <button type="button" class="btn tonal" onClick={build.props.onManage}>{t("open a frame set →")}</button>
        <button type="button" class="btn tonal" onClick={() => build.sheets.open("importing", "folder")}>{t("import a folder…")}</button>
      </div>}>{t("a set opens here from assets: pick frames from a clip, or open a set you made")}</EmptyState>;
  }
  return <EmptyState className="start-build nothing-open" icon={IconFilm} title={t("no frame set open")}
    action={<>
      <ListRows className="recent-sets" label={t("open lately")}>
        {recent.map((one) => <RecentRow key={one.name} state={state} recent={one} onOpen={() => tabs.openSet(one.name, one.mode)} />)}
      </ListRows>
      <div class="start-doors">
        <button type="button" class="btn tonal" onClick={build.props.onManage}>{t("all frame sets, in assets →")}</button>
        <button type="button" class="btn tonal" onClick={toAssets(build, "clip")}>{t("pick frames from a clip →")}</button>
      </div>
    </>}>{t("open one you had open, or one from assets")}</EmptyState>;
}
