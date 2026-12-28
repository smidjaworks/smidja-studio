// The jobs page (long-work canvas J2, TODO canvas 2026-12-19 JG): everything that runs, waits or
// ended lately, at #/jobs, a place the rail does not list (app/jobs_page.ts holds it). The title
// bar's *jobs* opens it, as do Shift+J, the palette and a working toast's *jobs →*, which names
// its row (`?job=<id>`). Its head: *← <the place it was opened from>*, *jobs* with what runs,
// waits and waits for you, and *show: now · ended today · all* (what ended is the render line's
// last few, ended_rows.ts). Under it five state tiles that filter (states.ts: running, waiting,
// needs you, failed and done today), then the table grouped by line (table.tsx) and the picked
// job's pane (pane.tsx) at its right.

import type { JSX } from "preact";
import { useContext, useState } from "../../vendor/hooks.module.js";
import { t, tn, w } from "../../lib/i18n.js";
import { joined } from "../../lib/format.js";
import { defineKeys, firstKeyOf, withKey } from "../../lib/keymap.js";
import { setHashParams, useHashParam, type PlaceParams } from "../../lib/route.js";
import { hasSide, soundHref } from "../../lib/sound_sides.js";
import { JobContext } from "../../state/progress_context.js";
import type { PillCounts } from "../../state/jobs_pill.js";
import { isEffectWork, isVoiceWork } from "../../state/progress_model.js";
import type { RenderEntry, RenderLine } from "../../state/progress_model.js";
import { EmptyState } from "../../ui/empty.js";
import { IconRing } from "../../ui/icons.js";
import type { IconSize } from "../../ui/icons.js";
import { PageHead } from "../../ui/page_head.js";
import { StatTiles } from "../../ui/stat_tiles.js";
import { Segmented } from "../../ui/toggles.js";
import { endedRows } from "./ended_rows.js";
import type { JobsShown } from "./ended_rows.js";
import { entryOf, tabOf } from "./facts.js";
import type { AgainLine, PageRow } from "./facts.js";
import { JobPane } from "./pane.js";
import type { JobRow, RowButton } from "./rows.js";
import { stateOf, stateTiles } from "./states.js";
import type { JobsState } from "./states.js";
import { JobsTable, groupsOf } from "./table.js";

// The page's own keys: Escape goes back where it was opened from (Shift+J is the shell's).
defineKeys("jobs", {
  back: { keys: ["escape"], label: w("back where you were"), fixed: true, hint: false },
});

// "1 running · 2 waiting · 1 waits for you", or that nothing runs.
function countOf({ running, waiting, you }: PillCounts): string {
  return joined(running && t("{n} running", { n: running }), waiting && t("{n} waiting", { n: waiting }),
    you && tn(you, "{n} waits for you", "{n} wait for you")) || t("nothing is running");
}

type HeadProps = { counts: PillCounts; shown: JobsShown; backLabel: string | null; onShown: (shown: JobsShown) => void; onBack: () => void };

function JobsPageHead({ counts, shown, backLabel, onShown, onBack }: HeadProps): JSX.Element {
  const key = firstKeyOf("jobs", "back");
  const back = <button type="button" class="btn text small" title={withKey(t("back where you were"), key)} onClick={onBack}>
    {t("← {place}", { place: backLabel ?? t("back") })}</button>;
  return (
    <PageHead title={t("jobs")} count={countOf(counts)} hint={t("what runs on this game's lines")} back={back}>
      <Segmented label={t("show")} value={shown} onChange={onShown}
        options={[["now", t("now")], ["today", t("ended today")], ["all", t("all")]]} />
    </PageHead>
  );
}

// Where a row's buttons lead: a render's tab in generate, the asset a render asked again is one
// more of; and a pipeline's title, for what one asked again renders.
type RowWays = { onOpenGenerate: (tab: string) => void; onOpenAsset: (library: string) => void; pipelineOf: (workflow: string) => string };

// What a render asked again renders, its pipeline by its title; null for any other row.
function againLineOf(page: PageRow, ways: RowWays): AgainLine | null {
  const again = entryOf(page)?.again;
  return again ? { pipeline: again.pipeline ? ways.pipelineOf(again.pipeline) : "", words: again.words, library: again.library } : null;
}

