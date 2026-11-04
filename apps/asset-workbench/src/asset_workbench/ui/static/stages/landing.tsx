// The landing page: what shows with no game open, and with no rail, since every place belongs
// to a game (canvas 2026-10-24, G1). The games come first, newest opened on top, since most
// visits are a return; each card previews its latest renders and says what it holds and where
// it stands. The dashed card beside them is the way in for a new game, by idea or by footage.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { agoText, folderName, plural } from "../lib/format.js";
import * as api from "../lib/api.js";
import { ActivityGrid, KindBar, activityStats, dayLabel, kindTotals } from "../ui/activity.js";
import { IconFilm, IconText } from "../ui/icons.js";
import { Thumb } from "../shared/thumb.js";

type ProjectEntry = Schema<"ProjectEntry">;
type Summary = Schema<"ProjectSummary">;
type Day = Schema<"ProjectActivity">["days"][number];

const PREVIEW_SLOTS = 4;

// "opened 3 days ago"; a project never opened since it was added says so.
function ago(stamp: string | null): string {
  const text = agoText(stamp);
  return text ? `opened ${text}` : "not opened yet";
}

type SummaryProps = { summary: Summary };

function Previews({ entry, summary }: { entry: ProjectEntry; summary: Summary | undefined }): JSX.Element {
  const have = summary ? Math.min(summary.previews, PREVIEW_SLOTS) : 0;
  return <span class="proj-tiles">
    {Array.from({ length: PREVIEW_SLOTS }, (_, i) =>
      <span class="proj-tile" key={i}>
        {i < have && summary && <Thumb src={api.projects.previewUrl(entry.id, i, 160, summary.renders)} fallback="" />}
      </span>
    )}
  </span>;
}

function Counts({ summary }: SummaryProps): JSX.Element {
  const cells: Array<[string, number]> = [
    ["prompts", summary.prompts],
    ["renders", summary.renders],
    ["frames", summary.frames],
    ...(summary.sources ? [["footage", summary.sources] as [string, number]] : []),
  ];
  return <span class="proj-counts">
    {cells.map(([label, count]) => <span key={label} class={count === 0 ? "none" : ""}>
      <b>{count}</b><span>{label}</span>
    </span>)}
  </span>;
}

function Milestones({ summary }: SummaryProps): JSX.Element {
  return <span class="proj-miles">
    {summary.milestones.map((milestone) => <span key={milestone.name} class={milestone.state}>
      <i></i>{milestone.name}
    </span>)}
  </span>;
}

// How far back the calendar goes, and what a day is told as: its kinds, most first.
const ACTIVITY_WEEKS = 26;

type ActivityProps = { days: Day[]; picked: string | null; onPick: (date: string | null) => void };

// What was done lately: totals, the calendar, and, for the day picked, what it was made of.
function Activity({ days, picked, onPick }: ActivityProps): JSX.Element {
  const stats = activityStats(days);
  const day = days.find((d) => d.date === picked);
  const kinds = kindTotals(day ? day.kinds : days);
  return <div class="activity-card">
    <div class="landing-label">activity</div>
    <div class="activity-stats">
      <div><b>{stats.total}</b><span>events in {ACTIVITY_WEEKS} weeks</span></div>
      <div><b>{plural(stats.streak, "day")}</b><span>current streak</span></div>
      <div><b>{stats.busiest ? dayLabel(stats.busiest.date) : "-"}</b><span>busiest day</span></div>
    </div>
    <div class="activity-panel">
      <ActivityGrid days={days} weeks={ACTIVITY_WEEKS} selected={picked} onPick={onPick} />
      <div class="activity-day">
        {day && <div class="activity-day-head">
          <div>{dayLabel(day.date)} <span>· {day.total} events in {plural(day.projects.length, "project")}</span></div>
          <button type="button" class="btn text small" onClick={() => onPick(null)}>clear</button>
        </div>}
        <KindBar kinds={kinds} />
      </div>
    </div>
  </div>;
}

type ProjectCardProps = { entry: ProjectEntry; summary: Summary | undefined; isFirst: boolean; lit: string; onOpen: (id: string) => void };

function ProjectCard({ entry, summary, isFirst, lit, onOpen }: ProjectCardProps): JSX.Element {
  return <button class={"proj-card" + (isFirst ? " first" : "") + lit} title={entry.path} onClick={() => onOpen(entry.id)}>
    <Previews entry={entry} summary={summary} />
    <span class="proj-name">{entry.label || folderName(entry.path)}</span>
    <span class="proj-path">{entry.path}</span>
    {summary && <Counts summary={summary} />}
    {summary && <Milestones summary={summary} />}
    <span class="proj-foot">
      <span class="proj-when">{ago(entry.last_opened)}</span>
      <span class="proj-go">{isFirst ? "continue" : "open"} →</span>
    </span>
  </button>;
}

function NewGameCard({ onNew }: { onNew: (door: string) => void }): JSX.Element {
  return <div class="proj-card new">
    <span class="proj-name">start a new game</span>
    <button class="door" onClick={() => onNew("idea")}>
      <span class="proj-icon"><IconText size="lg" /></span>
      <span class="door-text"><b>from an idea</b><span>prompts, then renders</span></span>
    </button>
    <button class="door" onClick={() => onNew("frames")}>
      <span class="proj-icon"><IconFilm size="lg" /></span>
      <span class="door-text"><b>from footage</b><span>a video or a folder of frames</span></span>
    </button>
  </div>;
}

// The cards' summaries and the activity calendar's days, read again when a project comes or goes.
function useLandingData(entryCount: number): { summaries: Record<string, Summary>; days: Day[] } {
  const [summaries, setSummaries] = useState<Record<string, Summary>>({});
  const [days, setDays] = useState<Day[]>([]);
  // A failed read just leaves the cards bare; opening a project never needs it.
  useEffect(() => {
    api.projects.summaries().then(setSummaries).catch(() => {});
    api.projects.activity(ACTIVITY_WEEKS * 7).then((answer) => setDays(answer.days)).catch(() => {});
  }, [entryCount]);
  return { summaries, days };
}

type LandingProps = { entries: ProjectEntry[]; onOpen: (id: string) => void; onNew: (door: string) => void };

export function Landing({ entries, onOpen, onNew }: LandingProps): JSX.Element {
  const { summaries, days } = useLandingData(entries.length);
  const [picked, setPicked] = useState<string | null>(null);
  const pickedDay = days.find((d) => d.date === picked);
  const litOf = (id: string) => (pickedDay ? (pickedDay.projects.includes(id) ? " lit" : " dim") : "");

  const recent = [...entries].sort(
    (a, b) => (Date.parse(b.last_opened || "") || 0) - (Date.parse(a.last_opened || "") || 0)
  );
  return <div class="landing">
    <div class="hero">
      <img class="hero-mark" src="./logo.svg" alt="" />
      <h1>{recent.length ? "pick up where you left off" : "make something worth animating"}</h1>
      <p>write prompts, render them, then turn the keepers into sprite sheets and animations.</p>
    </div>

    {days.length > 0 && <Activity days={days} picked={picked} onPick={setPicked} />}

    {recent.length > 0 && <div class="landing-label">your games</div>}
    <div class="proj-grid">
      {recent.map((entry, i) => <ProjectCard key={entry.id} entry={entry} summary={summaries[entry.id]}
        isFirst={i === 0} lit={litOf(entry.id)} onOpen={onOpen} />)}
      <NewGameCard onNew={onNew} />
    </div>
  </div>;
}
