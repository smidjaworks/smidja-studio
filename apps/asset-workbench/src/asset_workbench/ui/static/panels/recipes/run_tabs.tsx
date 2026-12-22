// The recipes place's runs as tabs (recipes canvas 2026-11-10, 4A3): *all runs* first, then a tab
// per run that goes or waits for you (one waiting for you first) and per run opened from all runs,
// each saying the step it is on and how far it is, then the new run being set up. The shared
// TabStrip, as generate's run tabs; × closes a tab, the run stays in all runs.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { TabStrip } from "../../ui/tab_strip.js";
import type { StripTab } from "../../ui/tab_strip.js";
import { IconList, IconRing } from "../../ui/icons.js";
import { t } from "../../lib/i18n.js";
import { timeText } from "../../lib/format.js";
import { isCutOff, isLive, isWaiting, progressOf, runNumber, stateText, stepLabel } from "./model.js";
import type { Recipe, Run, StepDesc } from "./model.js";

export const ALL = "all";
export const NEW = "new";
// The new-run menu's row that opens the planner's line (the start page).
export const FROM_A_LINE = "from-a-line";

export type RunTabs = { ids: string[]; open: (id: string) => void; close: (id: string) => void };

// Which runs have a tab: each that goes or waits for you joins once (unless its tab was closed),
// each opened from all runs joins until closed; those that wait for you come first.
export function useRunTabs(runs: ReadonlyArray<Run>): RunTabs {
  const [opened, setOpened] = useState<string[]>([]);
  const [closed, setClosed] = useState<string[]>([]);
  useEffect(() => {
    const going = runs.filter((run) => (isLive(run) || isWaiting(run)) && !closed.includes(run.id)).map((run) => run.id);
    if (going.some((id) => !opened.includes(id))) setOpened((now) => [...now, ...going.filter((id) => !now.includes(id))]);
  }, [runs]);
  const shown = opened.map((id) => runs.find((run) => run.id === id)).filter((run): run is Run => !!run);
  const ids = [...shown.filter(isWaiting), ...shown.filter((run) => !isWaiting(run))].map((run) => run.id);
  return {
    ids,
    open: (id) => { setClosed((now) => now.filter((other) => other !== id)); setOpened((now) => (now.includes(id) ? now : [...now, id])); },
    close: (id) => { setOpened((now) => now.filter((other) => other !== id)); setClosed((now) => [...now, id]); },
  };
}

type RunTabsProps = {
  runs: Run[];
  tabs: RunTabs;
  recipes: Recipe[];
  descs: Record<string, StepDesc>;
  active: string;
  // The new run's tab: its recipe's name or the plan's, and what it is; null while none is set up.
  fresh: { name: string; sub?: string } | null;
  onOpen: (id: string) => void;
  onClose: (ids: ReadonlyArray<string>) => void;
  onNew: (id: string) => void;
};

export function RecipeRunTabs({ runs, tabs, recipes, descs, active, fresh, onOpen, onClose, onNew }: RunTabsProps): JSX.Element {
  const shown = tabs.ids.map((id) => runs.find((run) => run.id === id)).filter((run): run is Run => !!run);
  const all: StripTab = { id: ALL, name: t("all runs"), lead: <IconList size="sm" />, count: runs.length, fixed: true };
  const setUp: StripTab[] = fresh ? [{ id: NEW, ...fresh, kind: "k-recipe", closeLabel: t("close the new run") }] : [];
  return (
    <TabStrip label={t("runs")} className="rc-tabs" tabs={[all, ...shown.map((run) => runTab(run, runs, descs, shown)), ...setUp]} active={active}
      onOpen={onOpen} onClose={(id) => onClose([id])} onCloseMany={onClose} closeTitle={t("close this tab; the run stays in all runs")}
      newLabel={t("new run")} newTitle={t("run a recipe, or plan one from a line")} newItems={newItems(recipes)} onNew={onNew} />
  );
}

// A run's tab: its name (with its number when another tab has the same name), the step it is on
// (or when it ended), a ring of its steps done and how far it is, or that it waits for you.
function runTab(run: Run, runs: ReadonlyArray<Run>, descs: Record<string, StepDesc>, shown: ReadonlyArray<Run>): StripTab {
  const { done, total, at } = progressOf(run);
  const number = runNumber(runs, run);
  const isTwin = shown.some((other) => other.id !== run.id && other.label === run.label);
  const isEnded = !isLive(run) && !isWaiting(run);
  const sub = at ? stepLabel(descs[at.step], at.step) : isEnded ? timeText(run.ended_at) : stateText(run.state);
  const tail = isWaiting(run) ? <span class="rt-waiting">{t("waits for you")}</span>
    : isEnded || isCutOff(run) ? <span class="rt-count">{stateText(run.state)}</span> : <span class="rt-progress">{done}/{total}</span>;
  return {
    id: run.id, name: isTwin ? t("{name} · run {n}", { name: run.label, n: number }) : run.label, sub, tail, kind: isWaiting(run) ? "k-wait" : run.state === "failed" ? "k-failed" : "k-recipe",
    lead: <IconRing className="rt-ring" size="md" percent={total ? (done * 100) / total : 0} spin={run.state === "waiting"} />,
    title: t("run {n} · started {when}", { n: number, when: timeText(run.started_at ?? run.asked_at) }),
    closeLabel: t("close {name}", { name: run.label }),
  };
}

// + new run: plan one from a line, or open a recipe to run.
function newItems(recipes: ReadonlyArray<Recipe>): MenuItem[] {
  return [{ id: FROM_A_LINE, label: t("plan it from a line…") }, ...(recipes.length ? ["divider" as const] : []),
    ...recipes.map((r) => ({ id: r.id, label: r.name, desc: r.builtin ? t("built in") : t("yours") }))];
}
