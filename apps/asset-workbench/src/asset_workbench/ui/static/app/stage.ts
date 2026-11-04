// The open project's step and pipeline, per project: which step each project shows, the
// pipeline it renders with (remembered in its own folder), the remembered choices its stages
// start from, and the step it opens on. Kept by project id, so a project opened again comes
// back where it was.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { loadPrefs } from "../lib/prefs.js";
import { loadKeymap } from "../lib/keymaps.js";
import { useViewer } from "../state/progress.js";
import { useRefineLoops } from "../state/refine.js";
import { resumeStage } from "./steps.js";
import type { Start } from "./start.js";
import type { Studio } from "./projects.js";

// A project's key in the per-project tables; none is a key of its own, as it always was.
export const keyOf = (id: string | null): string => String(id);

// Which step each project shows; "animate" opens the sheet step on its animations.
export function useStepState(activeId: string | null) {
  const [stageById, setStageById] = useState<Record<string, string>>({});
  // Raised when "animate" is asked for, so the sheet step opens on its animations.
  const [animationsAsk, setAnimationsAsk] = useState(0);
  const setStage = (id: string | null, name: string) => {
    if (name === "animate") setAnimationsAsk((count) => count + 1);
    setStageById((all) => ({ ...all, [keyOf(id)]: name === "animate" ? "pack" : name }));
  };
  // Null until the project's pipeline is known and the resume effect has picked its step.
  const stage: string | null = stageById[keyOf(activeId)] ?? null;
  return { stageById, stage, setStage, animationsAsk };
}

export type StepState = ReturnType<typeof useStepState>;

type FollowersOptions = { activeId: string | null; prefsKey: string | null; openStep: (name: string) => void; openPrompts: () => void };

// What follows the open project: the strip's "view", the refine loops, and its remembered choices,
// read before its stage is drawn, since the stages start from them; `prefsFor` is the project
// folder they were read for (its id can settle from "cli" to its listed one, which is no reason
// to read them again).
export function useProjectFollowers({ activeId, prefsKey, openStep, openPrompts }: FollowersOptions) {
  // The status strip's "view" takes you back to the stage that owns the job.
  // A refine loop's job belongs to the prompts step, where its row shows it.
  useViewer((name) => openStep(name === "refine" ? "prompts" : name));
  const loops = useRefineLoops();
  loops.setOpener(openPrompts);
  useEffect(() => loops.reset(!!activeId), [activeId]);
  const [prefsFor, setPrefsFor] = useState<string | null | undefined>(undefined);
  useEffect(() => {
    let isLive = true;
    loadPrefs().then(() => { loadKeymap(); if (isLive) setPrefsFor(prefsKey); });
    return () => { isLive = false; };
  }, [prefsKey]);
  return { prefsFor };
}

// Each project remembers its chosen preset in its own folder (pipeline.json), so the choice
// outlives the session; sessionStorage only covers an older project whose choice was made before
// that file existed. `checkedById` names the projects whose saved pipeline has been looked up.
export function usePipelines(studio: Studio | null, activeId: string | null) {
  const [pipelineById, setPipelineById] = useState<Record<string, string | null>>({});
  const [checkedById, setCheckedById] = useState<Record<string, boolean>>({});
  useEffect(() => {
    if (!studio || !activeId || pipelineById[activeId] != null) return;
    const id = activeId;
    const checked = () => setCheckedById((all) => (all[id] ? all : { ...all, [id]: true }));
    api.generate.pipeline().then(({ pipeline }) => {
      let saved = pipeline;
      try {
        saved = saved || sessionStorage.getItem("pipeline:" + studio.folder);
      } catch {
        /* storage can be blocked; the saved file is still honoured */
      }
      if (saved) setPipelineById((all) => (all[id] != null ? all : { ...all, [id]: saved }));
      checked();
    }).catch(checked);
  }, [studio, activeId]);
  const activePipeline = activeId ? pipelineById[activeId] ?? null : null;
  const setPipelineOf = (id: string | null, ref: string | null) => setPipelineById((all) => ({ ...all, [keyOf(id)]: ref }));
  return { activePipeline, isChecked: !!activeId && !!checkedById[activeId], setPipelineOf };
}

export type Pipelines = ReturnType<typeof usePipelines>;

type ResumeOptions = {
  start: Start;
  studio: Studio | null;
  activeId: string | null;
  isSettled: boolean;
  buildOnly: boolean;
  steps: StepState;
  pipelines: Pipelines;
};

// A project opens on its first unfinished step, decided once its saved pipeline is known and then
// left alone, so writing prompts or rendering never moves the user. A stage asked for in the
// address wins, and so does any step the person has already moved to.
export function useResume({ start, studio, activeId, isSettled, buildOnly, steps, pipelines }: ResumeOptions): void {
  const isHashStageUsed = useRef(false);
  const { activePipeline } = pipelines;
  const isReady = !!studio && !!activeId && (activePipeline != null || pipelines.isChecked);
  useEffect(() => {
    if (!isReady || !isSettled || steps.stageById[keyOf(activeId)] != null) return;
    const fromHash = isHashStageUsed.current ? null : start.hashStage;
    isHashStageUsed.current = true;
    steps.setStage(activeId, fromHash || start.askedStage || resumeStage({ studio, pipeline: activePipeline, buildOnly }));
  }, [isReady, activeId, isSettled]);
}
