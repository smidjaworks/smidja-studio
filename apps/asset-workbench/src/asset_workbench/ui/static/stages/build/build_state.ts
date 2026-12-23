// What the build page's parts read off its state more than once: the open set, and the version of it
// the places work on.

import type { BuildState, SetRow } from "./build_setbar.js";

type HeldVersions = BuildState["versions"];

export const openSetOf = (state: BuildState): SetRow | undefined => state.sets.find((set) => set.name === state.active);

// A set that keeps no versions has none.
export const currentVersionOf = (held: HeldVersions): NonNullable<HeldVersions>["versions"][number] | undefined =>
  held?.versions.find((each) => each.n === held.current);
