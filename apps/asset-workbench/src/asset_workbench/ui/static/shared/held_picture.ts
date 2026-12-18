// A picture as the render line loads it: a render of the open project is its own id; any other
// (a library picture, a render of another project) is copied into the project first.
import * as api from "../lib/api.js";

export type HeldSource = { render?: string | null; library?: string };

export const heldId = async ({ render, library }: HeldSource): Promise<string> =>
  render || (await api.generate.keepSource({ library_id: library })).id;

export const heldIds = (pictures: ReadonlyArray<HeldSource>): Promise<string[]> => Promise.all(pictures.map(heldId));