// Where the voice server's work is heard and picked: a recording's first line, the character the
// voices are for, or the first of the sounds. None while that side is off.
function soundWay(entry: RenderEntry | null): RowButton[] {
  const { lines, character_id: who, sounds } = (entry?.body ?? {}) as { lines?: string[]; character_id?: string; sounds?: string[] };
  const side = isEffectWork(entry) ? "effects" : "voices";
  if (!hasSide(side)) return [];
  const [label, params]: [string, PlaceParams] = side === "effects" ? [t("its sounds in effects →"), { sound: sounds?.[0] }]
    : entry?.kind === "cast" ? [t("in voices →"), { voice: who }] : [t("its lines in voices →"), { line: lines?.[0] }];
  return [{ label, onClick: () => { location.hash = soundHref(side, params); } }];
}

// A row with what the page adds: its line entry, and its way back: a render asked again leads to
// its picture in assets (TODO canvas 2026-12-19, 4), any other render to its tab in generate.
function pageRowOf(row: JobRow, entry: RenderEntry | null, ways: RowWays): PageRow {
  const bare: PageRow = { row, entry, more: [] };
  const again = againLineOf(bare, ways);
  const library = again?.library;
  if (again) return { ...bare, again, more: library ? [{ label: t("its picture in assets →"), onClick: () => ways.onOpenAsset(library) }] : [] };
  if (isVoiceWork(entryOf(bare))) return { ...bare, more: soundWay(entryOf(bare)) };
  const tab = tabOf(bare);
  return { ...bare, more: tab ? [{ label: t("open in generate →"), onClick: () => ways.onOpenGenerate(tab) }] : [] };
}

// The ended renders `which` asks for, but those a row of now already stands for (a tracked render
// that ended keeps its own row until it is dismissed).
function endedOf(line: RenderLine | null, which: JobsShown, now: PageRow[], ways: RowWays): PageRow[] {
  const listed = new Set(now.map(({ row }) => row.key));
  return endedRows(line, which).filter(({ entry }) => !listed.has(entry.id)).map(({ row, entry }) => pageRowOf(row, entry, ways));
}

type View = { now: PageRow[]; ended: PageRow[]; counted: JobRow[] };

// What the page lists: what runs and waits now unless only what ended today is shown, what ended
// as *show* says (today's too while a tile of the ended ones is picked), each of the picked state.
function useView(rows: JobRow[], shown: JobsShown, state: JobsState | null, ways: RowWays): View {
  const { line } = useContext(JobContext);
  const all = rows.map((row) => pageRowOf(row, null, ways));
  const today = endedOf(line, "today", all, ways);
  const isEndedPicked = state === "failed" || state === "done";
  const ended = shown === "now" ? (isEndedPicked ? today : []) : endedOf(line, shown, all, ways);
  const isOfState = ({ row }: PageRow): boolean => state === null || stateOf(row) === state;
  return { now: (shown === "today" ? [] : all).filter(isOfState), ended: ended.filter(isOfState), counted: [...all, ...today].map(({ row }) => row) };
}

// The pill's ring, empty, as the page's empty state has it.
const EmptyRing = ({ size }: { size?: IconSize }) => <IconRing size={size} />;

const emptyTitle = (shown: JobsShown, state: JobsState | null): string =>
  (state ? t("no job is in this state") : shown === "today" ? t("nothing has ended today") : t("nothing is running"));

type JobsPageProps = { rows: JobRow[]; counts: PillCounts; backLabel: string | null; onBack: () => void; ways: RowWays };

export function JobsPage({ rows, counts, backLabel, onBack, ways }: JobsPageProps): JSX.Element {
  const [shown, setShown] = useState<JobsShown>("now");
  const [state, setState] = useState<JobsState | null>(null);
  const asked = useHashParam("job");
  const view = useView(rows, shown, state, ways);
  const listed = [...view.now, ...view.ended];
  const picked = listed.find(({ row }) => row.key === asked) ?? listed[0] ?? null;
  return (
    <div class="stage jobs-page">
      <JobsPageHead counts={counts} shown={shown} backLabel={backLabel} onShown={setShown} onBack={onBack} />
      <div class="stage-body jobs-page-body">
        <StatTiles label={t("show the jobs that are")} tiles={stateTiles(view.counted)} value={state} onChange={setState} className="jobs-states" />
        <div class="jobs-split">
          {listed.length
            ? <JobsTable groups={groupsOf(view.now, view.ended)} picked={picked?.row.key ?? null} onPick={(key) => setHashParams({ job: key })} />
            : <EmptyState icon={EmptyRing} title={emptyTitle(shown, state)}>{t("what has ended is in history")}</EmptyState>}
          <JobPane page={picked} isEnded={!!picked && view.ended.includes(picked)} />
        </div>
      </div>
    </div>
  );
}
