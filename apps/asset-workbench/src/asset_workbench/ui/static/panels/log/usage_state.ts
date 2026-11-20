// The dock's usage tab (usage.tsx): the tokens the models used, as `/audit/usage.json` groups them,
// and what the tab works out of them: a period's sums, the days for the calendar, the split.

import { useBanner } from "../../ui/banner.js";
import * as api from "../../lib/api.js";
import { useAnswer } from "../../lib/hooks.js";
import { folderName } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import { isoDay } from "../../ui/activity.js";
import type { ActivityDay, KindTotal } from "../../ui/activity.js";

export type TokenGroups = Answer<"auditUsage">;
export type TokenRow = TokenGroups["rows"][number];
export type UsageBy = TokenGroups["by"];

// A provider or use counted before they were kept (an empty key, audit migration 0004) says so.
const BEFORE_KEPT: Partial<Record<UsageBy, () => string>> = {
  provider: () => t("kept before providers were"),
  use: () => t("kept before uses were"),
};

// How a group's rows are named: a project by its folder, an empty key by when it was counted.
export function keyName(by: UsageBy, key: string): string {
  if (!key) return (BEFORE_KEPT[by] || (() => t("unknown")))();
  return by === "project" ? folderName(key) : key;
}

// The tokens over `days` (or the one `day` picked on the calendar), grouped `by`, for one project
// (or all, null); null while read.
export function useUsage(by: UsageBy, days: number, project: string | null, day: string | null = null): TokenGroups | null {
  const showBanner = useBanner();
  // The tab's two reads fail together (the audit cannot be read): one toast says it.
  const [groups] = useAnswer(() => api.audit.usage({ by, days, project, day }), [by, days, project, day],
    { onError: (error) => showBanner.error(error, { key: "usage" }) });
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

// The bar keeps three colours apart for colour-blind eyes; a fourth would not be.
const COLOURED = 3;

const byTokensIn = (rows: ReadonlyArray<TokenRow>): TokenRow[] =>
  rows.filter((row) => row.tokens_in > 0).sort((a, b) => b.tokens_in - a.tokens_in);

// The split the bar draws: the three groups that took most tokens in, the rest as one "other".
export function splitOf(by: UsageBy, rows: ReadonlyArray<TokenRow>): KindTotal[] {
  const sorted = byTokensIn(rows);
  const top: KindTotal[] = sorted.slice(0, COLOURED).map((row) => [keyName(by, row.key), row.tokens_in]);
  const rest = sorted.slice(COLOURED).reduce((sum, row) => sum + row.tokens_in, 0);
  return rest ? [...top, ["other", rest]] : top;
}

// Each row's colour on that bar (KindBar's indexed classes), so the table's rows key it; a row
// that took no tokens in is not on the bar and has none.
export function splitColours(rows: ReadonlyArray<TokenRow>): Map<string, string> {
  return new Map(byTokensIn(rows).map((row, at) => [row.key, at < COLOURED ? "ak-i" + at : "ak-irest"]));
}
