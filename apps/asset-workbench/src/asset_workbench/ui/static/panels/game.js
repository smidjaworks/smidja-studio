"use strict";

// The game place (canvas 2026-10-24, 2A), at the foot of the rail: the open game's plumbing, a
// tab each. disk (what it takes, and prune), pipelines (the ComfyUI presets it can use, and
// whose they are), footage sources (the folders it reads), tags (its one vocabulary of tags) and about (its name, folder and view). What
// holds for every game (ComfyUI, the LLM, programs, the look) stays in the title bar's settings.
// The tab is the address's `?tab=`, so a link can open one (generate's "manage pipelines…").

import { html } from "../lib/html.js";
import { setHashParams, useHashParam } from "../lib/route.js";
import { Tabs } from "../ui/tabs.js";
import { PageHead } from "../ui/page_head.js";
import { EmptyState } from "../ui/empty.js";
import { IconSliders } from "../ui/icons.js";
import { DiskTab } from "./disk.js";
import { PipelinesTab } from "../shared/pipelines_table.js";
import { SourcesPanel } from "../shared/games.js";
import { TagsTab } from "../shared/tags_tab.js";
import { AboutTab } from "./game_about.js";

export const GAME_TABS = [
  ["disk", "disk"],
  ["pipelines", "pipelines"],
  ["sources", "footage sources"],
  ["tags", "tags"],
  ["about", "about"],
];

// `game` is the open game's name and `folder` its folder (none open: the landing has no rail,
// but an address can still land here); `pipeline` the ref generate uses.
export function GamePlace({ game, folder, version, onChanged, pipeline, onPipelineCleared }) {
  const asked = useHashParam("tab");
  const tab = GAME_TABS.some(([id]) => id === asked) ? asked : "disk";
  const choose = (id) => setHashParams({ tab: id === "disk" ? null : id });
  return html`<div class="stage">
    <${PageHead} title="game" hint=${`${game || "no game open"} · what it is made of, and what it takes on disk`} />
    <div class="stage-body">
      ${!folder
        ? html`<${EmptyState} icon=${IconSliders} title="no game open">Open a game to see its disk, pipelines and footage.<//>`
        : html`<${Tabs} className="game-tabs" label="the game's settings" tabs=${GAME_TABS} value=${tab} onChange=${choose} />
          ${tab === "disk" && html`<${DiskTab} game=${game} version=${version} onChanged=${onChanged} />`}
          ${tab === "pipelines" && html`<${PipelinesTab} current=${pipeline} onCleared=${onPipelineCleared} onChanged=${onChanged} />`}
          ${tab === "sources" && html`<${SourcesPanel} onChanged=${onChanged} />`}
          ${tab === "tags" && html`<${TagsTab} />`}
          ${tab === "about" && html`<${AboutTab} game=${game} folder=${folder} />`}`}
    </div>
  </div>`;
}
