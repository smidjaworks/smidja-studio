// A prompt handed from the details view to the prompts step ("render more"). The gallery leaves it
// here and opens the step, which takes it once its own list has loaded and adds it as a row of
// the person's own. Page-only: nothing is saved until the row is applied or rendered.

// The row's label and words.
export type PromptOffer = { label: string; prompt: string };

// Module state on purpose: the offer outlives the gallery that made it, until the step takes it.
let offered: PromptOffer | null = null;

export function offerPrompt(offer: PromptOffer): void {
  offered = offer;
}

export function takeOfferedPrompt(): PromptOffer | null {
  const taken = offered;
  offered = null;
  return taken;
}
