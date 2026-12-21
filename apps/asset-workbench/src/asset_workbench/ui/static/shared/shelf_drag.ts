// What is dragged from a shelf (shelf.tsx) onto the canvas beside it: which thing it is, as data a
// drop reads. A picture or a sound by its source and id, a character or a slot by its id. The
// canvas asks `carriesHeld` while it is dragged over it and `heldIn` once it is let go.

const HELD = "application/x-smidja-held";

export type HeldThing = { what: "picture" | "sound" | "character" | "slot"; id: string; kind?: string };

// The dragstart handler of a tile or a row of a shelf.
export const holds = (thing: HeldThing) => (event: DragEvent): void => {
  if (!event.dataTransfer) return;
  event.dataTransfer.effectAllowed = "copy";
  event.dataTransfer.setData(HELD, JSON.stringify(thing));
};

export const carriesHeld = (event: DragEvent): boolean => !!event.dataTransfer?.types.includes(HELD);

// The thing let go, or null when the drop is something else's (a file, a row being reordered).
export function heldIn(event: DragEvent): HeldThing | null {
  const text = event.dataTransfer?.getData(HELD);
  return text ? JSON.parse(text) as HeldThing : null;
}
