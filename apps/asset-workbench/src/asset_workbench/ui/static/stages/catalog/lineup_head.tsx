// The head of either line-up view (lineup_check.tsx, lineup_every.tsx).

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";

type LineupHeadProps = { hint: string; tools: Children; off: number };

// The tab's toolbar (ok-k9): what is compared, and how many are off at the right; what it asks is its title.
export function LineupHead({ hint, tools, off }: LineupHeadProps): JSX.Element {
  return (
    <div class="cat-tools" title={hint}>
      {tools}
      <span class="grow"></span>
      {off ? <span class="lineup-off">{tn(off, "{n} off", "{n} off")}</span> : <span class="hint">{t("nothing off")}</span>}
    </div>
  );
}
