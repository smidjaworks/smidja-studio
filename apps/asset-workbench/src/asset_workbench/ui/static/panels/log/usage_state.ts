// The dock's usage tab (usage.tsx): the tokens the models used, as `/audit/usage.json` groups them,
// and what the tab works out of them: a period's sums, the days for the calendar, the split.

import { useEffect, useState } from "../../vendor/hooks.module.js";
import * as api from "../../lib/api.js";
import { folderName } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { isoDay } from "../../ui/activity.js";
import type { ActivityDay, KindTotal } from "../../ui/activity.js";

export type TokenGroups = Answer<"auditUsage">;
export type TokenRow = TokenGroups["rows"][number];
export type UsageBy = TokenGroups["by"];

// How a group's rows are named: a project by its folder, a key counted before keys were by "unknown".
export function keyName(by: UsageBy, key: string): string {
  if (!key) return t("unknown");
  return by === "project" ? folderName(key) : key;
}

// The tokens over `days` (or the one `day` picked on the calendar), grouped `by`, for one project
// (or all, null); null while read.
export function useUsage(by: UsageBy, days: number, project: string | null, day: string | null = null): TokenGroups | null {
  const [groups, setGroups] = useState<TokenGroups | null>(null);
  useEffect(() => {
    let isGone = false;
    api.audit.usage({ by, days, project, day }).then((answer) => { if (!isGone) setGroups(answer); }).catch(() => {});
    return () => { isGone = true; };
  }, [by, days, project, day]);
  return groups;
}

type Sums = { tokens_in: number; tokens_out: number; cost: number; calls: number };

// What the last `days` days add up to, from the rows by day.
export function periodSums(rows: ReadonlyArray<TokenRow>, days: number, today: Date = new Date()): Sums {
  const since = isoDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() - (days - 1)));
  const sums: Sums = { tokens_in: 0, tokens_out: 0, cost: 0, calls: 0 };
  for (const row of rows) {
    if (row.key < since) continue;
    sums.tokens_in += row.tokens_in;
    sums.tokens_out += row.tokens_out;
    sums.cost += row.cost;
    sums.calls += row.calls;
  }
  return sums;
}

// The rows by day as the calendar takes them: tokens in.
export const calendarDays = (rows: ReadonlyArray<TokenRow>): ActivityDay[] =>
  rows.map((row) => ({ date: row.key, total: row.tokens_in }));

// The split the bar draws: the three groups that took most tokens in, the rest as one "other"
// (the bar keeps three colours apart for colour-blind eyes; a fourth would not be).
export function splitOf(by: UsageBy, rows: ReadonlyArray<TokenRow>): KindTotal[] {
  const sorted = rows.filter((row) => row.tokens_in > 0).sort((a, b) => b.tokens_in - a.tokens_in);
  const top: KindTotal[] = sorted.slice(0, 3).map((row) => [keyName(by, row.key), row.tokens_in]);
  const rest = sorted.slice(3).reduce((sum, row) => sum + row.tokens_in, 0);
  return rest ? [...top, ["other", rest]] : top;
}
