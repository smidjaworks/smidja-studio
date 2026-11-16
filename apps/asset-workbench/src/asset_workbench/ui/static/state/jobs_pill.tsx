// The title bar's pill: the jobs bar's button (panels/jobs/). It is there whenever a game is
// open and reads *jobs* with what the bar holds: how many run and how many wait for the person
// ("jobs · 3 running · 2 wait for you"), quiet with nothing in it, amber while something waits
// for the person or is held, red while a job that failed waits to be looked at, pressed while the
// bar shows. A row hidden while it runs is not counted.
// It is a part of the bar's row, so it takes its own room beside history and the log.

import type { JSX } from "preact";
import { IconRing } from "../ui/icons.js";
import { t, tn } from "../lib/i18n.js";

// What the pill counts: the rows running (on a line or on this page), waiting their turn, and
// waiting for the person; whether one failed or is held (a paused render); and the first running
// row's bar, for the ring.
export type PillCounts = { running: number; waiting: number; you: number; isBad: boolean; isHeld: boolean; percent: number | "moving" | null };

// "jobs", then what runs and what waits for you; what waits its turn is said only while nothing runs.
export function pillText({ running, waiting, you }: PillCounts): string {
  return [
    t("jobs"),
    running ? t("{n} running", { n: running }) : "",
    !running && waiting ? t("{n} waiting", { n: waiting }) : "",
    you ? tn(you, "{n} waits for you", "{n} wait for you") : "",
  ].filter(Boolean).join(" · ");
}

type JobsPillProps = { counts: PillCounts; isOpen: boolean; isPinned: boolean; onToggle: () => void };

export function JobsPill({ counts, isOpen, isPinned, onToggle }: JobsPillProps): JSX.Element {
  const text = pillText(counts);
  const isQuiet = counts.running + counts.waiting + counts.you === 0;
  const tone = counts.isBad ? " bad" : counts.you || counts.isHeld ? " held" : isQuiet ? " quiet" : "";
  const ring = typeof counts.percent === "number" ? counts.percent : isQuiet || counts.running ? 0 : 100;
  return (
    <button type="button" class={"jobs-pill" + tone + (isOpen ? " on" : "")} aria-pressed={isOpen}
      aria-label={text + (counts.isBad ? ", " + t("needs a look") : "")}
      title={isPinned ? t("unpin the jobs bar") : t("what is running and what waits for you")} onClick={onToggle}>
      <IconRing className="jobs-ring" percent={ring} spin={counts.percent === "moving"} />
      <span class="jobs-text">{text}</span>
    </button>
  );
}
