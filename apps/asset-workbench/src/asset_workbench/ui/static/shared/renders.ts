// The project's renders, read for the parts that offer or look up one: the edit's picture slots,
// the pickers, a render's lightbox, an edit's tiles, the clip writer and the generate step. Every
// part that asks at the same moment shares one request, and a failed read is said in the banner,
// never shown as a project with no renders.

import { useAnswer } from "../lib/hooks.js";
import type { AnswerState } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";

export type RendersAnswer = Answer<"listRenders">;
export type HeldRender = RendersAnswer["images"][number];

// Module state on purpose: one request in flight, shared by everyone who asks while it is.
let asking: Promise<RendersAnswer> | null = null;

// The project's renders and its last run, asked once for every part that wants them at the same moment.
export function heldRenders(): Promise<RendersAnswer> {
  asking = asking || api.generate.images().finally(() => { asking = null; });
  return asking;
}

// The renders, read while `when` (and again when `deps` change, or on `reload()`); null until read.
export function useRenders(when = true, deps: ReadonlyArray<unknown> = []): AnswerState<HeldRender[]> {
  const showBanner = useBanner();
  return useAnswer(() => (when ? heldRenders().then((answer) => answer.images) : null), [when, ...deps],
    { onError: (error) => showBanner.error(error) });
}
