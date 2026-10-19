"use strict";

// A prompt handed from the details view to the prompts step ("render more"). The gallery leaves it
// here and opens the step, which takes it once its own list has loaded and adds it as a row of
// the person's own. Page-only: nothing is saved until the row is applied or rendered.

let offered = null;

// `{ label, prompt, count }`: the row's label and words, and how many images per prompt were asked for.
export function offerPrompt(offer) {
  offered = offer;
}

export function takeOfferedPrompt() {
  const taken = offered;
  offered = null;
  return taken;
}
