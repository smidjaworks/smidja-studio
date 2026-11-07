// The dock's usage tab (canvas 3B): the tokens the models used, from the audit file's token_use,
// with no chart of its own. Today, 7 and 30 days as facts; tokens in per day on the calendar the
// game's activity uses (ActivityGrid); the split by provider or use on its KindBar, coloured by
// place; and a table grouped by model, use, project or provider over the period. A day picked on
// the calendar narrows the split and the table to it (picked again, or the period changed, back to
// the period). Cost is an estimate from the agent library's price list; a local model has none.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { usePref } from "../../lib/prefs.js";
import { dayText } from "../../lib/format.js";
import { Segmented } from "../../ui/toggles.js";
import { Facts } from "../../ui/facts.js";
import { EmptyState } from "../../ui/empty.js";
import { ActivityGrid, KindBar } from "../../ui/activity.js";
import { IconChart } from "../../ui/icons.js";
import { t, tn } from "../../lib/i18n.js";
import { many } from "./log_model.js";
import { costText } from "./sessions_state.js";
import { ScopeChoice } from "./trail.js";
import type { DockBarOf, Filters } from "./trail.js";
import { calendarDays, keyName, periodSums, splitOf, useUsage } from "./usage_state.js";
import type { TokenGroups, UsageBy } from "./usage_state.js";

// How far back the calendar reaches: 26 weeks.
const CALENDAR_DAYS = 182;
const PERIODS = ["1", "7", "30"];
const SPLITS: UsageBy[] = ["provider", "use"];
const GROUPS: UsageBy[] = ["model", "use", "project", "provider"];

// "8.1k in · 0.6k out · $0.002"; no cost where nothing was priced.
const sumsText = (sums: ReturnType<typeof periodSums>): string =>
  t("{in} in · {out} out", { in: many(sums.tokens_in), out: many(sums.tokens_out) }) + (sums.cost ? " · " + costText(sums.cost) : "");

// Today, 7 days and 30 days, whatever the period.
function UsageFacts({ byDay }: { byDay: TokenGroups }): JSX.Element {
  return (
    <Facts columns={3} items={[
      [t("today"), sumsText(periodSums(byDay.rows, 1)), { mono: true }],
      [t("7 days"), sumsText(periodSums(byDay.rows, 7)), { mono: true }],
      [t("30 days"), sumsText(periodSums(byDay.rows, 30)), { mono: true }],
    ]} />
  );
}

type SplitProps = { split: UsageBy; onSplit: (by: UsageBy) => void; groups: TokenGroups | null };

// Tokens in, split by provider or use.
function UsageSplit({ split, onSplit, groups }: SplitProps): JSX.Element {
  const label = split === "use" ? t("tokens in by use") : t("tokens in by provider");
  return (
    <>
      <div class="use-row">
        <span class="hint grow">{t("split by")}</span>
        <Segmented label={t("split by")} value={split} onChange={onSplit}
          options={SPLITS.map((by) => ({ value: by, label: by === "use" ? t("use") : t("provider") }))} />
      </div>
      {groups && <KindBar indexed kinds={splitOf(split, groups.rows)} label={label} format={many} />}
    </>
  );
}

const GROUP_WORDS: Record<string, () => string> = { model: () => t("model"), use: () => t("use"), project: () => t("project"), provider: () => t("provider") };

// The period's figures, a row per group and a total.
function UseTable({ groups }: { groups: TokenGroups }): JSX.Element {
  const figures = (row: TokenGroups["total"]) => [
    row.calls, many(row.tokens_in), many(row.cache_in), many(row.tokens_out), row.searches,
  ].map((value, at) => <td key={at}>{value}</td>);
  const cost = (row: TokenGroups["total"]) => <td class={row.priced ? undefined : "none"} title={row.priced ? undefined : t("no price known")}>{costText(row.cost)}</td>;
  return (
    <table class="use-table">
      <thead><tr><th>{GROUP_WORDS[groups.by]()}</th><th>{t("calls")}</th><th>{t("in")}</th><th>{t("cached")}</th><th>{t("out")}</th><th>{t("searches")}</th><th>{t("cost")}</th></tr></thead>
      <tbody>
        {groups.rows.map((row) => <tr key={row.key}><td class={row.key ? undefined : "none"}>{keyName(groups.by, row.key)}</td>{figures(row)}{cost(row)}</tr>)}
        <tr class="total"><td>{t("all")}</td>{figures(groups.total)}{cost(groups.total)}</tr>
      </tbody>
    </table>
  );
}

