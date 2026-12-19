// Prompts handed to the prompts step from elsewhere: the assets' "more like this" (one per asset
// chosen), and a variant opened in generate (assets › a variant… › open in generate). Whoever hands
// them leaves them here and opens the step, which takes them once its own list has loaded and adds
// each as a row of the person's own; a step already shown hears of them at once. Page-only: nothing
// is saved until the rows are applied or rendered.

// The picture the row starts from (a held render's id, or a kept `ref:` picture), as a row's
// `source` keeps it: `prompt` is the picture's own, `label` names a kept one.
export type OfferSource = { render_id: string; prompt: string; label?: string };
// Where a row from the assets came from, said under it beside its "from assets" mark
// (`seed 0 · made by flux · text to image`), and the tab it landed in, said by the toast.
export type OfferOrigin = { line: string; where: string; seed: string };
// The row's label and words (a track's lyrics too), its picture when the tab's pipeline takes one,
// and where it came from when the assets sent it.
export type PromptOffer = { label: string; prompt: string; lyrics?: string; source?: OfferSource; origin?: OfferOrigin };

// Module state on purpose: the offers outlive the place that made them, until the step takes them.
let offered: PromptOffer[] = [];
const listeners = new Set<() => void>();

// `isQuiet`: the step shown is not told (it is another tab's, about to be drawn again).
export function offerPrompt(offer: PromptOffer | PromptOffer[], isQuiet = false): void {
  offered = Array.isArray(offer) ? [...offer] : [offer];
  if (!isQuiet) for (const hear of [...listeners]) hear();
}

export function takeOfferedPrompts(): PromptOffer[] {
  const taken = offered;
  offered = [];
  return taken;
}

// The step shown hears offers made while it is up; the answer stops it hearing.
export function onPromptOffer(hear: () => void): () => void {
  listeners.add(hear);
  return () => { listeners.delete(hear); };
}
