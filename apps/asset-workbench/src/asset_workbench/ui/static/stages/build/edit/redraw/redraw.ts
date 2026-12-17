// What *with AI* holds and does: the frames put on the render line as they are shown, the new
// frames as they land, which of them are used, and the save that puts those in their frames'
// places as the set's next version (`redraw`, sprite_workbench/redraw.py). Nothing is saved until
// then.

import { useEffect, useState } from "../../../../vendor/hooks.module.js";
import { useProgress, useJobs } from "../../../../state/progress.js";
import { launchDialog, watchSession } from "../../../../state/dialog_sessions.js";
import { startEdit, useEditRuns } from "../../../../shared/edit_render.js";
import type { EditRunState } from "../../../../shared/edit_render.js";
import { useRenders } from "../../../../shared/renders.js";
import type { HeldRender } from "../../../../shared/renders.js";
import { useAction } from "../../../../ui/action.js";
import * as api from "../../../../lib/api.js";
import { t, tn } from "../../../../lib/i18n.js";
import type { Editor } from "../editor.js";
import { stemOf } from "./session.js";
import type { RedrawAsk, RedrawSession, RedrawState } from "./session.js";

// The most frames one edit render takes (the server's EditBody.frames).
export const MAX_FRAMES = 64;

export type RedrawView = "before" | "after";
export type RedrawPhase = "ask" | "busy" | "choose";

type RunOf = { ask: RedrawAsk; run: EditRunState };

// The frame a result was made from, by name: by its place in the run, or, for a run that did not
// make everything, as the render itself says it.
function nameOf({ ask, run }: RunOf, id: string, at: number, held: ReadonlyArray<HeldRender>): string | undefined {
  if (!run.done || run.ids.length === run.total) return ask.names[Math.floor(at / ask.each)];
  const frame = held.find((render) => render.id === id)?.edit?.frame;
  return frame === undefined ? undefined : ask.names[ask.frames.indexOf(frame)];
}

// Every new frame, by the number of the frame it was made from, in the order they were made.
function resultsOf(runs: RunOf[], held: ReadonlyArray<HeldRender>, frames: Editor["frames"]): Map<number, string[]> {
  const numbers = new Map(frames.map((frame) => [stemOf(frame.name), frame.index]));
  const results = new Map<number, string[]>();
  for (const one of runs) {
    for (const item of one.run.items) {
      const id = item.status === "done" ? item.image_id : undefined;
      const index = id === undefined ? undefined : numbers.get(nameOf(one, id, item.index, held) ?? "");
      if (id !== undefined && index !== undefined) results.set(index, [...(results.get(index) || []), id]);
    }
  }
  return results;
}

// The new frame looked at for each frame: the one chosen, else the newest.
function lookedOf(results: Map<number, string[]>, state: RedrawState, stem: (index: number) => string): Map<number, string> {
  return new Map([...results].map(([index, ids]) => {
    const pick = state.picks[stem(index)];
    return [index, ids.includes(pick) ? pick : ids[ids.length - 1]];
  }));
}

function useResults(e: Editor, session: RedrawSession) {
  const { state } = session;
  const found = useEditRuns(state.asks.map((ask) => ask.key));
  const runs = state.asks.flatMap((ask, at): RunOf[] => { const run = found[at]; return run ? [{ ask, run }] : []; });
  const short = runs.filter(({ run }) => run.done && run.ids.length !== run.total).map(({ ask }) => ask.key);
  const held = useRenders(short.length > 0, [short.join()]).answer || [];
  const stem = (index: number): string => stemOf(e.frames[index]?.name ?? "");
  const results = resultsOf(runs, held, e.frames);
  const looked = lookedOf(results, state, stem);
  const used = new Map([...looked].filter(([index]) => !state.kept.includes(stem(index))));
  const last = runs[runs.length - 1]?.run;
  return { runs, results, looked, used, stem, running: runs.filter(({ run }) => !run.done && !run.failed), failed: last?.failed ?? null };
}

type Results = ReturnType<typeof useResults>;

// Frames put on the line as the page shows them: the work not kept yet kept first, then each kept
// as a picture, so what is sent stays what was seen however long the line is.
function useSend(e: Editor, session: RedrawSession) {
  const track = useProgress();
  const action = useAction();
  const { set } = e.version || { set: "" };
  const send = (body: Record<string, unknown>, frames: number[], each: number): Promise<unknown> | void => action.run(async () => {
    await e.kept.keepWork();
    const { pictures } = await api.build.shown({ indices: frames, revision: e.stage.revision });
    const key = `${session.id}:run${Date.now()}`;
    const names = frames.map((index) => stemOf(e.frames[index].name));
    session.change((now) => ({ asks: [...now.asks, { key, names, frames, each, body }], kept: now.kept.filter((name) => !names.includes(name)),
      picks: Object.fromEntries(Object.entries(now.picks).filter(([name]) => !names.includes(name))) }));
    startEdit(track, key, { ...body, set, frames, shown: pictures, seeds: each }, t("redrawing {set}", { set }), frames.length * each);
    launchDialog(session.id);
  });
  return { send, isSending: action.busy };
}

// The new frames used (the set's next version), or every one of them dropped.
function useEnding(e: Editor, session: RedrawSession, { results, used }: Results) {
  const action = useAction();
  const body = { op: "redraw", redraw: Object.fromEntries(used) };
  const use = () => e.work.actions.derive(body, true).then(() => session.forget("hand"), (error: Error) => { e.showBanner.error(error); });
  const drop = () => action.run(async () => {
    const ids = [...results.values()].flat();
    await api.assets.state(ids, "dropped");
    session.forget("ai");
    e.showBanner(tn(ids.length, "dropped {n} new frame; the set is as it was", "dropped {n} new frames; the set is as it was"));
  });
  return { body, use, drop, isDropping: action.busy };
}

// The first new frame shown when the one on the canvas has none, once, as they come in.
function useShowFirst(e: Editor, phase: RedrawPhase, results: Map<number, string[]>): void {
  useEffect(() => {
    if (phase === "choose" && results.size && !results.has(e.active)) e.setActive(Math.min(...results.keys()));
  }, [phase]);
}

export function useRedraw(e: Editor) {
  const session = e.redraw;
  const { renders } = useJobs();
  const found = useResults(e, session);
  const { results, running, stem } = found;
  const sending = useSend(e, session);
  const [view, setView] = useState<RedrawView>("after");
  const phase: RedrawPhase = running.length ? "busy" : results.size ? "choose" : "ask";
  useShowFirst(e, e.isAi ? phase : "ask", results);
  // On the page, the bar says the new frames are in; the toast is for elsewhere.
  useEffect(() => (e.isAi ? watchSession(session.id) : undefined), [e.isAi, session.id]);
  const name = stem(e.active);
  const { asks, kept } = session.state;
  return {
    ...found, ...sending, ...useEnding(e, session, found), phase, view, setView,
    isBefore: view === "before" || e.colours.isBefore,
    isUsed: !kept.includes(name),
    setUsed: (isUsed: boolean) => session.change({ kept: isUsed ? kept.filter((one) => one !== name) : [...kept, name] }),
    pick: (id: string) => session.change((now) => ({ picks: { ...now.picks, [name]: id } })),
    // The frame on the canvas once more, asked the same way with another seed.
    again: () => { const last = asks[asks.length - 1]; if (last) sending.send(last.body, [e.active], 1); },
    stop: () => running.forEach(({ run }) => { if (run.id) renders.abort(run.id).catch((error: Error) => e.showBanner.error(error)); }),
  };
}

export type Redraw = ReturnType<typeof useRedraw>;
