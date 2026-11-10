// The dock's usage tab (canvas 3B; usage tab canvas 2026-11-10, B): the tokens the models used,
// from the audit file's token_use, with no chart of its own. Today, 7 and 30 days as tiles that are
// also the period picked; tokens in per day on the calendar the game's activity uses (ActivityGrid);
// and a table grouped by model, use, project or provider over the period, under a bar split the
// same way (KindBar), each row keyed with its colour. A day picked on the calendar narrows the
// table to it (picked again, or a tile picked, back to the period). Cost is an estimate from the
// agent library's price list; a local model, one the list does not know, or a call kept before costs
// were has none.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { usePref } from "../../lib/prefs.js";
import { dayText } from "../../lib/format.js";
import { Segmented } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { ActivityGrid, KindBar } from "../../ui/activity.js";
import { IconChart } from "../../ui/icons.js";
import { t, tn } from "../../lib/i18n.js";
import { many } from "./log_model.js";
import { costText } from "./sessions_state.js";
import { ScopeChoice } from "./trail.js";
import type { DockBarOf, Filters } from "./trail.js";
import { calendarDays, keyName, periodSums, splitColours, splitOf, useUsage } from "./usage_state.js";
import type { TokenGroups, UsageBy } from "./usage_state.js";

// How far back the calendar reaches: 26 weeks.
const CALENDAR_DAYS = 182;
const PERIODS = ["1", "7", "30"];
const GROUPS: UsageBy[] = ["model", "use", "project", "provider"];
const PERIOD_WORDS: Record<string, () => string> = { "1": () => t("today"), "7": () => t("7 days"), "30": () => t("30 days") };

type TilesProps = { byDay: TokenGroups; period: string; onPeriod: (period: string) => void };

// Today, 7 days and 30 days: what each adds up to, and the one picked is the period counted beside.
function UsageTiles({ byDay, period, onPeriod }: TilesProps): JSX.Element {
  return (
    <div class="activity-stats" role="group" aria-label={t("period")}>
      {PERIODS.map((days) => {
        const sums = periodSums(byDay.rows, Number(days));
        const isOn = days === period;
        return (
          <button key={days} type="button" class={isOn ? "on" : undefined} aria-pressed={isOn} onClick={() => onPeriod(days)}>
            <span class="stat-name">{PERIOD_WORDS[days]()}</span>
            <b class="mono">{t("{n} in", { n: many(sums.tokens_in) })}</b>
            <span class="mono">{t("{n} out", { n: many(sums.tokens_out) }) + (sums.cost ? " · " + costText(sums.cost) : "")}</span>
          </button>
        );
      })}
    </div>
  );
}

const GROUP_WORDS: Record<string, () => string> = { model: () => t("model"), use: () => t("use"), project: () => t("project"), provider: () => t("provider") };

// The period's figures, a row per group keyed with its colour on the bar, and a total.
function UseTable({ groups }: { groups: TokenGroups }): JSX.Element {
  const colours = splitColours(groups.rows);
  const figures = (row: TokenGroups["total"]) => [
    row.calls, many(row.tokens_in), many(row.cache_in), many(row.tokens_out), row.searches,
  ].map((value, at) => <td key={at}>{value}</td>);
  const cost = (row: TokenGroups["total"]) => <td class={row.priced ? undefined : "none"} title={row.priced ? undefined : t("no price known")}>{costText(row.cost)}</td>;
  const name = (key: string) => <td class={key ? undefined : "none"}><i class={"use-key " + (colours.get(key) || "")}></i>{keyName(groups.by, key)}</td>;
  return (
    <table class="use-table">
      <thead><tr><th>{GROUP_WORDS[groups.by]()}</th><th>{t("calls")}</th><th>{t("in")}</th><th>{t("cached")}</th><th>{t("out")}</th><th>{t("searches")}</th><th>{t("cost")}</th></tr></thead>
      <tbody>
        {groups.rows.map((row) => <tr key={row.key}>{name(row.key)}{figures(row)}{cost(row)}</tr>)}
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

// The calls with no price, and where the cost comes from.
function CostHint({ groups }: { groups: TokenGroups | null }): JSX.Element {
  const unpriced = groups ? groups.total.calls - groups.total.priced : 0;
  return (
    <span class="hint">{unpriced > 0 && tn(unpriced, "{n} call has no price: a local model, one the price list does not know, or kept before costs were. ",
      "{n} calls have no price: a local model, one the price list does not know, or kept before costs were. ")}
      {t("Cost is an estimate from the agent library's price list.")}</span>
  );
}

function UsageGrouped({ days, day, onAll, group, onGroup, groups }: GroupedProps): JSX.Element {
  return (
    <div class="use-side">
      <div class="use-row">
        <GroupedOver days={days} day={day} onAll={onAll} />
        <Segmented label={t("group by")} value={group} onChange={onGroup}
          options={GROUPS.map((by) => ({ value: by, label: GROUP_WORDS[by]() }))} />
      </div>
      {groups && <KindBar indexed legend={false} kinds={splitOf(groups.by, groups.rows)} format={many}
        label={t("tokens in by {group}", { group: GROUP_WORDS[groups.by]() })} />}
      {groups && <UseTable groups={groups} />}
      <CostHint groups={groups} />
    </div>
  );
}

type UsageProps = { filters: Filters; project: string | null; bar: DockBarOf };

export function Usage({ filters, project, bar }: UsageProps): JSX.Element {
  const [period, setPeriod] = usePref("log.usage.days", "30", { scope: "global", valid: (value) => PERIODS.includes(value as string) });
  const [group, setGroup] = usePref<UsageBy>("log.usage.group", "model", { scope: "global", valid: (value) => GROUPS.includes(value as UsageBy) });
  // The day picked on the calendar, for this look only; null is the period.
  const [day, setDay] = useState<string | null>(null);
  const counted = filters.filters.project;
  const days = Number(period);
  const byDay = useUsage("day", CALENDAR_DAYS, counted);
  const grouped = useUsage(group, days, counted, day);
  const controls = <ScopeChoice filters={filters} project={project} />;
  if (byDay && !byDay.total.calls) {
    return <>{bar(controls)}<EmptyState className="log-empty" icon={IconChart} title={t("no model was asked yet")}>
      {t("Every call to a model counts here: the board's chat, writing prompts, tags, looks, story.")}</EmptyState></>;
  }
  return (
    <>
      {bar(controls)}
      <div class="use-body">
        <div class="use-main">
          {byDay && <UsageTiles byDay={byDay} period={period} onPeriod={(value) => { setDay(null); setPeriod(value); }} />}
          <span class="hint">{t("tokens in per day")}</span>
          {byDay && <ActivityGrid days={calendarDays(byDay.rows)} label={t("tokens in by day")} selected={day} onPick={setDay}
            counted={(total) => t("{n} tokens in", { n: many(total) })} />}
        </div>
        <UsageGrouped days={days} day={day} onAll={() => setDay(null)} group={group} onGroup={setGroup} groups={grouped} />
      </div>
    </>
  );
}
