// The refine loops' state and what is asked of the server for one (state/refine.tsx holds the
// provider): the loops, kept in a ref and changed in place, and run, stop, ask again, resume and
// discard, each taking the server's answer in.

import { useCallback, useRef, useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { errorText } from "../lib/i18n.js";
import { absorb, recordOf } from "./refine_model.js";
import type { ChosenPicture, RefineForm, RefineLoop, RefineRound } from "./refine_model.js";

export type RunSettings = BodyOf<"runRefine">["settings"];
// What a round asks with the panel's fields: the picture is the one chosen in the panel.
export type RoundSettings = Omit<RunSettings, "picture"> & { picture: ChosenPicture | null };
export type ImproveAsk = { target: string; keep?: string[]; rules: string };

// What a run asks the server: the loop's row, its kept rounds while the server has none, the
// form as it stands and the round's settings.
function runBody(loop: RefineLoop, form: RefineForm, settings: RoundSettings, rounds: number): BodyOf<"runRefine"> {
  return {
    // A loop is run only from its panel, which opens only on a row the server has numbered.
    label: loop.label, slot: loop.slot as number, record: loop.local ? recordOf(loop) : null,
    // The schema leaves the pictures open; the form's is a FormPicture, the settings' a ChosenPicture.
    form: form as BodyOf<"runRefine">["form"], settings: settings as RunSettings, rounds,
  };
}

// The loops themselves, kept in a ref and changed in place; `redraw` draws the page again.
export function useLoopStore() {
  const loops = useRef<RefineLoop[]>([]);
  const [, tick] = useState(0);
  const redraw = () => tick((count) => count + 1);
  const update = useCallback((loop: RefineLoop, patch: Partial<RefineLoop>) => {
    Object.assign(loop, patch);
    tick((count) => count + 1);
  }, []);
  return { loops, redraw, update };
}

export type LoopStore = ReturnType<typeof useLoopStore>;

// Asking the server to run, stop, ask again, resume or discard a loop.
export function useLoopActions(store: LoopStore, { load }: { load: () => Promise<unknown> }) {
  const showBanner = useBanner();
  const fail = (loop: RefineLoop, at: string, error: unknown) =>
    store.update(loop, { failure: { step: at, message: errorText(error) }, step: "failed" });
  // An answer that moved the loop on: taken in, drawn, and the rest read again; a refusal fails
  // the loop at the step `at()` names.
  const ask = async (loop: RefineLoop, at: () => string, call: () => Promise<Schema<"RefineSession">>) => {
    try {
      absorb(loop, await call());
      store.redraw();
      load();
    } catch (error) {
      fail(loop, at(), error);
    }
  };
  return {
    // A run from the panel: the form as it stands goes with it, so a round that ends with the panel
    // shut is kept on the row with the settings it was run with.
    run: (loop: RefineLoop, form: RefineForm, settings: RoundSettings, rounds: number) => {
      loop.form = form;
      store.update(loop, { failure: null, unseen: false, stopped: false, step: "render" });
      return ask(loop, () => "render", () => api.refine.run(runBody(loop, form, settings, rounds)));
    },
    stop: (loop: RefineLoop) => {
      store.update(loop, { stopped: true });
      if (!loop.local) api.refine.stop(loop.id).then(load).catch((error) => showBanner.error(error));
    },
    // Ask the writer again for a round, with the keep list as it is now.
    improveAgain: (loop: RefineLoop, { target, keep, rules }: ImproveAsk, round: RefineRound) => {
      store.update(loop, { stopped: false, step: "improve", failure: null });
      return ask(loop, () => "improve", () => api.refine.improveAgain({ id: loop.id, n: round.n, target, keep, rules }));
    },
    resume: (loop: RefineLoop) => {
      store.update(loop, { unseen: false, failure: null });
      return ask(loop, () => (loop.pending && loop.pending.at) || "render", () => api.refine.resume(loop.id));
    },
    discard: (loop: RefineLoop) => {
      store.update(loop, { unseen: false });
      api.refine.discard(loop.id).then((server) => { absorb(loop, server); store.redraw(); })
        .catch((error) => showBanner.error(error));
    },
  };
}