type GroupedProps = { days: number; day: string | null; onAll: () => void; group: UsageBy; onGroup: (by: UsageBy) => void; groups: TokenGroups | null };

// What the table counts: the period, or the day picked with a way back to the period.
function GroupedOver({ days, day, onAll }: Pick<GroupedProps, "days" | "day" | "onAll">): JSX.Element {
  if (!day) return <span class="hint grow">{tn(days, "today, by", "{n} days, by")}</span>;
  return (
    <span class="hint grow">{t("{day}, by", { day: dayText(day + "T00:00", { year: true }) })}{" "}
      <button type="button" class="btn text small" onClick={onAll}>{tn(days, "all of today", "all {n} days")}</button></span>
  );
}

function UsageGrouped({ days, day, onAll, group, onGroup, groups }: GroupedProps): JSX.Element {
  const unpriced = groups ? groups.total.calls - groups.total.priced : 0;
  return (
    <div class="use-side">
      <div class="use-row">
        <GroupedOver days={days} day={day} onAll={onAll} />
        <Segmented label={t("group by")} value={group} onChange={onGroup}
          options={GROUPS.map((by) => ({ value: by, label: GROUP_WORDS[by]() }))} />
      </div>
      {groups && <UseTable groups={groups} />}
      <span class="hint">{unpriced > 0 && tn(unpriced, "{n} call unpriced (local models). ", "{n} calls unpriced (local models). ")}
        {t("Cost is an estimate from the agent library's price list.")}</span>
    </div>
  );
}

type UsageProps = { filters: Filters; project: string | null; bar: DockBarOf };

export function Usage({ filters, project, bar }: UsageProps): JSX.Element {
  const [period, setPeriod] = usePref("log.usage.days", "30", { scope: "global", valid: (value) => PERIODS.includes(value as string) });
  const [split, setSplit] = usePref<UsageBy>("log.usage.split", "provider", { scope: "global", valid: (value) => SPLITS.includes(value as UsageBy) });
  const [group, setGroup] = usePref<UsageBy>("log.usage.group", "model", { scope: "global", valid: (value) => GROUPS.includes(value as UsageBy) });
  // The day picked on the calendar, for this look only; null is the period.
  const [day, setDay] = useState<string | null>(null);
  const counted = filters.filters.project;
  const days = Number(period);
  const byDay = useUsage("day", CALENDAR_DAYS, counted);
  const splitRows = useUsage(split, days, counted, day);
  const grouped = useUsage(group, days, counted, day);
  const controls = (
    <>
      <Segmented label={t("period")} value={period} onChange={(value) => { setDay(null); setPeriod(value); }}
        options={[{ value: "1", label: t("today") }, { value: "7", label: t("7 days") }, { value: "30", label: t("30 days") }]} />
      <ScopeChoice filters={filters} project={project} />
    </>
  );
  if (byDay && !byDay.total.calls) {
    return <>{bar(controls)}<EmptyState className="log-empty" icon={IconChart} title={t("no model was asked yet.")}>
      {t("Every call to a model counts here: the board's chat, writing prompts, tags, looks, story.")}</EmptyState></>;
  }
  return (
    <>
      {bar(controls)}
      <div class="use-body">
        <div class="use-main">
          {byDay && <UsageFacts byDay={byDay} />}
          <span class="hint">{t("tokens in per day")}</span>
          {byDay && <ActivityGrid days={calendarDays(byDay.rows)} label={t("tokens in by day")} selected={day} onPick={setDay}
            counted={(total) => t("{n} tokens in", { n: many(total) })} />}
          <UsageSplit split={split} onSplit={setSplit} groups={splitRows} />
        </div>
        <UsageGrouped days={days} day={day} onAll={() => setDay(null)} group={group} onGroup={setGroup} groups={grouped} />
      </div>
    </>
  );
}
