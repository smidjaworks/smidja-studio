// A prompt handed to the prompts step from elsewhere: the details view's "more like this", and a
// variant opened in generate (assets › a variant… › open in generate). Whoever hands it leaves it
// here and opens the step, which takes it once its own list has loaded and adds it as a row of
// the person's own; a step already shown hears of it at once. Page-only: nothing is saved until
// the row is applied or rendered.

// The picture the row starts from (a held render's id, or a kept `ref:` picture), as a row's
// `source` keeps it: `prompt` is the picture's own, `label` names a kept one.
export type OfferSource = { render_id: string; prompt: string; label?: string };
// The row's label and words, and its picture when the tab's pipeline takes one.
export type PromptOffer = { label: string; prompt: string; source?: OfferSource };

// Module state on purpose: the offer outlives the place that made it, until the step takes it.
let offered: PromptOffer | null = null;
const listeners = new Set<() => void>();

// `isQuiet`: the step shown is not told (it is another tab's, about to be drawn again).
export function offerPrompt(offer: PromptOffer, isQuiet = false): void {
  offered = offer;
  if (!isQuiet) for (const hear of [...listeners]) hear();
}

export function takeOfferedPrompt(): PromptOffer | null {
  const taken = offered;
  offered = null;
  return taken;
}

// The step shown hears an offer made while it is up; the answer stops it hearing.
export function onPromptOffer(hear: () => void): () => void {
  listeners.add(hear);
  return () => { listeners.delete(hear); };
}
