// The recipes line as a page reads it (code review 2026-11-10, FE-X2): the recipes place and the
// assets place's wait band read the runs through this one hook. It reads the line at once, then
// again every `liveMs` while a run is going and every `idleMs` while none is, so a run an agent
// started shows up too. It reads nothing while the tab is hidden (and at once when it is shown
// again), and nothing at all while `isOn` is false (the recipes place turned off).

import { useCallback, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useRecheckOnVisible } from "../lib/hooks.js";

type Run = Schema<"RecipeRun">;

const LIVE_MS = 700;
const IDLE_MS = 5000;

// A run still on its way: waiting its turn, walking its steps, or cut off (by a restart, or by
// ComfyUI not answering; it goes on from the step it was on once the line is resumed).
export const isLive = (run: Run | null): boolean => !!run && (run.state === "waiting" || run.state === "running" || run.state === "interrupted");

// Whether the line is held, and why ("restarted" after a restart that left runs on it, "comfy"
// when a run's step found ComfyUI not answering, "asked").
export type LineHold = { paused: boolean; reason: string | null; left?: Schema<"LineLeft"> | null };

// What a held line holds: the runs waiting their turn and the one cut off, if any; and whether
// it was a restart or ComfyUI that cut it off.
export function heldRuns(runs: ReadonlyArray<Run>, hold: LineHold) {
  const leftOver = hold.paused ? runs.filter((run) => run.state === "waiting" || run.state === "interrupted") : [];
  return { leftOver, cutOff: leftOver.find((run) => run.state === "interrupted"), isRestart: hold.reason === "restarted", isComfy: hold.reason === "comfy" };
}

const NOT_HELD: LineHold = { paused: false, reason: null };

type UseRecipeRunsOptions = { isOn?: boolean; liveMs?: number; idleMs?: number };

// `failed` is why the last read failed (null once one answers); `reads` counts the reads ended (one
// ended after a `reload()` read the line after it was asked); `reload()` reads the line now.
export type RecipeRuns = { runs: Run[]; hold: LineHold; failed: unknown; reads: number; reload: () => void };

// One read at a time; a reload asked during one reads again once it ends, so an answer read
// before a change never stands for after it.
function useLineRead(isOn: boolean, onRead: (line: Schema<"RecipeRuns">) => void, onFailed: (error: unknown) => void, onEnded: () => void): () => void {
  const isMounted = useRef(true);
  useEffect(() => () => { isMounted.current = false; }, []);
  const isReading = useRef(false);
  const isAskedAgain = useRef(false);
  const read = useCallback((): void => {
    if (!isOn) return;
    if (isReading.current) { isAskedAgain.current = true; return; }
    isReading.current = true;
    api.recipes.runs()
      .then((line) => { if (isMounted.current) onRead(line); }, (error) => { if (isMounted.current) onFailed(error); })
      .finally(() => {
        isReading.current = false;
        if (isAskedAgain.current) { isAskedAgain.current = false; read(); } else if (isMounted.current) onEnded();
      });
  }, [isOn]);
  return read;
}

export function useRecipeRuns({ isOn = true, liveMs = LIVE_MS, idleMs = IDLE_MS }: UseRecipeRunsOptions = {}): RecipeRuns {
  const [runs, setRuns] = useState<Run[]>([]);
  const [failed, setFailed] = useState<unknown>(null);
  const [reads, setReads] = useState(0);
  const [hold, setHold] = useState<LineHold>(NOT_HELD);
  const taken = (line: Schema<"RecipeRuns">): void => { setRuns(line.entries); setHold({ paused: line.paused, reason: line.reason, left: line.left ?? null }); setFailed(null); };
  const read = useLineRead(isOn, taken, setFailed, () => setReads((count) => count + 1));
  const isGoing = runs.some(isLive);
  useEffect(() => {
    if (!isOn || document.hidden) return undefined;
    const timer = setTimeout(read, reads === 0 ? 0 : isGoing ? liveMs : idleMs);
    return () => clearTimeout(timer);
  }, [reads, isOn, read]);
  useRecheckOnVisible(read);
  return { runs, hold, failed, reads, reload: read };
}
