"use strict";

// One request a button starts: busy while it runs (the button disabled, a dialog locked), and
// what went wrong when it failed, said in the banner or, `inline`, as the dialog's own problem
// line. A second press while it runs is ignored.
//
//   const { busy, problem, run } = useAction();
//   run(() => api.thing.save(body), { say: "saved", onDone: (answer) => onSaved(answer) });
//
// `run(task, {say, onDone})` calls `task()` (it may return a promise). On success `say` (a
// sentence, or a function of the answer giving one) goes to the banner and `onDone(answer)`
// runs. It resolves to true when the task succeeded, false when it failed, was cancelled or
// was already running; it never rejects.

import { useEffect, useRef, useState } from "../vendor/hooks.module.js";
import { useBanner } from "./banner.js";
import { errorText } from "../lib/i18n.js";

/** @param {{ inline?: boolean }} [options] */
export function useAction({ inline = false } = {}) {
  const showBanner = useBanner();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  // A task that ends by closing its dialog leaves nothing to set.
  const mounted = useRef(true);
  useEffect(() => () => { mounted.current = false; }, []);
  const running = useRef(false);

  /**
   * @param {() => any} task
   * @param {{
   *   say?: string | null | ((answer: any) => string | null | undefined),
   *   onDone?: ((answer: any) => void) | null,
   * }} [options]
   * @returns {Promise<boolean>}
   */
  const run = (task, { say = null, onDone = null } = {}) => {
    if (running.current) return Promise.resolve(false);
    running.current = true;
    setBusy(true);
    setProblem("");
    // Called now, not a tick later, so a task may still read the event that started it.
    return new Promise((resolve) => resolve(task()))
      .then((answer) => {
        const said = typeof say === "function" ? say(answer) : say;
        if (said) showBanner(said);
        if (onDone) onDone(answer);
        return true;
      })
      .catch((error) => {
        if (error && error.cancelled) return false;
        if (inline && mounted.current) setProblem(errorText(error));
        else showBanner.error(error);
        return false;
      })
      .finally(() => {
        running.current = false;
        if (mounted.current) setBusy(false);
      });
  };
  return { busy, problem, setProblem, run };
}
