// The generate place's tabs, each a run setup of its own (stages/generate_tabs.js): the
// pipeline, prompts and render steps are the active tab's, and every tab's renders share
// the project's line. Switching tabs draws those steps again for the tab now active.

import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { loadPrefs } from "../lib/prefs.js";
import { t, tn } from "../lib/i18n.js";
import { tabNames } from "../stages/generate_tabs.js";
import { useWorkflowList } from "../shared/edit_workflows.js";
import type { ShellCore } from "./core.js";

export type GenerateTabsAnswer = Answer<"getGenerateTabs">;
export type Workflow = Answer<"listWorkflows">["workflows"][number];
const NO_WORKFLOWS: Workflow[] = [];

// The tabs and the pipelines they can use, read again for each project and after each save.
function useTabReads(core: ShellCore) {
  const { studio, version } = core.projects;
  const { activePipeline } = core.pipelines;
  const [tabs, setTabs] = useState<GenerateTabsAnswer | null>(null);
  useEffect(() => {
    if (!studio) { setTabs(null); return; }
    api.generate.tabs().then(setTabs).catch(() => setTabs(null));
  }, [studio && studio.folder, version]);
  // A pipeline imported in its step's dialog is chosen there too, so the list is read on a choice.
  const [workflows] = useWorkflowList([studio && studio.folder, version, activePipeline], { when: !!studio, empty: [] });
  return { tabs, setTabs, workflows: workflows || NO_WORKFLOWS };
}

// Each generate tab's name by id, open or closed, for the assets' run groups and filters.
function namesOf(tabs: GenerateTabsAnswer | null, workflows: Workflow[]): Record<string, string> {
  if (!tabs) return {};
  const named: Record<string, { name: string }> = tabNames([...tabs.tabs, ...tabs.closed], workflows);
  return Object.fromEntries(Object.entries(named).map(([id, tab]) => [id, tab.name]));
}

// The tabs `ids` closed one after another, `onAnswer` hearing each. One tab always stays: when all
// go, a blank one opens in the place of the last.
async function closeEach(ids: ReadonlyArray<string>, open: number, onAnswer: (answer: GenerateTabsAnswer) => void): Promise<void> {
  for (const [at, id] of ids.entries()) {
    if (at === open - 1) onAnswer(await api.generate.newTab("blank", {}));
    onAnswer(await api.generate.closeTab(id));
  }
}

export function useGenerateTabs(core: ShellCore) {
  const { showBanner, activeId } = core;
  const { tabs, setTabs, workflows } = useTabReads(core);
  // The "every pipeline" dialog a new tab is started from, when it is up.
  const [isEveryAsked, setEveryAsked] = useState(false);
  // The answer of a change to the tabs: the active one's pipeline is the stepper's now.
  const takeTabs = (answer: GenerateTabsAnswer, step?: string | null) => {
    setTabs(answer);
    const tab = answer.tabs.find((one) => one.id === answer.active);
    core.pipelines.setPipelineOf(activeId, tab ? tab.pipeline : null);
    if (step) core.steps.setStage(activeId, step);
    core.projects.bump();
  };
  const handleError = (error: Error) => showBanner.error(error);
  // The same from another place: the project's steps come up on `step`.
  const showTabs = (answer: GenerateTabsAnswer, step: string) => { core.place.setPlace("projects"); takeTabs(answer, step); };
  return {
    tabs, setTabs, workflows, isEveryAsked, setEveryAsked, takeTabs, showTabs, handleError, names: namesOf(tabs, workflows),
    open: (id: string) => api.generate.openTab(id).then((answer) => takeTabs(answer)).catch(handleError),
    openOn: (id: string, step: string) => api.generate.openTab(id).then((answer) => showTabs(answer, step)).catch(handleError),
    // A new tab opens on the step it needs next: a pipeline, else prompts; a copy stays where it is.
    // A duplicate's knobs were copied on the server, so the remembered choices are read again first.
    add: (start: string, opts: { pipeline?: string } = {}) => api.generate.newTab(start, opts)
      .then((answer) => loadPrefs().then(() => takeTabs(answer, start === "this" ? null : opts.pipeline ? "prompts" : "pipeline")))
      .catch(handleError),
    close: (id: string) => api.generate.closeTab(id)
      .then((answer) => { takeTabs(answer); showBanner.done(t("closed the tab; its renders stay in the assets, and + new tab can reopen it")); })
      .catch(handleError),
    // Several closed at once; `going` of those asked for stay, their renders in the line.
    closeMany: async (ids: ReadonlyArray<string>, going: number) => {
      const open = tabs ? tabs.tabs.length : 0;
      let last: GenerateTabsAnswer | null = null;
      await closeEach(ids, open, (answer) => { last = answer; }).catch(handleError);
      if (last) takeTabs(last, ids.length === open ? "pipeline" : null);
      if (going) showBanner.info(tn(going, "{n} tab stays open: its renders are still in the line", "{n} tabs stay open: their renders are still in the line"));
    },
    reopen: (id: string) => api.generate.reopenTab(id).then((answer) => takeTabs(answer)).catch(handleError),
    // Renamed in its dialog, which shows a refusal itself, so the error is not caught here.
    rename: (id: string, name: string) => api.generate.renameTab(id, name).then(setTabs),
    // The pipeline step's choice: the stepper's at once, then the tabs as the server has them.
    setPipeline: (ref: string) => {
      core.pipelines.setPipelineOf(activeId, ref);
      api.generate.setPipeline(ref).then(() => api.generate.tabs()).then(setTabs).catch(handleError);
    },
  };
}

export type GenerateTabs = ReturnType<typeof useGenerateTabs>;
