// The recipes place's start page (recipes empty-state canvas 2026-11-09, C): with no run going
// and nothing chosen, the place asks what the board should become. A line goes to the planner,
// whose plan opens the place on it as its draft; or a recipe opens from the list under it.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { PageHead } from "../../ui/page_head.js";
import { EmptyState } from "../../ui/empty.js";
import { Chip } from "../../ui/chip.js";
import { IconAlert, IconRepeat } from "../../ui/icons.js";
import { ListRow, ListRows } from "../../ui/list_row.js";
import { AgentCompose } from "../../shared/agent_log.js";
import { placeItem } from "../../lib/route.js";
import { errorText, t, tn, tw, w } from "../../lib/i18n.js";
import { MadeOn } from "./head.js";
import type { Group } from "./board_scope.js";
import type { Planner } from "./planner.js";
import { runsOf, stepLabel, stripSteps } from "./model.js";
import type { Recipe, Run, RunTarget, StepDesc } from "./model.js";

// Lines to start from; a click puts one in the planner's box, to send or change.
const STARTS = [w("a walk cycle of the hero"), w("icons for every note on the board"), w("a sound for each picture")];

const TAKES: Record<string, string> = { board: w("on a board"), prompt: w("on a prompt"), clip: w("on a clip"), still: w("on a still") };

type StartProps = {
  recipes: Recipe[];
  runs: Run[];
  descs: Record<string, StepDesc>;
  groups: Group[];
  target: RunTarget;
  onTarget: (target: RunTarget) => void;
  planner: Planner;
  onRecipe: (recipeId: string) => void;
  // Why the recipes could not be read, and reading them again.
  failed: unknown;
  onRetry: () => void;
};

export function RecipesStart({ recipes, runs, descs, groups, target, onTarget, planner, onRecipe, failed, onRetry }: StartProps): JSX.Element {
  const builtin = recipes.filter((r) => r.builtin).length;
  return (
    <>
      <PageHead title={t("recipes")} place={placeItem("recipes")} count={tn(recipes.length, "{n} recipe", "{n} recipes")}
        hint={recipes.length > builtin ? t("{builtin} built in · {yours} yours", { builtin, yours: recipes.length - builtin }) : t("built in")} />
      <div class="rc-start">
        <EmptyState icon={IconRepeat} title={t("what should the board become?")}>
          {t("Say it, and the planner splits it into steps you can change before they run. Or open a recipe.")}
        </EmptyState>
        <PlanLine groups={groups} target={target} onTarget={onTarget} planner={planner} />
        {failed
          ? <EmptyState inline icon={IconAlert} title={t("the recipes could not be read")}
            action={<button type="button" class="btn tonal small" onClick={onRetry}>{t("read them again")}</button>}>{errorText(failed)}</EmptyState>
          : <RecipeList recipes={recipes} runs={runs} descs={descs} onRecipe={onRecipe} />}
      </div>
    </>
  );
}

type PlanLineProps = Pick<StartProps, "groups" | "target" | "onTarget" | "planner">;

// The planner's box, what the plan is made on, and the lines to start from.
function PlanLine({ groups, target, onTarget, planner }: PlanLineProps): JSX.Element {
  const [line, setLine] = useState("");
  const ask = () => planner.ask(line, null);
  const last = planner.exchanges[planner.exchanges.length - 1];
  const isEmpty = !!last?.planned && !planner.isBusy && last.planned.steps.length === 0;
  return (
    <>
      <div class="rc-start-line">
        <AgentCompose rows={3} label={t("tell the planner")} value={line} placeholder={t("say what to make: a walk cycle of the hero, icons for the notes…")}
          onLine={setLine} onSend={ask} disabled={planner.isBusy} />
        <div class="rc-start-foot">
          <MadeOn groups={groups} target={target} onTarget={onTarget} />
          <span class="hint grow">{planner.isBusy ? t("planning…") : t("enter sends · shift+enter a new line")}</span>
          <button type="button" class="btn filled small" disabled={planner.isBusy || !line.trim()} onClick={ask}>{t("plan it")}</button>
        </div>
        {isEmpty && <span class="hint">{last.planned?.said || t("the model planned nothing")}</span>}
      </div>
      <div class="bd-chat-starts">{STARTS.map((start) => <Chip key={start} onClick={() => setLine(tw(start))}>{tw(start)}</Chip>)}</div>
    </>
  );
}

type RecipeListProps = Pick<StartProps, "recipes" | "runs" | "descs" | "onRecipe">;

function RecipeList({ recipes, runs, descs, onRecipe }: RecipeListProps): JSX.Element {
  return (
    <div class="rc-start-recipes">
      <span class="card-label">{t("or open a recipe")}</span>
      <ListRows label={t("recipes")}>
        {recipes.map((recipe) => {
          const steps = stripSteps(recipe.steps);
          return <ListRow key={recipe.id} name={recipe.name} kind={recipe.builtin ? null : t("yours")} onOpen={() => onRecipe(recipe.id)}
            line={steps.map((s) => stepLabel(descs[s.step], s.step)).join(" · ")} what={whatOf(recipe, steps.length, runsOf(runs, recipe.id).length)} />;
        })}
      </ListRows>
    </div>
  );
}

// What a recipe runs on, how many steps it has, and how often it ran here.
function whatOf(recipe: Recipe, steps: number, ran: number): string {
  const parts = [TAKES[recipe.takes] ? tw(TAKES[recipe.takes]) : recipe.takes, tn(steps, "{n} step", "{n} steps")];
  if (ran) parts.push(tn(ran, "{n} run", "{n} runs"));
  return parts.join(" · ");
}
