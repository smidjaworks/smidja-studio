// The jobs page (long-work canvas, J2): everything that runs, waits or ended lately, one table the
// full width of the window, at #/jobs, a place the rail does not list (app/jobs_page.ts holds it).
// The title bar's *jobs* opens it, as do Shift+J, the palette and a working toast's *jobs →*, which
// names its row (`?job=<id>`). Its head: *← <the place it was opened from>*, *jobs* with what runs,
// waits and waits for you, *show: now · ended today · all* (what ended is the render line's last
// few, ended_rows.ts) and the line's pause. Under it the kinds as chips (renders, recipes, other
// work; only while there is more than one) and the table (table.tsx).

import type { JSX } from "preact";
import { useContext, useState } from "../../vendor/hooks.module.js";
import { t, tn, w } from "../../lib/i18n.js";
import { defineKeys, firstKeyOf } from "../../lib/keymap.js";
import { setHashParams, useHashParam } from "../../lib/route.js";
import { JobContext } from "../../state/progress_context.js";
import type { PillCounts } from "../../state/jobs_pill.js";
import type { RenderEntry } from "../../state/progress_model.js";
import { EmptyState } from "../../ui/empty.js";
import { IconPause, IconPlay, IconRing } from "../../ui/icons.js";
import type { IconSize } from "../../ui/icons.js";
import { PageHead } from "../../ui/page_head.js";
import { Segmented } from "../../ui/toggles.js";
import { endedRows } from "./ended_rows.js";
import type { JobsShown } from "./ended_rows.js";
import { KINDS, KIND_WORDS } from "./rows.js";
import type { JobRow, RowButton, RowKind } from "./rows.js";
import { JobsTable, groupsOf } from "./table.js";
import type { PageRow } from "./table.js";

// The page's own keys: Escape goes back where it was opened from (Shift+J is the shell's).
defineKeys("jobs", {
  back: { keys: ["escape"], label: w("back where you were"), fixed: true, hint: false },
});

// "1 running · 2 waiting · 1 waits for you", or that nothing runs.
function countOf({ running, waiting, you }: PillCounts): string {
  const said = [running ? t("{n} running", { n: running }) : "", waiting ? t("{n} waiting", { n: waiting }) : "",
    you ? tn(you, "{n} waits for you", "{n} wait for you") : ""].filter(Boolean);
  return said.length ? said.join(" · ") : t("nothing is running");
}

// The render line's pause, or its resume while it is held.
function LineButton(): JSX.Element | null {
  const { line, renders } = useContext(JobContext);
  if (!line) return null;
  return line.paused
    ? <button type="button" class="btn tonal small" onClick={() => { renders.resume(); }}><IconPlay size="md" /> {t("resume the line")}</button>
    : <button type="button" class="btn tonal small" title={t("nothing new starts; the render going holds after its image")}
      onClick={() => { renders.pause(); }}><IconPause size="md" /> {t("pause the line")}</button>;
}

type HeadProps = { counts: PillCounts; shown: JobsShown; backLabel: string | null; onShown: (shown: JobsShown) => void; onBack: () => void };

function JobsPageHead({ counts, shown, backLabel, onShown, onBack }: HeadProps): JSX.Element {
  const key = firstKeyOf("jobs", "back");
  const back = <button type="button" class="btn text small jobs-back" title={t("back where you were ({key})", { key })} onClick={onBack}>
    {t("← {place}", { place: backLabel ?? t("back") })}</button>;
  return (
    <PageHead title={t("jobs")} count={countOf(counts)} hint={t("what runs on this game's lines")} back={back}>
      <Segmented label={t("show")} value={shown} onChange={onShown}
        options={[["now", t("now")], ["today", t("ended today")], ["all", t("all")]]} />
      <LineButton />
    </PageHead>
  );
}

type KindChipsProps = { rows: PageRow[]; kind: RowKind | "all"; onKind: (kind: RowKind | "all") => void };

// *all N · renders N · recipes N · other work N*, the kinds there are; none while there is one.
function KindChips({ rows, kind, onKind }: KindChipsProps): JSX.Element | null {
  const present = KINDS.filter((each) => rows.some(({ row }) => row.kind === each));
  if (present.length < 2) return null;
  const counted = (each: RowKind): string => `${KIND_WORDS[each]()} ${rows.filter(({ row }) => row.kind === each).length}`;
  return <Segmented<RowKind | "all"> label={t("kind")} value={kind} onChange={onKind} className="jobs-kinds"
    options={[["all", `${t("all")} ${rows.length}`], ...present.map((each): [RowKind, string] => [each, counted(each)])]} />;
}

// The tab a render was asked in ("1" for one from before tabs), or null for no render.
const tabOf = (row: JobRow, entry: RenderEntry | null): string | null =>
  (row.job?.render ? row.job.entry?.tab ?? "1" : entry ? entry.tab ?? "1" : null);

// A row with what the page adds: a render's way to its tab in generate.
function withOpen(row: JobRow, entry: RenderEntry | null, onOpenGenerate: (tab: string) => void): PageRow {
  const tab = tabOf(row, entry);
  const more: RowButton[] = tab ? [{ label: t("open in generate →"), onClick: () => onOpenGenerate(tab) }] : [];
  return { row, more };
}

// The pill's ring, empty, as the page's empty state has it.
const EmptyRing = ({ size }: { size?: IconSize }) => <IconRing className="jobs-ring" size={size} />;

type JobsPageProps = { rows: JobRow[]; counts: PillCounts; backLabel: string | null; onBack: () => void; onOpenGenerate: (tab: string) => void };

export function JobsPage({ rows, counts, backLabel, onBack, onOpenGenerate }: JobsPageProps): JSX.Element {
  const { line } = useContext(JobContext);
  const [shown, setShown] = useState<JobsShown>("now");
  const [kind, setKind] = useState<RowKind | "all">("all");
  const picked = useHashParam("job");
  const now = shown === "today" ? [] : rows.map((row) => withOpen(row, null, onOpenGenerate));
  const ended = endedRows(line, shown).map(({ row, entry }) => withOpen(row, entry, onOpenGenerate));
  const isOfKind = ({ row }: PageRow): boolean => kind === "all" || row.kind === kind;
  const groups = groupsOf(now.filter(isOfKind), ended.filter(isOfKind));
  return (
    <div class="stage jobs-page">
      <JobsPageHead counts={counts} shown={shown} backLabel={backLabel} onShown={setShown} onBack={onBack} />
      <div class="stage-body jobs-page-body">
        <KindChips rows={[...now, ...ended]} kind={kind} onKind={setKind} />
        {groups.length
          ? <JobsTable groups={groups} picked={picked} onPick={(key) => setHashParams({ job: key })} />
          : <EmptyState icon={EmptyRing} title={shown === "today" ? t("nothing has ended today") : t("nothing is running")}>
            {t("what has ended is in history")}</EmptyState>}
      </div>
    </div>
  );
}
