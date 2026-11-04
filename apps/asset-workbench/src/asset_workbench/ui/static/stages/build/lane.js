"use strict";

// The knobs a step runs with when a host runs the steps for the person (the clip lane, canvas
// C7): what each step's page last remembered, as its routes take them. Picking takes the
// grouping knobs, removing the background the key's, packing the sheet's.

import { remembered } from "./stage_hooks.js";
import { EMPTY_KNOBS } from "./pick.js";
import { DEFAULTS as PACK_DEFAULTS, payload } from "./pack/pack.js";
import { bgKnobs, recallSettings } from "./edit/store.js";

export function laneKnobs() {
  return {
    pick: remembered("pick.knobs", EMPTY_KNOBS),
    background: bgKnobs(recallSettings().bg),
    pack: payload(remembered("pack.knobs", PACK_DEFAULTS)),
  };
}
