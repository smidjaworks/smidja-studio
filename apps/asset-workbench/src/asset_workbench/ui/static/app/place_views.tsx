// What each place of the rail (panels/places.js) draws; "projects" is the open project's steps
// (app/step_views.tsx). A new place is an item in lib/nav.json and a view here; the jobs page is a
// view here that nav.json does not list (lib/route.ts, JOBS_PLACE).

import type { JSX } from "preact";
import { isPlace } from "../lib/route.js";
import { AssetsView } from "../stages/assets/assets.js";
import { kindsOn } from "../stages/assets/import_model.js";
import { CatalogView } from "../stages/catalog/catalog.js";
import { pipelineTitle } from "../stages/generate_tabs.js";
import { PromptsPlace } from "../panels/prompts_place.js";
import { GamePlace } from "../panels/game.js";
import { LevelsPlace } from "../panels/level/levels.js";
import { StoryPlace } from "../panels/story/story.js";
import { SoundPlace } from "../panels/sound/place.js";
import { BoardPlace, showOnBoard } from "../panels/board/board.js";
import { RecipesPlace } from "../panels/recipes/recipes.js";
import { JobsPage } from "../panels/jobs/page.js";
import { GuideView } from "../panels/guide_place.js";
import { ProjectsView } from "./step_views.js";
import type { GenerateTabsAnswer } from "./generate_tabs.js";
import type { Shell } from "./shell.js";
import { goesTo, sendMoreLike } from "./variant_generate.js";
import { openInAssets } from "../shared/open_assets.js";

type PlaceViewProps = { shell: Shell; gameLabel: string | null };
type PlaceViewDraw = (props: PlaceViewProps) => JSX.Element;

// The board; its hand-off goes on to generate (panels/board/handoff.tsx).
function BoardView({ shell }: PlaceViewProps): JSX.Element {
  const { core, actions, generateTabs: tabs } = shell;
  return (
    <BoardPlace key={"board:" + core.activeId} onGenerate={() => actions.goPlace("generate")}
      tabs={tabs.tabs} workflows={tabs.workflows} onTabs={(answer: GenerateTabsAnswer) => tabs.takeTabs(answer)}
      onOpenTab={(id: string) => tabs.openOn(id, "prompts")}
      onCatalog={isPlace("catalog") ? actions.openInCatalog : null} onOpenSet={actions.openFrameSet} />
  );
}

// The assets stage names only what it hands over of a build; every build, extract and move answer
// also carries the frames and notes the banner counts.
type AssetsBuilt = (result: { name: string; notes?: string[] }, then: string) => void;
const builtFromAssets = (actions: Shell["actions"]): AssetsBuilt => actions.built as AssetsBuilt;

function AssetsPlaceView({ shell, gameLabel }: PlaceViewProps): JSX.Element {
  const { core, actions, generateTabs: tabs } = shell;
  const { studio } = core.projects;
  const { settings } = shell.settingsDialog;
  return (
    <AssetsView key={"assets:" + core.asks.visit + ":" + core.activeId} game={gameLabel} folder={studio && studio.folder}
      tabNames={tabs.names} workflows={tabs.workflows} onChanged={shell.review.bumpAssets} onBuilt={builtFromAssets(actions)}
      onCatalog={isPlace("catalog") ? actions.madeInCatalog : null}
      onRecipes={isPlace("recipes") ? () => actions.goPlace("recipes") : null}
      onToPrompts={(rows) => { void sendMoreLike(shell, rows); }} moreTo={(row) => goesTo(shell, row)}
      onOpenSet={(opened) => actions.openFrameSet(opened, opened.sheet ? "pack" : "edit")}
      importing={{ kinds: kindsOn(settings), listFirst: !!settings?.import_list_first }} />
  );
}

