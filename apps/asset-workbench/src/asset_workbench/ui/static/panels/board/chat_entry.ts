// The board's chat as the page offers it: the head's button, the empty board's filled button and
// the palette's row. A registry of one (lib/flags.ts): the entry names its feature, and
// `chatEntry()` answers it with its marks joined on, or null while the feature is off, so no
// component asks a flag (tests/ui/test_flags_boundary.py).

import type { ComponentType } from "preact";
import { enabledOnly, withMarks } from "../../lib/flags.js";
import type { FeatureMark } from "../../lib/flags.js";
import { w } from "../../lib/i18n.js";
import { IconChat } from "../../ui/icons.js";
import type { IconProps } from "../../ui/icons.js";

export type ChatEntry = {
  id: "chat";
  label: string;
  desc: string;
  icon: ComponentType<IconProps>;
  feature?: string;
};

const ENTRIES: ReadonlyArray<ChatEntry> = [
  { id: "chat", label: w("talk to the board…"), desc: w("its model adds, relates and groups things with you"), icon: IconChat, feature: "board-chat" },
];

// The chat's entry as the page shows it now, or null while the chat is off.
export function chatEntry(): (ChatEntry & FeatureMark) | null {
  return withMarks(enabledOnly(ENTRIES))[0] ?? null;
}
