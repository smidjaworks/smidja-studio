// The jobs page (canvas Fn4GGNfo, J1-jobs-page): the jobs bar's rows the full width of the window,
// at #/jobs, a place the rail does not list (app/jobs_page.ts holds it). Its head: *← <the place it
// was opened from>*, *jobs* with what runs, waits and waits for you, *show: now · ended today ·
// all* (what ended is the render line's last few, ended_rows.ts) and the line's pause. Under it
// two columns: the strips on the left (use_jobs.ts's rows, grouped as the bar groups them), one
// picked, lit in the info accent; the picked one in full on the right (page_detail.tsx).

import type { JSX } from "preact";
import { useContext, useState } from "../../vendor/hooks.module.js";
import { t, tn, w } from "../../lib/i18n.js";
import { defineKeys, firstKeyOf } from "../../lib/keymap.js";
import { JobContext } from "../../state/progress_context.js";
import type { PillCounts } from "../../state/jobs_pill.js";
import { EmptyState } from "../../ui/empty.js";
import { IconPause, IconPlay, IconRing } from "../../ui/icons.js";
import type { IconSize } from "../../ui/icons.js";
import { PageHead } from "../../ui/page_head.js";
import { Segmented } from "../../ui/toggles.js";
import { endedRows } from "./ended_rows.js";
import type { JobsShown } from "./ended_rows.js";
import { PickedJob } from "./page_detail.js";
import type { PageRow } from "./page_detail.js";
import { GROUPS, GROUP_WORDS } from "./rows.js";
import type { JobRow } from "./rows.js";
import { JobStrip } from "./strip.js";

// The page's own keys: Escape goes back where it was opened from (Shift+J is the shell's).
defineKeys("jobs", {
  back: { keys: ["escape"], label: w("back where you were"), fixed: true, hint: false },
});

type Section = { id: string; label: string; rows: PageRow[] };

// The left column's groups: what runs and waits now, as the bar groups it, then what ended.
function sectionsOf(rows: JobRow[], ended: PageRow[], shown: JobsShown): Section[] {
  const now = shown === "today" ? [] : GROUPS.map((group) => ({
    id: group, label: GROUP_WORDS[group](), rows: rows.filter((row) => row.group === group).map((row) => ({ row, entry: null })),
  }));
  return [...now, { id: "ended", label: t("ended"), rows: ended }].filter((section) => section.rows.length > 0);
}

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

type StripsProps = { sections: Section[]; picked: string | null; onPick: (key: string) => void };

function Strips({ sections, picked, onPick }: StripsProps): JSX.Element {
  return (
    <div class="jobs-page-list">
      {sections.map((section) => (
        <section key={section.id} class={"jobs-group " + section.id} aria-label={section.label}>
          <span class="field-cap">{section.label} · <span class="mono">{section.rows.length}</span></span>
          {section.rows.map(({ row }) => <JobStrip key={row.key} row={row} isPicked={row.key === picked} onPick={() => onPick(row.key)} />)}
        </section>
      ))}
    </div>
  );
}

// The pill's ring, empty, as the bar's empty state has it.
const EmptyRing = ({ size }: { size?: IconSize }) => <IconRing className="jobs-ring" size={size} />;

type JobsPageProps = {
  rows: JobRow[]; counts: PillCounts; backLabel: string | null; activeTab: string | null;
  onBack: () => void; onOpenGenerate: (tab: string) => void;
};

export function JobsPage({ rows, counts, backLabel, activeTab, onBack, onOpenGenerate }: JobsPageProps): JSX.Element {
  const { line } = useContext(JobContext);
  const [shown, setShown] = useState<JobsShown>("now");
  const [pickedKey, setPickedKey] = useState<string | null>(null);
  const sections = sectionsOf(rows, endedRows(line, shown), shown);
  const all = sections.flatMap((section) => section.rows);
  const picked = all.find(({ row }) => row.key === pickedKey) ?? all[0] ?? null;
  return (
    <div class="stage jobs-page">
      <JobsPageHead counts={counts} shown={shown} backLabel={backLabel} onShown={setShown} onBack={onBack} />
      {picked
        ? <div class="stage-body jobs-page-body">
          <Strips sections={sections} picked={picked.row.key} onPick={setPickedKey} />
          <PickedJob picked={picked} activeTab={activeTab} waiting={rows.filter((row) => row.group === "waiting").length} onOpenGenerate={onOpenGenerate} />
        </div>
        : <div class="stage-body"><EmptyState icon={EmptyRing} title={shown === "today" ? t("nothing has ended today") : t("nothing is running")}>
          {t("what has ended is in history")}</EmptyState></div>}
    </div>
  );
}
