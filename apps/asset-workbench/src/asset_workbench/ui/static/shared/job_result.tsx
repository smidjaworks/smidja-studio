// What a render left behind, as the generate stage shows it (jobpanel.tsx exports it), in the
// rows RenderJob (job_render.tsx) drew while it ran: the spinner becomes a tick and there is no
// stop, so the page keeps its shape when the job ends. What it says is job_model.ts's.

import type { JSX } from "preact";
import { ImageTile } from "./imagetile.js";
import { IconAlert, IconCheck, IconStop } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { pad } from "../lib/format.js";
import { resultChip, resultTitle } from "./job_model.js";
import type { FailedImage, JobPrompt, RunImage, UnfinishedImage } from "./job_model.js";
import { Segments, WrittenFrom } from "./job_parts.js";
import { t } from "../lib/i18n.js";

// How wide a job's tiles ask their pictures.
export const JOB_THUMB = 260;

type RetryCall = (images: ReadonlyArray<FailedImage | UnfinishedImage>) => void;

type ResultHeadProps = {
  images: RunImage[]; failed: FailedImage[]; unfinished: UnfinishedImage[]; isStopped: boolean; onRetry?: RetryCall | null;
};

// The head: a tick (a warning when some failed, a stop mark when stopped), the title, and the
// ways to render what is missing.
function ResultHead({ images, failed, unfinished, isStopped, onRetry }: ResultHeadProps): JSX.Element {
  const failedCount = failed.length;
  const TickIcon = failedCount ? IconAlert : IconCheck;
  return <div class="job-head">
    {isStopped
      ? <span class="jtick warn"><IconStop size="xl" /></span>
      : <TickIcon className={"jtick" + (failedCount ? " warn" : "")} stroke={3} />}
    <span class="job-title">{resultTitle(images, failedCount, images.length + failedCount + unfinished.length, isStopped)}</span>
    <span class="grow"></span>
    {isStopped && unfinished.length > 0 && onRetry && <button type="button" class="btn tonal small" onClick={() => onRetry(unfinished)}>
      {t("render the other {n}", { n: unfinished.length })}</button>}
    {failedCount > 0 && onRetry && <button type="button" class="btn filled" onClick={() => onRetry(failed)}>{failedCount === 1
        ? t("render the failed one again") : t("render the {n} failed ones again", { n: failedCount })}</button>}
  </div>;
}

type ResultLegendProps = { rendered: number; failed: number; cut: number; unmade: number };

// What each colour of the segments counts.
function ResultLegend({ rendered, failed, cut, unmade }: ResultLegendProps): JSX.Element {
  return <div class="legend">
    <span><i class="seg ok"></i>{t("{n} rendered", { n: rendered })}</span>
    {failed > 0 && <span><i class="seg fail"></i>{t("{n} failed", { n: failed })}</span>}
    {cut > 0 && <span><i class="seg abort"></i>{t("{n} interrupted", { n: cut })}</span>}
    {unmade > 0 && <span><i class="seg wait"></i>{t("{n} not started", { n: unmade })}</span>}
  </div>;
}

type ResultRowProps = {
  promptIndex: number; listed: JobPrompt | undefined; images: RunImage[]; failed: FailedImage[]; unfinished: UnfinishedImage[];
  onOpen: (imageId: string) => void; onRetry?: RetryCall | null; onStar?: ((image: RunImage) => void) | null;
};

