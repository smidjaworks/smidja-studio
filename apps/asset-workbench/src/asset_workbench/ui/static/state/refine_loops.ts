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
  // An answer that moved the loop on: taken in, drawn, and the rest read again.
  const took = (loop: RefineLoop, server: Schema<"RefineSession">) => { absorb(loop, server); store.redraw(); load(); };
  return {
    // A run from the panel: the form as it stands goes with it, so a round that ends with the panel
    // shut is kept on the row with the settings it was run with.
    run: async (loop: RefineLoop, form: RefineForm, settings: RoundSettings, rounds: number) => {
      loop.form = form;
      store.update(loop, { failure: null, unseen: false, stopped: false, step: "render" });
      // The schema leaves the pictures open; the form's is a FormPicture, the settings' a ChosenPicture.
      const sentForm = form as BodyOf<"runRefine">["form"];
      const sentSettings = settings as RunSettings;
      // A loop is run only from its panel, which opens only on a row the server has numbered.
      const slot = loop.slot as number;
      try {
        took(loop, await api.refine.run({
          label: loop.label, slot, record: loop.local ? recordOf(loop) : null, form: sentForm, settings: sentSettings, rounds,
        }));
      } catch (error) {
        fail(loop, "render", error);
      }
    },
    stop: (loop: RefineLoop) => {
      store.update(loop, { stopped: true });
      if (!loop.local) api.refine.stop(loop.id).then(load).catch((error) => showBanner.error(error));
    },
    // Ask the writer again for a round, with the keep list as it is now.
    improveAgain: async (loop: RefineLoop, { target, keep, rules }: ImproveAsk, round: RefineRound) => {
      store.update(loop, { stopped: false, step: "improve", failure: null });
      try {
        took(loop, await api.refine.improveAgain({ id: loop.id, n: round.n, target, keep, rules }));
      } catch (error) {
        fail(loop, "improve", error);
      }
    },
    resume: async (loop: RefineLoop) => {
      store.update(loop, { unseen: false, failure: null });
      try {
        took(loop, await api.refine.resume(loop.id));
      } catch (error) {
        fail(loop, (loop.pending && loop.pending.at) || "render", error);
      }
    },
    discard: (loop: RefineLoop) => {
      store.update(loop, { unseen: false });
      api.refine.discard(loop.id).then((server) => { absorb(loop, server); store.redraw(); })
        .catch((error) => showBanner.error(error));
    },
  };
}
