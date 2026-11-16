// Work this page does by itself, in turns, with no job on the server to follow and no dialog
// session of its own to hang a task on (dialog_tasks.ts): make moves' sheet build, an import into
// the assets. It reports here so the jobs bar (panels/jobs/) can list it under *here, on this
// page*; nothing of it outlives the page. What does the work begins it, says how far it is, and
// ends it whichever way it went:
//
//   const work = beginWork("import", t("import"), { total: files.length });
//   work.step(done, total, t("reading {name}", { name }));
//   work.end();

import { useEffect, useState } from "../vendor/hooks.module.js";

export type PageWork = {
  id: string;
  ask: number; // which beginning this is
  label: string; // what it is, as the bar's row is titled: "build the sheet · Snow Fox"
  detail: string; // where it is at: "walk · removing the background"
  done: number;
  total: number | null;
  startedAt: number;
  // Asked to stop: it ends after the turn it is on.
  stopping: boolean;
  // How to stop it, where it can really stop; and how to get back to it.
  stop: (() => void) | null;
  open: { label: string; onClick: () => void } | null;
};

export type WorkReport = {
  step: (done: number, total: number | null, detail?: string) => void;
  // Whether a stop was asked for: the work looks between its turns.
  isStopped: () => boolean;
  end: () => void;
};

type WorkOptions = { total?: number | null; canStop?: boolean; open?: PageWork["open"] };

const works = new Map<string, PageWork>();
const listeners = new Set<() => void>();
const changed = (): void => { for (const hear of listeners) hear(); };

let asks = 0;

function change(id: string, ask: number, next: Partial<PageWork>): void {
  const now = works.get(id);
  // Work begun again under the same id is another work: the older one's reports are not heard.
  if (!now || now.ask !== ask) return;
  works.set(id, { ...now, ...next });
  changed();
}

// Work `id` begins (one begun again under the same id takes the older one's place).
export function beginWork(id: string, label: string, { total = null, canStop = false, open = null }: WorkOptions = {}): WorkReport {
  const ask = ++asks;
  const stop = canStop ? () => change(id, ask, { stopping: true }) : null;
  works.set(id, { id, ask, label, detail: "", done: 0, total, startedAt: Date.now(), stopping: false, stop, open });
  changed();
  return {
    step: (done, stepTotal, detail) => change(id, ask, { done, total: stepTotal, ...(detail === undefined ? {} : { detail }) }),
    isStopped: () => works.get(id)?.ask !== ask || !!works.get(id)?.stopping,
    end: () => { if (works.get(id)?.ask === ask && works.delete(id)) changed(); },
  };
}

export const allWork = (): PageWork[] => [...works.values()];

// The work going on, drawn again as it moves.
export function usePageWork(): PageWork[] {
  const [, bump] = useState(0);
  useEffect(() => {
    const hear = (): void => bump((count: number) => count + 1);
    listeners.add(hear);
    return () => { listeners.delete(hear); };
  }, []);
  return allWork();
}
