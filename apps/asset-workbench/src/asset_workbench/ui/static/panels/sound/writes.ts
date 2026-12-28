// What both sides of the sound place do as they write and pick: one write after the other, as many
// rows at a time as the server takes, and the rows ticked.

import { useEffect, useRef, useState } from "../../vendor/hooks.module.js";
import { toggled } from "../../lib/collections.js";
import { useAction } from "../../ui/action.js";

// The most rows one request writes.
export const MOST_WRITTEN = 100;

// `ask` for so many of `all` at a time, in their order.
export async function inParts<T, Answer>(all: ReadonlyArray<T>, most: number, ask: (part: T[]) => Promise<Answer>): Promise<Answer[]> {
  const answers: Answer[] = [];
  for (let at = 0; at < all.length; at += most) answers.push(await ask(all.slice(at, at + most)));
  return answers;
}

// Writes, each after the one before: a field left on the way to a button is written, then what the
// button does, and neither is dropped because the other still runs.
export function useWrites() {
  const { busy, run } = useAction();
  const last = useRef<Promise<unknown>>(Promise.resolve());
  const write: typeof run = (task, options) => {
    const turn = last.current.then(() => run(task, options));
    last.current = turn;
    return turn;
  };
  return { busy, write, settled: (): Promise<unknown> => last.current };
}

export type Ticked<Row> = { ids: ReadonlySet<string>; rows: Row[]; toggle: (id: string) => void; clear: () => void };

// The rows ticked among those shown. One the list stops showing is let go of, so nothing is done to
// a row that is not on screen.
export function useTicked<Row extends { id: string }>(shown: ReadonlyArray<Row>): Ticked<Row> {
  const [ids, setIds] = useState<ReadonlySet<string>>(new Set());
  const rows = shown.filter((row) => ids.has(row.id));
  useEffect(() => { if (rows.length !== ids.size) setIds(new Set(rows.map((row) => row.id))); }, [rows.length, ids]);
  return {
    ids, rows,
    toggle: (id: string): void => setIds((now: ReadonlySet<string>) => toggled(now, id)),
    clear: (): void => setIds(new Set()),
  };
}
