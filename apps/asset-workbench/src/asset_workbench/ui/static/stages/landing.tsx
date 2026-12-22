// The games page: what shows with no game open, and with no rail, since every place belongs
// to a game (canvas 2026-10-24, G1). The games come first, newest opened on top, since most
// visits are a return; each card previews its latest renders and says what it holds and where
// it stands. The dashed card beside them is the way in for a new game, by idea or by footage.
// In the desktop it is the games window (TODO canvas 2026-12-19, w2; ADR 0009): a game with a
// window says so and *show its window*; any other opens in this window, which shows no game yet
// (TODO 2026-12-21), and in a browser in this tab. A card has no buttons: a click opens its game, a right-click
// its menu, which opens it too or removes it from the list, its folder left on disk (a game's tab did,
// before a window per game). A game whose folder is not found here draws
// its missing card instead (landing_missing.tsx).

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { agoText, folderName } from "../lib/format.js";
import * as api from "../lib/api.js";
import { ActivityGrid, KindBar, activityStats, dayLabel, kindTotals } from "../ui/activity.js";
import { IconFilm, IconText } from "../ui/icons.js";
import { ContextMenu } from "../ui/menus.js";
import { RemoveDialog } from "../shared/remove_dialog.js";
import { Thumb } from "../shared/thumb.js";
import { t, tn, tw, w } from "../lib/i18n.js";
import { MissingCard } from "./landing_missing.js";
import type { Relocate } from "./landing_missing.js";
import { useGamesInWindows } from "../lib/game_window.js";
import { inDesktopWindow, loadGameHere } from "../lib/shell.js";

type ProjectEntry = Schema<"ListedProject">;
type Summary = Schema<"ProjectSummary">;
type Day = Schema<"ProjectActivity">["days"][number];

const PREVIEW_SLOTS = 4;

// "opened 3 days ago"; a project never opened since it was added says so.
function ago(stamp: string | null): string {
  const text = agoText(stamp);
  return text ? t("opened {when}", { when: text }) : t("not opened yet");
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
    [t("prompts"), summary.prompts],
    [t("renders"), summary.renders],
    [t("frames"), summary.frames],
    ...(summary.sources ? [[t("footage"), summary.sources] as [string, number]] : []),
  ];
  return <span class="proj-counts">
    {cells.map(([label, count]) => <span key={label} class={count === 0 ? "none" : ""}>
      <b>{count}</b><span>{label}</span>
    </span>)}
  </span>;
}

// The milestones the server names (features/core/summary.py), in the page's words.
const MILESTONE_WORDS: Record<string, string> = { prompts: w("prompts"), renders: w("renders"), frames: w("frames"), sheet: w("sheet") };

