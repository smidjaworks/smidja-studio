// What the jobs page (page.tsx) lists under *ended*: the renders the open game's line still holds
// after they ended (the server keeps the last few, RenderLine's `entries`), newest first, as rows
// the strip draws: done, failed or stopped, when it ended and how much it made. What ended
// before those is history's.

import { joined, whenText } from "../../lib/format.js";
import { t, tn } from "../../lib/i18n.js";
import { isVoiceWork } from "../../state/progress_model.js";
import type { RenderEntry, RenderLine } from "../../state/progress_model.js";
import { rowOf } from "./rows.js";
import type { JobRow, RowTone } from "./rows.js";

// What a page shows: what runs and waits now, what ended today, or both and every ended one held.
export type JobsShown = "now" | "today" | "all";

const ENDED: ReadonlySet<string> = new Set(["done", "failed", "stopped"]);

const TONE: Record<string, RowTone> = { done: "ready", failed: "bad", stopped: "waiting" };

const STATE_WORD: Record<string, () => string> = {
  done: () => t("done"), failed: () => t("failed"), stopped: () => t("stopped"),
};

const isToday = (at: string | null | undefined): boolean => !!at && new Date(at).toDateString() === new Date().toDateString();

const madeOf = (entry: RenderEntry): number => (entry.items || []).filter((item) => item.status === "done").length;

function madeText(entry: RenderEntry): string {
  const made = madeOf(entry);
  if (entry.kind === "cast") return tn(made, "{n} voice", "{n} voices");
  return isVoiceWork(entry) ? tn(made, "{n} take", "{n} takes") : tn(made, "{n} image", "{n} images");
}

function endedRow(entry: RenderEntry): JobRow {
  return rowOf({
    key: "ended:" + entry.id, group: "you", kind: "render", tone: TONE[entry.state] ?? "waiting", title: entry.label || t("render line"),
    line: joined(t("render line"), STATE_WORD[entry.state]?.() ?? "", whenText(entry.ended_at), madeText(entry)),
    isCounted: false,
  });
}

// The ended renders `shown` asks for (none for *now*), each with the line entry it stands for.
export function endedRows(line: RenderLine | null, shown: JobsShown): { row: JobRow; entry: RenderEntry }[] {
  if (!line || shown === "now") return [];
  return line.entries
    .filter((entry) => ENDED.has(entry.state) && (shown === "all" || isToday(entry.ended_at)))
    .reverse()
    .map((entry) => ({ row: endedRow(entry), entry }));
}
