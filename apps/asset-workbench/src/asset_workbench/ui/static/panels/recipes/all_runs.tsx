// The recipes place's *all runs* tab (recipes canvas 2026-11-10, 4A3): every run on the line as a
// row, those that wait for you first, then those going, then those ended; each says the step it
// is on (or what it ended with) and opens in its tab. With no runs the tab is the start page.

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { PageHead } from "../../ui/page_head.js";
import { Segmented } from "../../ui/toggles.js";
import { EmptyState } from "../../ui/empty.js";
import { IconRing, IconRepeat } from "../../ui/icons.js";
import { ListRow, ListRows } from "../../ui/list_row.js";
import { placeItem } from "../../lib/route.js";
import { t, tn } from "../../lib/i18n.js";
import { timeText } from "../../lib/format.js";
import { isCutOff, isLive, isWaiting, progressOf, runNumber, stateText, stepLabel } from "./model.js";
import type { Run, StepDesc } from "./model.js";

type Filter = "all" | "going" | "ended";

type AllRunsProps = {
  runs: Run[];
  descs: Record<string, StepDesc>;
  isBusy: boolean;
  onOpen: (id: string) => void;
  onStop: (run: Run) => void;
};

export function AllRuns({ runs, descs, isBusy, onOpen, onStop }: AllRunsProps): JSX.Element {
  const [filter, setFilter] = useState<Filter>("all");
  const newest = [...runs].reverse();
  const waiting = newest.filter(isWaiting);
  const going = newest.filter(isLive);
  const ended = newest.filter((run) => !isLive(run) && !isWaiting(run));
  const row = (run: Run) => <RunRow key={run.id} run={run} runs={runs} descs={descs} isBusy={isBusy} onOpen={onOpen} onStop={onStop} />;
  const isShown = (part: Filter) => filter === "all" || filter === part;
  const isEmpty = (isShown("going") ? waiting.length + going.length : 0) + (isShown("ended") ? ended.length : 0) === 0;
  return (
    <>
      <PageHead title={t("all runs")} place={placeItem("recipes")} count={tn(runs.length, "{n} run", "{n} runs")}
        hint={t("{going} going · {waiting} wait for you", { going: going.length, waiting: waiting.length })}>
        <Segmented label={t("show")} value={filter} onChange={setFilter} options={[["all", t("all")], ["going", t("going")], ["ended", t("ended")]]} />
      </PageHead>
      <div class="rc-runs">
        {isShown("going") && <RunPart label={t("waits for you")} runs={waiting} row={row} />}
        {isShown("going") && <RunPart label={t("going")} runs={going} row={row} />}
        {isShown("ended") && <RunPart label={t("ended")} runs={ended} row={row} />}
        {isEmpty && <EmptyState inline icon={IconRepeat} title={t("no runs here")}>{t("a run started here or by an agent shows up at once")}</EmptyState>}
      </div>
    </>
  );
}

type RunPartProps = { label: string; runs: Run[]; row: (run: Run) => JSX.Element };

function RunPart({ label, runs, row }: RunPartProps): JSX.Element | null {
  if (!runs.length) return null;
  return <><span class="card-label">{label}</span><ListRows label={label}>{runs.map(row)}</ListRows></>;
}

type RunRowProps = { run: Run; runs: Run[]; descs: Record<string, StepDesc>; isBusy: boolean; onOpen: (id: string) => void; onStop: (run: Run) => void };

// A run's row: its ring, its name and number, where it is, its state, and open (stop while it
// goes, waits for you or stands cut off by a restart).
function RunRow({ run, runs, descs, isBusy, onOpen, onStop }: RunRowProps): JSX.Element {
  const { done, total, at } = progressOf(run);
  const where = at ? t("step {n} of {total}, {step}", { n: done + 1, total, step: stepLabel(descs[at.step], at.step) }) : stateText(run.state);
  const isEnded = !isLive(run) && !isWaiting(run);
  const when = isEnded ? t("ended {when}", { when: timeText(run.ended_at) }) : t("started {when}", { when: timeText(run.started_at ?? run.asked_at) });
  const line = [isEnded ? (run.error || t("{done} of {total} steps", { done, total })) : where, when].join(" · ");
  return (
    <ListRow lead={<IconRing className="rt-ring" size="xl" percent={total ? (done * 100) / total : 0} spin={run.state === "waiting"} />}
      name={run.label} kind={t("run {n}", { n: runNumber(runs, run) })} line={line}
      what={<span class={"rc-run-state " + run.state}>{isLive(run) && !isCutOff(run) ? `${done}/${total}` : stateText(run.state)}</span>}>
      {!isEnded && <button type="button" class="btn text small" disabled={isBusy} onClick={() => onStop(run)}>{t("stop the run")}</button>}
      <button type="button" class={"btn small " + (isWaiting(run) ? "filled" : "tonal")} onClick={() => onOpen(run.id)}>{t("open")}</button>
    </ListRow>
  );
}