function Milestones({ summary }: SummaryProps): JSX.Element {
  return <span class="proj-miles">
    {summary.milestones.map((milestone) => <span key={milestone.name} class={milestone.state}>
      <i></i>{tw(MILESTONE_WORDS[milestone.name] ?? milestone.name)}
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
  return <div class="activity-card stack gap-10">
    <div class="landing-label">{t("activity")}</div>
    <div class="activity-stats">
      <div><b>{stats.total}</b><span>{tn(stats.total, "event in {weeks} weeks", "events in {weeks} weeks", { weeks: ACTIVITY_WEEKS })}</span></div>
      <div><b>{tn(stats.streak, "{n} day", "{n} days")}</b><span>{t("current streak")}</span></div>
      <div><b>{stats.busiest ? dayLabel(stats.busiest.date) : "-"}</b><span>{t("busiest day")}</span></div>
    </div>
    <div class="activity-panel">
      <ActivityGrid days={days} weeks={ACTIVITY_WEEKS} selected={picked} onPick={onPick} />
      <div class="activity-day">
        {day && <div class="activity-day-head">
          <div>{dayLabel(day.date)} <span>· {tn(day.projects.length, "{events} events in {n} project", "{events} events in {n} projects", { events: day.total })}</span></div>
          <button type="button" class="btn text small" onClick={() => onPick(null)}>{t("clear")}</button>
        </div>}
        <KindBar kinds={kinds} />
      </div>
    </div>
  </div>;
}

type ProjectCardProps = {
  entry: ProjectEntry; summary: Summary | undefined; isFirst: boolean; lit: string; isInWindow: boolean; onOpen: (id: string) => void;
};
type Point = { x: number; y: number };

// What opening a card does: show the window its game already has in the desktop, else the game here.
function goWords(isFirst: boolean, isInWindow: boolean): string {
  if (isInWindow && inDesktopWindow()) return t("show its window");
  return isFirst ? t("continue") : t("open");
}

function ProjectCard({ entry, summary, isFirst, lit, isInWindow, onOpen, onMenu }: ProjectCardProps & { onMenu: (at: Point) => void }): JSX.Element {
  const openMenu = (event: MouseEvent) => {
    event.preventDefault();
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const isKey = event.clientX === 0 && event.clientY === 0;
    onMenu(isKey ? { x: box.left, y: box.top } : { x: event.clientX, y: event.clientY });
  };
  return <button class={"proj-card" + (isFirst ? " first" : "") + lit} title={entry.path} aria-haspopup="menu"
    onClick={() => onOpen(entry.id)} onContextMenu={openMenu}>
    <Previews entry={entry} summary={summary} />
    <span class="proj-name">{entry.label || folderName(entry.path)}</span>
    <span class="proj-path">{entry.path}</span>
    {summary && <Counts summary={summary} />}
    {summary && <Milestones summary={summary} />}
    <span class="proj-foot">
      <span class="proj-when">{isInWindow ? t("window open") : ago(entry.last_opened)}</span>
    </span>
  </button>;
}

type GameCardProps = ProjectCardProps & { onRemove: (entry: ProjectEntry) => void };

// A card and its right-click's menu: the game opened, or removed from the list. A game with a
// window open is closed in that window first.
function GameCard({ onRemove, ...card }: GameCardProps): JSX.Element {
  const [menuAt, setMenuAt] = useState<Point | null>(null);
  const name = card.entry.label || folderName(card.entry.path);
  const items: MenuItem[] = [
    { id: "open", label: goWords(card.isFirst, card.isInWindow) },
    "divider",
    {
      id: "remove", label: t("remove from the list…"), danger: true, disabled: card.isInWindow,
      desc: card.isInWindow ? t("its window is open; close it first") : t("its folder stays on disk"),
    },
  ];
  const pick = (id: string) => (id === "open" ? card.onOpen(card.entry.id) : onRemove(card.entry));
  return <div class="proj-card-wrap">
    <ProjectCard {...card} onMenu={setMenuAt} />
    {menuAt && <ContextMenu at={menuAt} label={name} items={items} onPick={pick} onClose={() => setMenuAt(null)} />}
  </div>;
}

type RemoveGameProps = { entry: ProjectEntry; onRemoved: () => void; onClose: () => void };

// "remove fox girl from the list?": the game leaves the list; its folder and files stay, and
// opening the folder again brings it back.
function RemoveGame({ entry, onRemoved, onClose }: RemoveGameProps): JSX.Element {
  const name = entry.label || folderName(entry.path);
  const remove = () => api.projects.remove(entry.id).then(onRemoved);
  return <RemoveDialog title={t("remove {name} from the list?", { name })} action={t("remove from the list")}
    stays={t("Its folder and everything in it stay on disk: {path}", { path: entry.path })}
    undone={t("open its folder again to bring it back")} onConfirm={remove} onClose={onClose} />;
}

function NewGameCard({ onNew }: { onNew: (door: string) => void }): JSX.Element {
  return <div class="proj-card new">
    <span class="proj-name">{t("start a new game")}</span>
    <button class="door" onClick={() => onNew("idea")}>
      <span class="proj-icon"><IconText size="lg" /></span>
      <span class="door-text"><b>{t("from an idea")}</b><span>{t("prompts, then renders")}</span></span>
    </button>
    <button class="door" onClick={() => onNew("frames")}>
      <span class="proj-icon"><IconFilm size="lg" /></span>
      <span class="door-text"><b>{t("from footage")}</b><span>{t("a video or a folder of frames")}</span></span>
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

type LandingProps = {
  entries: ProjectEntry[]; onOpen: (id: string) => void; onNew: (door: string) => void;
  onRemoved: () => void; onRelocate: Relocate;
};

export function Landing({ entries, onOpen, onNew, onRemoved, onRelocate }: LandingProps): JSX.Element {
  const { summaries, days } = useLandingData(entries.length);
  const [removing, setRemoving] = useState<ProjectEntry | null>(null);
  const inWindows = useGamesInWindows(entries.length);
  // In the desktop the shell loads the game into this window, or shows the window it already has.
  const handleOpen = (id: string): void => (inDesktopWindow() ? loadGameHere(id) : onOpen(id));
  const [picked, setPicked] = useState<string | null>(null);
  const pickedDay = days.find((d) => d.date === picked);
  const litOf = (id: string) => (pickedDay ? (pickedDay.projects.includes(id) ? " lit" : " dim") : "");

  const recent = [...entries].sort(
    (a, b) => (Date.parse(b.last_opened || "") || 0) - (Date.parse(a.last_opened || "") || 0)
  );
  return <div class="landing">
    <div class="hero">
      <img class="hero-mark" src="/logo.svg" alt="" />
      <h1>{recent.length ? t("pick up where you left off") : t("make something worth animating")}</h1>
      <p>{t("write prompts, render them, then turn the keepers into sprite sheets and animations.")}</p>
    </div>

    {days.length > 0 && <Activity days={days} picked={picked} onPick={setPicked} />}

    {recent.length > 0 && <div class="landing-label">{t("your games")}</div>}
    <div class="proj-grid">
      {recent.map((entry, i) => (entry.missing
        ? <MissingCard key={entry.id} entry={entry} onRemove={setRemoving} onRelocate={onRelocate} />
        : <GameCard key={entry.id} entry={entry} summary={summaries[entry.id]}
          isFirst={i === 0} lit={litOf(entry.id)} isInWindow={inWindows.has(entry.id)} onOpen={handleOpen} onRemove={setRemoving} />))}
      <NewGameCard onNew={onNew} />
    </div>
    {removing && <RemoveGame entry={removing} onRemoved={onRemoved} onClose={() => setRemoving(null)} />}
  </div>;
}
