// The game place (canvas 2026-10-24, 2A), at the foot of the rail: the open game's plumbing, a
// tab each. disk (what it takes, and prune), pipelines (the ComfyUI presets it can use, and
// whose they are), footage sources (the folders it reads), tags (its one vocabulary of tags), licences (the files in the
// game's folder and the models they came from) and about (its name, folder and view). What
// holds for every game (ComfyUI, the LLM, programs, the look) stays in the title bar's settings.
// The tab is the address's `?tab=`, so a link can open one (generate's "manage pipelines…").

import type { JSX } from "preact";
import { setHashParams, useHashParam } from "../lib/route.js";
import { Tabs } from "../ui/tabs.js";
import { PageHead } from "../ui/page_head.js";
import { EmptyState } from "../ui/empty.js";
import { IconSliders } from "../ui/icons.js";
import { DiskTab } from "./disk.js";
import { PipelinesTab } from "../shared/pipelines_table.js";
import { SourcesPanel } from "../shared/games.js";
import { TagsTab } from "../shared/tags_tab.js";
import { LicencesTab } from "../shared/licences_tab.js";
import { AboutTab } from "./game_about.js";
import { t, tw, w } from "../lib/i18n.js";

// Each tab's id and its name, a marked word drawn with tw().
export const GAME_TABS: [string, string][] = [
  ["disk", w("disk")],
  ["pipelines", w("pipelines")],
  ["sources", w("footage sources")],
  ["tags", w("tags")],
  ["licences", w("licences")],
  ["about", w("about")],
];

type GamePlaceProps = {
  game: string | null;
  folder: string | null;
  version: number;
  onChanged: () => void;
  pipeline: string | null;
  onPipelineCleared: () => void;
};

type GameTabBodyProps = GamePlaceProps & { tab: string };

// The open tab's own page.
function GameTabBody({ tab, game, folder, version, onChanged, pipeline, onPipelineCleared }: GameTabBodyProps): JSX.Element {
  return (
    <>
      {tab === "disk" && <DiskTab game={game} version={version} onChanged={onChanged} />}
      {tab === "pipelines" && <PipelinesTab current={pipeline} onCleared={onPipelineCleared} onChanged={onChanged} />}
      {tab === "sources" && <SourcesPanel onChanged={onChanged} />}
      {tab === "tags" && <TagsTab />}
      {tab === "licences" && <LicencesTab />}
      {tab === "about" && <AboutTab game={game} folder={folder} />}
    </>
  );
}

// `game` is the open game's name and `folder` its folder (none open: the landing has no rail,
// but an address can still land here); `pipeline` the ref generate uses.
export function GamePlace(props: GamePlaceProps): JSX.Element {
  const asked = useHashParam("tab");
  const tab = asked && GAME_TABS.some(([id]) => id === asked) ? asked : "disk";
  const choose = (id: string): void => setHashParams({ tab: id === "disk" ? null : id });
  return (
    <div class="stage">
      <PageHead title={t("game")} hint={`${props.game || t("no game open")} · ${t("what it is made of, and what it takes on disk")}`} />
      <div class="stage-body">
        {!props.folder
          ? <EmptyState icon={IconSliders} title={t("no game open")}>{t("Open a game to see its disk, pipelines and footage.")}</EmptyState>
          : <>
            <Tabs className="game-tabs" label={t("the game's settings")} tabs={GAME_TABS.map(([id, name]) => [id, tw(name)] as const)} value={tab} onChange={choose} />
            <GameTabBody tab={tab} {...props} />
          </>}
      </div>
    </div>
  );
}
