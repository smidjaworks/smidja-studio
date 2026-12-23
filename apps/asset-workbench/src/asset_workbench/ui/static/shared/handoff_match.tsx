// "Check they match": the describe pipeline reads renders and says whether they show the same
// character, and which differ and why. The build sheet (handoff.tsx) and add to the catalog
// (make_dialog.tsx) both ask it; this is the check, its field and its summary. One check reads
// at most CHECK_MAX renders, so more are read in batches, one after another, until all are read;
// a batch compares its renders with each other. The pipeline is the game's default describe one.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { useBanner } from "../ui/banner.js";
import { jobLine, useJob, useProgress } from "../state/progress.js";
import { useDescribePipelines } from "./describe_pick.js";
import * as api from "../lib/api.js";
import { joined, pipelineFileName } from "../lib/format.js";
import { t } from "../lib/i18n.js";
import { noDescribePipeline } from "./pipeline_needs.js";

export const CHECK_MIN = 3;
export const CHECK_MAX = 32;

// What a check found: the ids it read, the odd ones with why, what they agree on, and the pipeline.
export type MatchResult = Exclude<Answer<"checkRenderLikeness">, { cancelled: true }>;
export type OddRender = MatchResult["odd"][number];

// Why the check cannot run now, or "".
function whyNot(pick: { none: boolean }, count: number): string {
  if (pick.none) return noDescribePipeline();
  if (count < CHECK_MIN) return t("there must be at least {n} images to compare", { n: CHECK_MIN });
  return "";
}

// The ids in batches of at most CHECK_MAX, as even as they can be, so no batch is too small to compare.
function batchesOf(ids: ReadonlyArray<string>): string[][] {
  const count = Math.max(1, Math.ceil(ids.length / CHECK_MAX));
  const size = Math.max(1, Math.ceil(ids.length / count));
  const batches: string[][] = [];
  for (let at = 0; at < ids.length; at += size) batches.push(ids.slice(at, at + size));
  return batches;
}

// What the batches read so far found, as one answer.
function mergedResult(found: ReadonlyArray<MatchResult>): MatchResult {
  return {
    ...found[0], checked: found.flatMap((one) => one.checked), odd: found.flatMap((one) => one.odd),
    agree: found.map((one) => one.agree).find(Boolean) || found[0].agree,
  };
}

type BatchAt = { at: number; of: number };

// Reads the batches one after another, saying each start and what was found so far; a stop ends it.
async function checkBatches(batches: string[][], checkOne: (ids: string[]) => Promise<Answer<"checkRenderLikeness">>,
  onBatch: (at: BatchAt) => void, onFound: (result: MatchResult) => void): Promise<void> {
  const found: MatchResult[] = [];
  for (const [index, ids] of batches.entries()) {
    onBatch({ at: index + 1, of: batches.length });
    const answer = await checkOne(ids);
    if ("cancelled" in answer) return;
    found.push(answer);
    onFound(mergedResult(found));
  }
}

// The likeness check of the renders in the sheet: run it, what it found, and its progress.
export function useMatchCheck(ids: string[]) {
  const track = useProgress();
  const showBanner = useBanner();
  const pick = useDescribePipelines();
  const { job, cancel } = useJob("likeness-renders");
  const [result, setResult] = useState<MatchResult | null>(null);
  const [batch, setBatch] = useState<BatchAt | null>(null);
  const checkOne = (part: string[]) => track(t("checking likeness"),
    (progressId: string) => api.generate.likeness({ ids: part, workflow: pick.workflow || null }, progressId), { stage: "likeness-renders" });
  const run = () => {
    setResult(null);
    checkBatches(batchesOf(ids), checkOne, setBatch, setResult)
      .catch((error: Error & { cancelled?: boolean }) => { if (!error.cancelled) showBanner.error(error); })
      .finally(() => setBatch(null));
  };
  const progress: string = job && job.running ? jobLine(job) : "";
  const oddOf = (id: string): OddRender | null => (result ? result.odd.find((odd) => odd.id === id) || null : null);
  const checked = (id: string): boolean => !!result && result.checked.includes(id);
  return { pick, result, running: batch !== null, batchLine: batchLine(batch), why: whyNot(pick, ids.length), run, stop: () => cancel(), progress, oddOf, checked };
}

// "batch 2 of 3" while a check reads more than one batch, else "".
const batchLine = (batch: BatchAt | null): string => (batch && batch.of > 1 ? t("batch {at} of {of}", { at: batch.at, of: batch.of }) : "");

// The foot's words while a check runs: what it does and, past one batch, which batch it reads.
export const checkingLine = (match: MatchCheck): string =>
  joined(t("checking they match"), match.batchLine);

export type MatchCheck = ReturnType<typeof useMatchCheck>;

export function MatchSummary({ result }: { result: MatchResult }): JSX.Element {
  const same = result.checked.length - result.odd.length;
  return (
    <p class="hint lk-summary" role="status">
      {result.odd.length
        ? t("{n} of {count} look like the same character", { n: same, count: result.checked.length })
        : t("all {count} look like the same character", { count: result.checked.length })}{
        result.agree ? " · " + t("they agree on {what}", { what: result.agree }) : ""} · {t("checked with {pipeline}", { pipeline: pipelineFileName(result.workflow) })}</p>
  );
}

type MatchFieldProps = { match: MatchCheck; hint: string };

// "Do they match": the check's button, its progress, and what it found; before a check, why it
// cannot run or else `hint`. It runs with the game's default describe pipeline.
export function MatchField({ match, hint }: MatchFieldProps): JSX.Element {
  return (
    <div class="handoff-field stack gap-6" role="region" aria-label={t("do they match")}>
      <span class="field-cap">{t("do they match")}</span>
      <div class="handoff-choices">
        <button type="button" class="btn tonal small" disabled={match.running || !!match.why} title={match.why}
          onClick={match.run}>{match.result ? t("check again") : t("check they match")}</button>
        {match.running && <><span class="hint">{joined(match.batchLine, match.progress || t("describing the images…"))}</span>
          <button type="button" class="btn text small" onClick={match.stop}>{t("stop")}</button></>}
        {!match.running && !match.result && <span class="hint">{match.why || hint}</span>}
      </div>
      {match.result && !match.running && <MatchSummary result={match.result} />}
    </div>
  );
}
