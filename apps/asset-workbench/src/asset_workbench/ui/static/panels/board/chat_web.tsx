// The board chat's web search (docs/adr/0001, phase 8; agent sessions canvas 4B), drawn in
// chat.tsx: the "web" chip by send, which asks the next line to search (chat_reach.ts holds
// whether it is offered), and under a turn that searched, the pages it found as links. A search's
// own row is an ordinary call row, its small line the count of results (chat_words.ts).

import type { JSX } from "preact";
import { t, tw } from "../../lib/i18n.js";
import { Chip } from "../../ui/chip.js";
import { ExperimentalMark } from "../../ui/experimental_mark.js";
import { IconGlobe } from "../../ui/icons.js";
import { chatReaches } from "./chat_reach.js";
import { searchedOf } from "./chat_words.js";
import type { ChatMessage } from "./use_board_chat.js";

type WebChipProps = { on: boolean; disabled: boolean; onChange: (on: boolean) => void };

// "web": the next line may search the web. Not drawn while web search is off in settings › features.
// While the feature is experimental the chip carries the flask in its corner and says so in its tip.
export function WebChip({ on, disabled, onChange }: WebChipProps): JSX.Element | null {
  const web = chatReaches().find((reach) => reach.id === "web");
  if (!web) return null;
  const title = web.experimental ? `${tw(web.title)} · ${t("experimental")}` : tw(web.title);
  return (
    <Chip on={on} disabled={disabled} className="bd-chat-web" title={title} onClick={() => onChange(!on)}>
      <IconGlobe size="sm" />{tw(web.label)}<ExperimentalMark item={web} size="icon" />
    </Chip>
  );
}

// A page's host, as a link's small line names it.
function hostOf(url: string): string {
  try { return new URL(url).host.replace(/^www\./, ""); } catch { return url; }
}

// The pages the turn's searches found, each a link that opens beside the workbench.
export function WebSources({ message }: { message: ChatMessage }): JSX.Element | null {
  const pages = searchedOf(message.calls ?? []);
  if (!pages.length) return null;
  return (
    <ul class="bd-chat-sources" aria-label={t("pages the model found")}>
      {pages.map((page) => (
        <li key={page.url}><a href={page.url} target="_blank" rel="noopener noreferrer" title={page.url}>
          <span class="bd-chat-source-title">{page.title}</span><span class="agent-call-id">{hostOf(page.url)}</span></a></li>
      ))}
    </ul>
  );
}
