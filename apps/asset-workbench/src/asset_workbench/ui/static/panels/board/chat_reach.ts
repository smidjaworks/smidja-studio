// What a board chat's line may reach besides the board (docs/adr/0001, phase 8): the web, through
// the search provider settings › web search has chosen. A registry (lib/flags.ts): an entry belonging to a feature names it, and `chatReaches()`
// answers the list with what is off left out, so the chat never asks a flag
// (tests/ui/test_flags_boundary.py).

import { enabledOnly, withMarks } from "../../lib/flags.js";
import type { FeatureMark } from "../../lib/flags.js";
import { w } from "../../lib/i18n.js";

type ChatReach = {
  id: "web";
  label: string;
  title: string;
  feature?: string;
};

const REACHES: ReadonlyArray<ChatReach> = [
  { id: "web", label: w("web"), title: w("while it is on, a line may search the web and read what it finds; what comes of it is proposed, not made"), feature: "web-search" },
];

// The reaches as the chat shows them now.
export function chatReaches(): Array<ChatReach & FeatureMark> {
  return withMarks(enabledOnly(REACHES));
}
