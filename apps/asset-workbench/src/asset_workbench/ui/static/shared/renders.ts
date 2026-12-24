// The project's renders. The parts that offer them (the edit's picture slots, the pickers, the clip
// writer, the generate step) read every one, a page after another; every such part that asks at the
// same moment shares one reading. The parts that show some they know by id (a render's lightbox, an
// edit's tiles, a batch) ask for those alone. A failed read is said in the banner, never shown as a
// project with no renders.

import { useAnswer } from "../lib/hooks.js";
import type { AnswerState } from "../lib/hooks.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";

type RendersAnswer = Answer<"listRenders">;
export type HeldRender = RendersAnswer["images"][number];

// How many renders a request brings: the most the server answers at once.
const PAGE = 1000;

// The newest page, then the older ones put before it, oldest first as each page is. A render that
// lands meanwhile moves the pages on by one, so one read twice is left out.
async function everyPage(): Promise<RendersAnswer> {
  const newest = await api.generate.images({ limit: PAGE });
  let images = newest.images;
  let next = newest.next;
  while (next !== null) {
    const page = await api.generate.images({ limit: PAGE, offset: next });
    const held = new Set(images.map((image) => image.id));
    images = [...page.images.filter((image) => !held.has(image.id)), ...images];
    next = page.next;
  }
  return { ...newest, images, count: images.length, next: null };
}

// Module state on purpose: one reading in flight, shared by everyone who asks while it is.
let asking: Promise<RendersAnswer> | null = null;

// The project's renders and its last run, asked once for every part that wants them at the same moment.
export function heldRenders(): Promise<RendersAnswer> {
  asking = asking || everyPage().finally(() => { asking = null; });
  return asking;
}

// The renders, read while `when` (and again when `deps` change, or on `reload()`); null until read.
export function useRenders(when = true, deps: ReadonlyArray<unknown> = []): AnswerState<HeldRender[]> {
  const showBanner = useBanner();
  return useAnswer(() => (when ? heldRenders().then((answer) => answer.images) : null), [when, ...deps],
    { onError: (error) => showBanner.error(error) });
}

// The renders of `ids` the project has, in that order; null until read, and for no ids.
export function useRendersOf(ids: ReadonlyArray<string>): AnswerState<HeldRender[]> {
  const showBanner = useBanner();
  return useAnswer(() => (ids.length > 0 ? api.generate.imagesOf(ids).then((answer) => answer.images) : null), [ids.join(",")],
    { onError: (error) => showBanner.error(error) });
}
