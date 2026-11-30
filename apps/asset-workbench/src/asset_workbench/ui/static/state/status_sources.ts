// What the title bar's status icon and its panel tell of (canvas 2026-11-21, S3): a row per thing
// the workbench watches, each from a registered feed. A feed is a hook answering its rows now;
// the built-in ones (app/status_feeds.ts) are every connection check, ComfyUI's among them, and
// a newer version. Another (a game's engine sync) is one more `registerStatusFeed`, never a change
// to the icon or the panel. Feeds are registered once, as their module loads (before the page
// first draws), so the hooks run in the same order on every render.

// Where a row is shown: under *connections*, *this game* or *the app*, in that order.
export type StatusGroup = "connections" | "game" | "app";
export const STATUS_GROUPS: ReadonlyArray<StatusGroup> = ["connections", "game", "app"];

// The row's dot: up, down, behind or held, news, and not known yet.
export type StatusTone = "ok" | "danger" | "warn" | "info" | "unknown";

// A row's one action (`btn text small`), and a second one said in its state line. One that
// `leaves` (opens settings) closes the panel first; one that does not (check now) keeps it open,
// so its answer is seen.
export type StatusAction = { label: string; run: () => void; isBusy?: boolean; leaves?: boolean };

// Which of several saved ones is in use (ComfyUI's hosts, the LLM's connections), as a small select
// under the row's line: its name says which, picking one puts it in use.
export type StatusChoice = { label: string; value: string; options: [string, string][]; onPick: (value: string) => void };

export type StatusSource = {
  id: string;
  group: StatusGroup;
  name: string;
  tone: StatusTone;
  // the state under the name: where, which version, how long it took, or why it failed
  line: string;
  action?: StatusAction;
  more?: StatusAction;
  choice?: StatusChoice;
  // first being asked: the icon stays quiet rather than say all answers
  isChecking?: boolean;
  // news already looked at (an update once settings › updates was opened): the row stays, the
  // icon no longer turns to it
  isSeen?: boolean;
};

export type StatusFeed = () => ReadonlyArray<StatusSource>;

const feeds: StatusFeed[] = [];

// Adds a feed; call it once, as its module loads.
export function registerStatusFeed(feed: StatusFeed): void {
  if (!feeds.includes(feed)) feeds.push(feed);
}

// Every row now, from every feed in the order they were registered.
export function useStatusSources(): StatusSource[] {
  return feeds.flatMap((feed) => [...feed()]);
}

// What the icon says of them all: how many need a look (down, or behind), and its tone.
export type StatusSum = { count: number; tone: "danger" | "warn" | "info" | "checking" | "quiet" };

export function statusSum(sources: ReadonlyArray<StatusSource>): StatusSum {
  const count = sources.filter((source) => source.tone === "danger" || source.tone === "warn").length;
  if (sources.some((source) => source.tone === "danger")) return { count, tone: "danger" };
  if (count) return { count, tone: "warn" };
  if (sources.some((source) => source.tone === "info" && !source.isSeen)) return { count, tone: "info" };
  return { count, tone: sources.some((source) => source.isChecking) ? "checking" : "quiet" };
}
