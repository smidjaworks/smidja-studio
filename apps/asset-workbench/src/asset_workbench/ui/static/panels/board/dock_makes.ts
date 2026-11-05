// What the board's dock offers besides the adds: ways to have the writer's model make things on
// the board. A registry (lib/flags.ts): an entry belonging to a feature names it, and `dockMakes()`
// answers the list with what is off left out and each entry's marks joined on, so the dock never
// asks a flag (tests/ui/test_flags_boundary.py).

import type { ComponentType } from "preact";
import { enabledOnly, withMarks } from "../../lib/flags.js";
import type { FeatureMark } from "../../lib/flags.js";
import { w } from "../../lib/i18n.js";
import { IconChat, IconSparkles } from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";

export type DockMake = {
  id: "sentence" | "chat";
  label: string;
  desc: string;
  icon: ComponentType<IconProps>;
  feature?: string;
};

const MAKES: ReadonlyArray<DockMake> = [
  { id: "sentence", label: w("from a sentence…"), desc: w("the writer turns one line into a few notes and a palette"), icon: IconSparkles },
  { id: "chat", label: w("talk to the board…"), desc: w("its model adds, relates and groups things with you"), icon: IconChat, feature: "board-chat" },
];

// The makes as the page shows them now.
export function dockMakes(): Array<DockMake & FeatureMark> {
  return withMarks(enabledOnly(MAKES));
}
