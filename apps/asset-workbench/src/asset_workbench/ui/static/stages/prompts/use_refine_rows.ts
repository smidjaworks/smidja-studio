// The prompts step's refine loops (prompts.tsx, refine_panel.tsx): which row's panel is open, each
// row's loop, and the loops' rounds kept on their rows as they finish, whether a panel is open or
// not, and when this page is built again after a round ended elsewhere.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import { useBanner } from "../../ui/banner.js";
import { recordOf } from "../../state/refine.js";
import type { RowRenderState } from "../../shared/row_render.js";
import { useLoops } from "./refine_model.js";
import type { RefineSession } from "./refine_model.js";
import type { BatchRow, Refine } from "./prompts_model.js";
import { withRefined } from "./rows_model.js";
import type { BatchRows } from "./use_batch.js";

const hasAllIds = (rows: ReadonlyArray<BatchRow>): boolean => rows.length > 0 && !rows.some((row) => !row.rid);

// Keeps each loop's new rounds on its row, and opens the panel a loop's "show" asked for once its row is here.
function useLoopsOnRows(rows: BatchRow[], refineRid: string | null, setRefineRid: (rid: string) => void,
  saveRefines: (updates: Map<number, Refine>) => void): void {
  const loops = useLoops();
  useEffect(() => {
    if (!hasAllIds(rows)) return;
    const updates = new Map<number, Refine>();
    for (const loop of loops.sessions) {
      if (loop.changed <= loop.synced) continue;
      const at = rows.findIndex((row) => row.label === loop.label && !row.culled);
      if (at < 0) continue;
      loop.synced = loop.changed;
      updates.set(at, recordOf(loop));
    }
    if (updates.size) saveRefines(updates);
  });
  // "show" on a loop's notice brings this page up; the panel opens once its row is here.
  useEffect(() => {
    const asked = loops.sessions.find((loop) => loop.wantsOpen);
    if (!asked || refineRid || !hasAllIds(rows)) return;
    const row = rows.find((r) => r.label === asked.label && !r.culled);
    if (row && row.rid) setRefineRid(row.rid);
    else loops.update(asked, { wantsOpen: false });
  });
}

type UseRefineRowsOptions = {
  batch: BatchRows;
  rr: RowRenderState;
  apply: () => Promise<unknown>;
  saveNow: (rows: BatchRow[]) => void;
};

export function useRefineRows({ batch, rr, apply, saveNow }: UseRefineRowsOptions) {
  const showBanner = useBanner();
  const loops = useLoops();
  const { rows, setRows } = batch;
  // The row being refined, by its `rid`: its place in the list moves when a culled row is dropped
  // or a row is removed, and the panel must stay on the same prompt.
  const [refineRid, setRefineRid] = useState<string | null>(null);
  // The panel's history goes onto its row and to the server at once.
  const saveRefines = (updates: Map<number, Refine>) => {
    saveNow(rows.map((row, i) => { const refine = updates.get(i); return refine ? { ...row, refine } : row; }));
  };
  useLoopsOnRows(rows, refineRid, setRefineRid, saveRefines);
  const applyRefined = (at: number, text: string, refine: Refine) => setRows((now) => withRefined(now, at, text, refine));
  // The list is committed before the panel opens, so the slot it renders under is the one the page
  // shows; nothing moves while a round runs. One that could not be saved opens nothing.
  const openRefine = (at: number) => {
    const rid = rows[at].rid || null;
    apply().then(() => setRefineRid(rid)).catch((error) => showBanner.error(error));
  };
  // Each row's loop, if one was started since the page loaded.
  const refining: Array<RefineSession | null> = rows.map((row, i) => (row.culled ? null : loops.find(row.label, rr.states[i].slot)));
  // "use it" on a row: the proposal goes in as the panel's "use" does, with the loop's history.
  const applyLoopProposal = (at: number, text: string) => {
    const loop = refining[at];
    if (!loop) return;
    applyRefined(at, text, recordOf(loop));
    loop.synced = loop.changed;
    loops.update(loop, { unseen: false });
  };
  const refineAt = refineRid ? rows.findIndex((row) => row.rid === refineRid) : -1;
  return { loops, refineRid, setRefineRid, refineAt, refining, applyRefined, saveRefine: (at: number, refine: Refine) => saveRefines(new Map([[at, refine]])),
    openRefine, applyLoopProposal };
}
