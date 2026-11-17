// What each place of the rail (panels/places.js) draws; "projects" is the open project's steps
// (app/step_views.tsx). A new place is an item in lib/nav.json and a view here.

import type { JSX } from "preact";
import * as api from "../lib/api.js";
import { isPlace } from "../lib/route.js";
import { AssetsView } from "../stages/assets/assets.js";
import { kindsOn } from "../stages/assets/import_model.js";
import { CatalogView } from "../stages/catalog/catalog.js";
import { PromptsPlace } from "../panels/prompts_place.js";
import { GamePlace } from "../panels/game.js";
import { LevelsPlace } from "../panels/level/levels.js";
import { StoryPlace } from "../panels/story/story.js";
import { BoardPlace, showOnBoard } from "../panels/board/board.js";
import { FrameSetsPlace } from "../panels/frame_sets.js";
import { RecipesPlace } from "../panels/recipes/recipes.js";
import { GuideView } from "../panels/guide_place.js";
import { ProjectsView } from "./step_views.js";
import type { GenerateTabsAnswer } from "./generate_tabs.js";
import type { Shell } from "./shell.js";
import { sendVariant } from "./variant_generate.js";

type PlaceViewProps = { shell: Shell; gameLabel: string | null };
type PlaceViewDraw = (props: PlaceViewProps) => JSX.Element;

// The board; its hand-off goes on to generate (panels/board/handoff.tsx).
function BoardView({ shell }: PlaceViewProps): JSX.Element {
  const { core, actions, generateTabs: tabs } = shell;
  return (
    <BoardPlace key={"board:" + core.activeId} onGenerate={() => actions.goPlace("generate")}
      tabs={tabs.tabs} workflows={tabs.workflows} onTabs={(answer: GenerateTabsAnswer) => tabs.takeTabs(answer)}
      onOpenTab={(id: string) => api.generate.openTab(id).then((answer) => { core.place.setPlace("projects"); tabs.takeTabs(answer, "prompts"); }).catch(tabs.handleError)}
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
      onToPrompts={(row) => { sendVariant(shell, row, true); }}
      importing={{ kinds: kindsOn(settings), listFirst: !!settings?.import_list_first }} />
  );
}

function GameView({ shell, gameLabel }: PlaceViewProps): JSX.Element {
  const { core } = shell;
  const { studio, version, bump } = core.projects;
  return (
    <GamePlace key={"game:" + core.asks.visit} game={gameLabel} folder={studio && studio.folder} version={version}
      onChanged={bump} pipeline={core.pipelines.activePipeline}
      onPipelineCleared={() => core.pipelines.setPipelineOf(core.activeId, null)} />
  );
}

function CatalogPlaceView({ shell }: PlaceViewProps): JSX.Element {
  const { core, actions, generateTabs: tabs } = shell;
  return (
    <div class="project">
      <CatalogView key={"catalog:" + core.asks.visit} catalog={core.catalog} onOpenSet={actions.openFrameSet}
        onUseProject={actions.openProjectAt}
        onOpenBoard={(boardId: string, ids: string[]) => { showOnBoard(boardId, ids); actions.goPlace("board"); }}
        onSoundTab={(answer: GenerateTabsAnswer) => { core.place.setPlace("projects"); tabs.takeTabs(answer, "pipeline"); }} />
    </div>
  );
}

const PLACE_VIEWS: Record<string, PlaceViewDraw> = {
  board: BoardView,
  assets: AssetsPlaceView,
  prompts: ({ shell, gameLabel }) => <PromptsPlace key={"prompts:" + shell.core.asks.visit + ":" + shell.core.activeId} game={gameLabel} />,
  framesets: ({ shell, gameLabel }) => (
    <FrameSetsPlace game={gameLabel} version={shell.core.projects.version} onChanged={shell.core.projects.bump}
      onOpenSet={(opened) => shell.actions.openFrameSet(opened, null)} onBack={() => shell.core.place.setPlace("projects")} />
  ),
  recipes: ({ shell }) => (
    <RecipesPlace key={"recipes:" + shell.core.asks.visit + ":" + shell.core.activeId}
      onOpenTab={(id: string) => api.generate.openTab(id).then((answer) => { shell.core.place.setPlace("projects"); shell.generateTabs.takeTabs(answer, "prompts"); }).catch(shell.generateTabs.handleError)}
      onAssets={() => shell.actions.goPlace("assets")} />
  ),
  game: GameView,
  levels: ({ shell }) => <LevelsPlace version={shell.core.projects.version} onChanged={shell.core.projects.bump} />,
  story: ({ shell }) => <StoryPlace version={shell.core.projects.version} onChanged={shell.core.projects.bump}
    onOpenCharacter={(id) => shell.actions.openInCatalog("character", id)} />,
  catalog: CatalogPlaceView,
  guide: ({ shell }) => <GuideView key={"guide:" + shell.core.asks.visit} />,
  projects: ProjectsView,
};

// The place shown; with no game open, only the projects' view (the landing page).
export function PlaceView({ shell, gameLabel }: PlaceViewProps): JSX.Element {
  const { place } = shell.core.place;
  const isProjectShown = shell.core.projects.hasFolder === true;
  const View = (isProjectShown && Object.hasOwn(PLACE_VIEWS, place) && PLACE_VIEWS[place]) || PLACE_VIEWS.projects;
  return <View shell={shell} gameLabel={gameLabel} />;
}
