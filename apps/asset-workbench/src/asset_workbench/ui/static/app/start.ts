// Where the page starts: what the address said when it was loaded. Read once, by app.tsx, after
// the features are known (a link to a place turned off finds no route) and before anything is
// drawn.
//
// The hash (#/projects/workflow/gallery) says where the page was when it was reloaded; ?stage=
// stays as an alias. A stage named in the address (--stage) is where every project opens;
// without one, a project resumes on its first unfinished step (see resumeStage).

import { parseRoute, respellOld } from "../lib/route.js";
import type { Route } from "../lib/route.js";
import { TABS } from "../stages/catalog/state.js";
import { STEP_NAMES, firstStepOf, isBuildHalf } from "./steps.js";

export type Start = {
  route: Route | null;
  // ?stage=, for every project.
  askedStage: string | null;
  // The hash's step, for the project the page was reloaded on, once; a hash naming compose
  // without a step opens it on pick.
  hashStage: string | null;
};

const TAB_NAMES = TABS.map(([id]) => id);

// The route the address names now, or null when the page cannot read it.
export const readRoute = (): Route | null => parseRoute(location.hash, STEP_NAMES, TAB_NAMES);

export function readStart(): Start {
  const asked = new URLSearchParams(location.search).get("stage");
  respellOld();
  const route = readRoute();
  return {
    route,
    askedStage: asked && STEP_NAMES.includes(asked) ? asked : null,
    hashStage: route?.stage || (route?.half && isBuildHalf(route.half) ? firstStepOf(route.half) : null),
  };
}
