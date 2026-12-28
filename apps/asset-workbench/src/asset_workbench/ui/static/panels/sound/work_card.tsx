// While lines are recorded or sounds made: what of, how many takes are made, a stop and the way to
// the jobs page. The rows say each one's own state (voices canvas 2026-12-27).

import type { JSX } from "preact";
import { useContext } from "../../vendor/hooks.module.js";
import { t, tn } from "../../lib/i18n.js";
import { placeHref } from "../../lib/route.js";
import { Segments } from "../../shared/job_parts.js";
import { JobContext } from "../../state/progress_context.js";
import { isEffectWork } from "../../state/progress_model.js";
import type { RenderEntry } from "../../state/progress_model.js";
import { IconRing, IconStop } from "../../ui/icons.js";
import { isToCome, itemsOf, rowsIn } from "./work.js";
import type { Item } from "./work.js";

const segmentOf = (item: Item, isNext: boolean): string => (item.take ? "ok" : item.status === "failed" ? "fail" : item.status === "skipped" ? "skip" : isNext ? "run" : "");

function titleOf(entry: RenderEntry, items: ReadonlyArray<Item>): string {
  const rows = rowsIn(entry, items);
  const isEffect = isEffectWork(entry);
  if (entry.state !== "running") return isEffect ? tn(rows, "{n} sound waits its turn", "{n} sounds wait their turn") : tn(rows, "{n} line waits its turn", "{n} lines wait their turn");
  const each = rows ? Math.round(items.length / rows) : 1;
  const takes = tn(each, "{n} take", "{n} takes");
  return isEffect ? tn(rows, "Making {n} sound, {takes} each", "Making {n} sounds, {takes} each", { takes }) : tn(rows, "Recording {n} line, {takes} each", "Recording {n} lines, {takes} each", { takes });
}

export function WorkCard({ entry }: { entry: RenderEntry }): JSX.Element {
  const { line, renders } = useContext(JobContext);
  const items = itemsOf(entry, line);
  const made = items.filter((item) => item.take).length;
  const isCut = entry.state === "interrupted";
  const isHeld = isCut || !!line?.paused;
  const isGoing = entry.state === "running" && !isHeld;
  const next = isGoing ? items.findIndex(isToCome) : -1;
  return (
    <div class="job sound-job"><div class="job-head"><IconRing spin={isGoing} size="md" /><span class="job-title">{titleOf(entry, items)}</span>
      {items.length > 0 && <span class="hint mono">{t("{n} of {count}", { n: made, count: items.length })}</span>}
      {isHeld && <span class="hint">{isCut ? t("cut off by a restart") : t("paused")}</span>}<span class="grow"></span>
      {isHeld && <button type="button" class="btn tonal small" onClick={() => { void renders.resume(); }}>{t("resume")}</button>}
      <button type="button" class="btn tonal small stopper" title={t("the takes made so far stay")} onClick={() => { void renders.abort(entry.id); }}><IconStop size="sm" /> {t("stop")}</button>
      <button type="button" class="btn text small" onClick={() => { location.hash = placeHref("jobs", { job: entry.id }); }}>{t("jobs →")}</button></div>
      {items.length > 0 && <Segments states={items.map((item, at) => segmentOf(item, at === next))} label={t("takes made")} now={made} max={items.length} />}
    </div>
  );
}