function GameView({ shell, gameLabel }: PlaceViewProps): JSX.Element {
  const { core } = shell;
  const { studio, version, bump } = core.projects;
  return (
    <GamePlace key={"game:" + core.asks.visit + ":" + core.activeId} game={gameLabel} gameId={core.activeId} folder={studio && studio.game_folder} isGodot={!!studio && studio.godot}
      version={version} onChanged={bump} onOpenHit={shell.actions.openHit} onMoved={(id) => shell.actions.openEntry(id, undefined, true)} pipeline={core.pipelines.activePipeline}
      onPipelineCleared={() => core.pipelines.setPipelineOf(core.activeId, null)} />
  );
}

function CatalogPlaceView({ shell }: PlaceViewProps): JSX.Element {
  const { core, actions, generateTabs: tabs } = shell;
  return (
    <div class="project">
      <CatalogView key={"catalog:" + core.asks.visit + ":" + core.activeId} catalog={core.catalog} onOpenSet={actions.openFrameSet}
        onUseProject={actions.openProjectAt}
        onOpenBoard={(boardId: string, ids: string[]) => { showOnBoard(boardId, ids); actions.goPlace("board"); }}
        onSoundTab={(answer: GenerateTabsAnswer) => tabs.showTabs(answer, "pipeline")} />
    </div>
  );
}

// The jobs page (#/jobs, no place of the rail): its render's *open in generate →* opens the tab
// it was asked in, on its render step; a render asked again's *its picture in assets →* opens the
// assets on the asset it is one more of.
function JobsView({ shell }: PlaceViewProps): JSX.Element {
  const { generateTabs: tabs, jobsPage } = shell;
  const openGenerate = (tab: string): void => { void tabs.openOn(tab, "generate"); };
  const ways = { onOpenGenerate: openGenerate, onOpenAsset: openInAssets, pipelineOf: (workflow: string) => pipelineTitle(tabs.workflows, workflow) };
  return <JobsPage rows={shell.jobs.rows} counts={shell.jobs.counts} backLabel={jobsPage.backLabel}
    onBack={jobsPage.back} ways={ways} />;
}

const PLACE_VIEWS: Record<string, PlaceViewDraw> = {
  board: BoardView,
  assets: AssetsPlaceView,
  prompts: ({ shell, gameLabel }) => <PromptsPlace key={"prompts:" + shell.core.asks.visit + ":" + shell.core.activeId} game={gameLabel} />,
  recipes: ({ shell }) => (
    <RecipesPlace key={"recipes:" + shell.core.asks.visit + ":" + shell.core.activeId}
      onOpenTab={(id: string) => shell.generateTabs.openOn(id, "prompts")}
      onAssets={() => shell.actions.goPlace("assets")} />
  ),
  game: GameView,
  levels: ({ shell }) => <LevelsPlace key={"levels:" + shell.core.activeId} version={shell.core.projects.version} onChanged={shell.core.projects.bump} />,
  story: ({ shell }) => <StoryPlace key={"story:" + shell.core.activeId} version={shell.core.projects.version} onChanged={shell.core.projects.bump}
    onOpenCharacter={(id) => shell.actions.openInCatalog("character", id)} />,
  sound: ({ shell }) => <SoundPlace key={"sound:" + shell.core.activeId} version={shell.core.projects.version} onChanged={shell.core.projects.bump}
    onOpenCharacter={isPlace("catalog") ? (id) => shell.actions.openInCatalog("character", id) : null}
    onOpenSounds={isPlace("catalog") ? (id) => shell.actions.openInCatalog("character", id, "sounds") : null} />,
  catalog: CatalogPlaceView,
  guide: ({ shell }) => <GuideView key={"guide:" + shell.core.asks.visit} />,
  jobs: JobsView,
  projects: ProjectsView,
};

// The place shown; with no game open, only the projects' view (the landing page).
export function PlaceView({ shell, gameLabel }: PlaceViewProps): JSX.Element {
  const { place } = shell.core.place;
  const isProjectShown = shell.core.projects.hasFolder === true;
  const View = (isProjectShown && Object.hasOwn(PLACE_VIEWS, place) && PLACE_VIEWS[place]) || PLACE_VIEWS.projects;
  return <View shell={shell} gameLabel={gameLabel} />;
}
