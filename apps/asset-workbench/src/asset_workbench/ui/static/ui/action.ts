// One request a button starts: busy while it runs (the button disabled, a dialog locked), and
// what went wrong when it failed, said in the banner or, `inline`, as the dialog's own problem
// line. A second press while it runs is ignored.
//
//   const { busy, problem, run } = useAction();
//   run(() => api.thing.save(body), { say: "saved", onDone: (answer) => onSaved(answer) });
//
// `run(task, {say, onDone, pending})` calls `task()` (it may return a promise). On success `say` (a
// sentence, or a function of the answer giving one) goes to the banner and `onDone(answer)`
// runs. `pending` ("opening deer-walk…") is said as a working toast while it runs past a moment,
// for work whose button goes away or whose answer opens another place.
// The button says it runs: `aria-busy={busy}` turns its ring (style.css), its words say what runs. It resolves to true when the task succeeded, false when it failed, was cancelled or
// was already running; it never rejects.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { StateUpdater } from "../vendor/hooks.module.js";
import { useBanner, workingWhile } from "./banner.js";
import { errorText } from "../lib/i18n.js";

export type ActionOptions = { inline?: boolean };

// What a run says when it is done, and what it does with the answer.
export type RunOptions<Answer> = {
  say?: string | null | ((answer: Answer) => string | null | undefined);
  onDone?: ((answer: Answer) => void) | null;
  pending?: string | null;
};

export type Action = {
  busy: boolean;
  problem: string;
  setProblem: StateUpdater<string>;
  run: <Answer>(task: () => Answer | Promise<Answer>, options?: RunOptions<Answer>) => Promise<boolean>;
};

// A failure a caller gave up on itself (a dialog closed under it) says nothing.
const isCancelled = (error: unknown): boolean => !!error && !!(error as { cancelled?: unknown }).cancelled;

export function useAction({ inline = false }: ActionOptions = {}): Action {
  const showBanner = useBanner();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  // A task that ends by closing its dialog leaves nothing to set.
  const isMounted = useRef(true);
  useEffect(() => () => { isMounted.current = false; }, []);
  const isRunning = useRef(false);
  const failed = (error: unknown): boolean => {
    if (isCancelled(error)) return false;
    if (inline && isMounted.current) setProblem(errorText(error));
    else showBanner.error(error as Error);
    return false;
  };
  const run = <Answer>(task: () => Answer | Promise<Answer>, { say = null, onDone = null, pending = null }: RunOptions<Answer> = {}) => {
    if (isRunning.current) return Promise.resolve(false);
    isRunning.current = true;
    setBusy(true);
    setProblem("");
    // Called now, not a tick later, so a task may still read the event that started it.
    const work = new Promise<Answer>((resolve) => resolve(task()));
    return (pending ? workingWhile(showBanner, pending, work) : work)
      .then((answer) => {
        const said = typeof say === "function" ? say(answer) : say;
        if (said) showBanner(said);
        if (onDone) onDone(answer);
        return true;
      })
      .catch(failed)
      .finally(() => {
        isRunning.current = false;
        if (isMounted.current) setBusy(false);
      });
  };
  return { busy, problem, setProblem, run };
}
