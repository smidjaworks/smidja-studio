// What a "?" says (ui/help_tip.tsx): the help line its section of the guide opens with. The guide
// is the one place the sentence is written (`> help: …` under a heading in docs/guide/src/), and
// docs/guide/build.py writes every one to help.json by "<page>#<heading id>"; the workbench serves
// it with the guide, /guide/help.json (features/core/routes/guide.py). Read once, when the first
// "?" is drawn. The sentence is English, translated like any word read from a file: by tw(), its
// Czech in lib/locales/cs/help.js (docs/spec/i18n.md).

import { readOnce, useOnce } from "./read_once.js";
import type { GuideSection } from "./guide_link.js";

type HelpLines = Record<string, string>;

const NO_LINES: HelpLines = {};

// Every help line, read once; a failed read is tried again by the next "?".
const helpLines = readOnce<HelpLines>("/guide/help.json", NO_LINES);

// The key help.json files a section's line under.
export const helpKey = (section: GuideSection): string => `${section.page}#${section.anchor}`;

// The English help line of `section`, "" until it is read (or when the guide has none).
export function useHelpLine(section: GuideSection): string {
  return useOnce(helpLines, NO_LINES).value[helpKey(section)] ?? "";
}
