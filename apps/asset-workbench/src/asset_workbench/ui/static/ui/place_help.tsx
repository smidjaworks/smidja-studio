// Help for where you are (design canvas 2026-11-17, T2): a "?" after a place's or a step's title
// (PageHead draws it; a step's head puts it after its title), which opens the guide drawer at the
// page that tells of the place shown, at the step's section in a project's steps. The shell knows
// where that is (app/guide.ts, `guideHere`); this only asks (lib/guide_link.ts `openGuideHere`),
// as F1 does from anywhere. Its tooltip names the key, as bound now.

import type { JSX } from "preact";
import { t } from "../lib/i18n.js";
import { openGuideHere } from "../lib/guide_link.js";
import { keyOf, useKeymapVersion } from "../lib/keymap.js";
import { IconHelp } from "./icons.js";

export function PlaceHelp(): JSX.Element {
  useKeymapVersion();
  const key = keyOf("shell", "help");
  const label = key ? t("help for this place ({key})", { key }) : t("help for this place");
  return (
    <button type="button" class="icon-btn place-help" title={label} aria-label={label} onClick={openGuideHere}>
      <IconHelp size="md" />
    </button>
  );
}