// One prompt of the run: its label and chip, its text, and what it made, failed or left unmade.
function ResultRow({ promptIndex, listed, images, failed, unfinished, onOpen, onRetry, onStar }: ResultRowProps): JSX.Element {
  // The list may have been edited since this run; only trust its label when
  // the prompt at that position is still the one the image was made from.
  const prompt = listed && (!images.length || listed.prompt === images[0].prompt) ? listed : null;
  const name = prompt ? prompt.label : t("prompt {n}", { n: promptIndex + 1 });
  return <div class={"rprompt" + (unfinished.length && !images.length ? " dim" : "")}>
    <div class="rhead">
      <span class="plabel"><span class="pidx">{pad(promptIndex + 1)}</span> {name}</span>
      <span class={"rchip " + (failed.length ? "fail" : unfinished.length ? "" : "ok")}>
        {resultChip(images.length, failed.length, unfinished.length)}</span>
    </div>
    <div class="rtext-col"><div class="rtext">{prompt ? prompt.prompt : images[0]?.prompt}</div><WrittenFrom prompt={prompt} /></div>
    <div class="rtiles">
      {images.map((image) => <ImageTile compact key={image.id} item={image}
        src={api.generate.thumbUrl(image.id, JOB_THUMB)} playSrc={api.generate.imageUrl(image.id)} alt={image.prompt} caption={t("seed {seed}", { seed: image.seed ?? "" })}
        onOpen={() => onOpen(image.id)} onStar={onStar ? () => onStar(image) : undefined} />)}
      {failed.map((fail) => <ImageTile compact key={"f" + fail.index} status="failed" error={fail.error}
        caption={t("image {n}", { n: fail.image_index + 1 })}
        retryLabel={t("Retry image {n} of {name}", { n: fail.image_index + 1, name })}
        onRetry={onRetry ? () => onRetry([fail]) : undefined} />)}
      {unfinished.map((left) => <ImageTile compact key={"u" + left.image_index} status={left.aborted ? "aborted" : "skipped"}
        caption={t("seed {seed}", { seed: left.seed ?? "" })} />)}
    </div>
  </div>;
}

type RenderResultProps = {
  images: RunImage[]; prompts: JobPrompt[]; failed: FailedImage[]; stopped?: boolean; unfinished?: UnfinishedImage[];
  onOpen: (imageId: string) => void; onRetry?: RetryCall | null; onStar?: ((image: RunImage) => void) | null;
};

// `images` are only this run's; the rest live in the gallery. `unfinished` are the images a
// stop left unmade (interrupted, or never sent), with their seeds; `onRetry` renders them as
// the run would have.
export function RenderResult({ images, prompts, failed, stopped, unfinished = [], onOpen, onRetry, onStar }: RenderResultProps): JSX.Element {
  const isStopped = !!stopped;
  const failedCount = failed.length;
  const cut = unfinished.filter((left) => left.aborted).length;
  const segments = [...images.map(() => "ok"), ...failed.map(() => "fail"),
    ...unfinished.filter((left) => left.aborted).map(() => "abort"), ...unfinished.filter((left) => !left.aborted).map(() => "wait")];
  const promptIndexes = [...new Set([...images.map((image) => image.prompt_index), ...failed.map((fail) => fail.prompt_index),
    ...unfinished.map((left) => left.prompt_index)])].sort((a, b) => a - b);
  return <><div class={"job" + (failedCount && !isStopped ? " err" : isStopped ? " stopped" : "")}>
    <ResultHead images={images} failed={failed} unfinished={unfinished} isStopped={isStopped} onRetry={onRetry} />
    <Segments states={segments} label={t("images rendered")} now={images.length} max={segments.length} />
    {(isStopped || cut > 0) && <ResultLegend rendered={images.length} failed={failedCount} cut={cut} unmade={unfinished.length - cut} />}
    {(failedCount > 0 || isStopped) && <p class="hint">{t("The images that finished are kept below.")}{cut
      ? " " + t("An interrupted image is not a failure and leaves nothing behind.") : ""}</p>}
  </div>
  <div class="rlist stack gap-10">
    {promptIndexes.map((promptIndex) => <ResultRow key={promptIndex} promptIndex={promptIndex} listed={prompts[promptIndex]}
      images={images.filter((image) => image.prompt_index === promptIndex)}
      failed={failed.filter((fail) => fail.prompt_index === promptIndex)}
      unfinished={unfinished.filter((left) => left.prompt_index === promptIndex)}
      onOpen={onOpen} onRetry={onRetry} onStar={onStar} />)}
  </div></>;
}
