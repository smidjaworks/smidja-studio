// The head of either line-up view (lineup_check.tsx, lineup_every.tsx).

import type { JSX } from "preact";
import { t, tn } from "../../lib/i18n.js";
import { PageHead } from "../../ui/page_head.js";

type LineupHeadProps = { hint: string; tools: Children; off: number };

// The title, what it asks, the tools, and how many are off at the right.
export function LineupHead({ hint, tools, off }: LineupHeadProps): JSX.Element {
  return (
    <PageHead title={t("line-up")} hint={hint}>
      {tools}
      <span class="grow"></span>
      {off ? <span class="lineup-off">{tn(off, "{n} off", "{n} off")}</span> : <span class="hint">{t("nothing off")}</span>}
    </PageHead>
  );
}
