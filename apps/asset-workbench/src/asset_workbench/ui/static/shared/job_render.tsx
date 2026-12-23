// A render in flight, as the generate stage shows it (jobpanel.tsx exports it): every image
// from queued, through its sampler steps, to its thumbnail (or its error), with the render
// line's controls: pause and resume, stop now or after this image, and pause, resume or stop
// one prompt. What it says is job_model.ts's.

import type { ComponentChildren, JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { RenderLightbox } from "./lightbox.js";
import { clock } from "../state/progress.js";
import { ImageTile } from "./imagetile.js";
import { MenuButton } from "../ui/menus.js";
import { IconButton } from "../ui/icon_button.js";
import { IconChevronDown, IconPause, IconPlay, IconStop } from "../ui/icons.js";
import * as api from "../lib/api.js";
import { pad } from "../lib/format.js";
import { SEGMENT, eta, promptState, renderCounts, renderTitle, statusIn } from "./job_model.js";
import type { Job, JobPrompt, RenderCounts, RenderItem } from "./job_model.js";
import { Segments, Spinner, WrittenFrom } from "./job_parts.js";
import { JOB_THUMB } from "./job_result.js";
import { t, tn } from "../lib/i18n.js";

// The render line's controls (useJob's `renders`).
export type RenderControls = {
  pause: () => void;
  resume: () => void;
  abort: (id: string) => void;
  stopAll: (clear: boolean) => void;
  prompt: (id: string, promptIndex: number, action: "hold" | "release" | "stop") => void;
};

type TileProps = { item: RenderItem; prompt: string; skipping: boolean; onOpen: ((imageId: string) => void) | null };

// A render in flight, as the tile a finished one becomes.
function Tile({ item, prompt, skipping, onOpen }: TileProps): JSX.Element {
  const doneId = item.status === "done" && item.image_id ? item.image_id : null;
  return <ImageTile compact status={item.status} item={item} skipping={skipping}
    src={doneId ? api.generate.thumbUrl(doneId, JOB_THUMB) : undefined} playSrc={doneId ? api.generate.imageUrl(doneId) : undefined}
    alt={prompt} error={item.error}
    caption={item.status === "done" ? t("seed {seed}", { seed: item.seed ?? "" }) : t("image {n}", { n: item.image_index + 1 })}
    onOpen={onOpen && (() => onOpen(item.image_id ?? ""))} />;
}

// The ways a running render can be stopped, behind the stop button's caret.
const STOPS = (waiting: number): MenuItem[] => [
  { id: "now", label: t("Stop now"), desc: t("interrupts the image ComfyUI is on") },
  { id: "after", label: t("Stop after this image"), desc: t("lets it finish, sends no more") },
  ...(waiting > 0 ? ["divider" as const, { id: "all", label: t("Stop and clear waiting renders"),
    desc: tn(waiting, "also drops the render queued behind this one", "also drops the {n} renders queued behind this one") }] : []),
];

type HeadControlsProps = { job: Job; isPaused: boolean; controls: RenderControls; waiting: number; onStop: (how: string) => void };

// Pause or resume, and stop with its other ways behind the caret.
function HeadControls({ job, isPaused, controls, waiting, onStop }: HeadControlsProps): JSX.Element {
  return <>{isPaused
      ? <button type="button" class="btn tonal small" onClick={controls.resume}><IconPlay size="md" /> {t("resume")}</button>
      : <button type="button" class="btn tonal small" disabled={job.cancelling}
          title={t("hold once the image ComfyUI is on is done")} onClick={controls.pause}><IconPause size="md" /> {t("pause")}</button>}
    <span class="split">
      <button type="button" class="btn tonal small stopper" disabled={job.cancelling}
        title={t("stop now: the image ComfyUI is on is interrupted")} onClick={() => onStop("now")}><IconStop size="md" /> {t("stop")}</button>
      <MenuButton label={t("more ways to stop")} icon={<IconChevronDown size="md" />} disabled={job.cancelling}
        items={STOPS(waiting)} onPick={onStop} />
    </span></>;
}

type StatsProps = { job: Job; counts: RenderCounts; promptCount: number };

// Image and prompt reached, time spent and about how long is left.
function Stats({ job, counts, promptCount }: StatsProps): JSX.Element {
  const { finished, running, isPaused, isPausing } = counts;
  const total = job.items.length;
  const left = eta(job.items, job.elapsed_ms);
  const shown = running ? running.prompt_index + 1 : Math.min(finished + 1, promptCount);
  return <div class="job-stats">
    <div class="job-stat"><span>{t("Image")}</span><b>{Math.min(finished + (running ? 1 : 0), total)} / {total}</b></div>
    <div class="job-stat"><span>{t("Prompt")}</span><b>{shown} / {promptCount}</b></div>
    <div class="job-stat"><span>{t("Elapsed")}</span><b class="mono">{clock(job.elapsed_ms)}{isPaused && !isPausing ? " · " + t("paused") : ""}</b></div>
    <div class="job-stat"><span>{t("Left, about")}</span><b class="mono">{left == null ? "…" : "~ " + clock(left)}</b></div>
  </div>;
}

// What each colour of the segments counts.
function Legend({ counts }: { counts: RenderCounts }): JSX.Element {
  const { rendered, failed, cut, running, held, queued } = counts;
  return <div class="legend">
    <span><i class="seg ok"></i>{t("{n} rendered", { n: rendered })}</span>
    {failed > 0 && <span><i class="seg fail"></i>{t("{n} failed", { n: failed })}</span>}
    {cut > 0 && <span><i class="seg abort"></i>{t("{n} interrupted", { n: cut })}</span>}
    {running && <span><i class="seg run"></i>{t("1 running")}</span>}
    {held > 0 && <span><i class="seg hold"></i>{t("{n} held", { n: held })}</span>}
    <span><i class="seg wait"></i>{t("{n} queued", { n: queued })}</span>
  </div>;
}

type JobHeadProps = {
  job: Job; counts: RenderCounts; controls?: RenderControls | null; waiting: number; onStop?: (() => void) | null; aside?: ComponentChildren;
};

// The head: a spinner (a pause mark while paused), the title, `aside` (the jobs page's *open in
// generate →*) and the controls.
function JobHead({ job, counts, controls, waiting, onStop, aside }: JobHeadProps): JSX.Element {
  const { isPaused, isPausing } = counts;
  const stop = (how: string) => {
    if (how === "after") onStop?.();
    else if (how === "all") controls?.stopAll(true);
    else controls?.abort(job.id);
  };
  return <div class="job-head">
    {isPaused ? <span class="jspin still"><IconPause size="lg" /></span> : <Spinner />}
    <span class="job-title">{renderTitle(job, counts)}</span>
    {isPaused && !isPausing && <span class="rchip hold">{t("paused")}</span>}
    <span class="grow"></span>
    {aside}
    {controls && <HeadControls job={job} isPaused={isPaused} controls={controls} waiting={waiting} onStop={stop} />}
    {!controls && onStop && <button type="button" class="btn tonal" disabled={job.cancelling} onClick={onStop}>{t("stop after this image")}</button>}
  </div>;
}

type PromptControlsProps = { which: string; isHeld: boolean; onAct: (action: "hold" | "release" | "stop") => void };

// One prompt's own pause or resume, and stop.
function PromptControls({ which, isHeld, onAct }: PromptControlsProps): JSX.Element {
  return <>{isHeld
      ? <IconButton icon={IconPlay} size="sm" className="on" hint={t("resume this prompt")} label={t("resume {which}", { which })}
          onClick={() => onAct("release")} />
      : <IconButton icon={IconPause} size="sm" hint={t("pause this prompt; the others go on")} label={t("pause {which}", { which })}
          onClick={() => onAct("hold")} />}
    <IconButton icon={IconStop} size="sm" tone="danger" hint={t("stop this prompt")} label={t("stop {which}", { which })}
      onClick={() => onAct("stop")} /></>;
}

type PromptRowProps = { job: Job; prompt: JobPrompt; promptIndex: number; tiles: RenderItem[]; controls?: RenderControls | null; onOpen: (imageId: string) => void };

// One prompt of the render: its label and chip, its own controls, its text and its tiles.
function PromptRow({ job, prompt, promptIndex, tiles, controls, onOpen }: PromptRowProps): JSX.Element {
  const isHeld = (job.held || []).includes(promptIndex);
  const isStopped = (job.stopped_prompts || []).includes(promptIndex);
  const { isLive, isOpen, label, chip } = promptState(tiles, isHeld, isStopped);
  const statusOf = statusIn(job);
  return <div class={"rprompt" + (isLive ? " live" : "") + (isHeld ? " held" : "")}>
    <div class="rhead">
      <span class="plabel"><span class="pidx">{pad(promptIndex + 1)}</span> {prompt.label}</span>
      <div class="rrow">
        <span class={"rchip " + chip}>{label}</span>
        {controls && isOpen && !isStopped && !job.cancelling && <PromptControls which={t("prompt {n}", { n: promptIndex + 1 })} isHeld={isHeld}
          onAct={(action) => controls.prompt(job.id, promptIndex, action)} />}
      </div>
    </div>
    <div class="rtext-col"><div class="rtext">{prompt.prompt}</div><WrittenFrom prompt={prompt} /></div>
    <div class="rtiles">
      {tiles.map((tile) => <Tile key={tile.index} item={{ ...tile, status: statusOf(tile) }} prompt={prompt.prompt}
        skipping={!!job.cancelling || isStopped} onOpen={onOpen} />)}
    </div>
  </div>;
}

type RenderJobProps = {
  job: Job; prompts: JobPrompt[]; onStop?: (() => void) | null; controls?: RenderControls | null; waiting?: number; aside?: ComponentChildren;
};

// `controls` are the render line's (useJob's `renders`); without them the panel only shows.
// `aside` goes in its head before the controls.
export function RenderJob({ job, prompts, onStop, controls, waiting = 0, aside = null }: RenderJobProps): JSX.Element {
  const [openId, setOpenId] = useState<string | null>(null);
  const items = job.items;
  const counts = renderCounts(job);
  const statusOf = statusIn(job);
  const doneIds = items.filter((item) => item.status === "done" && item.image_id).map((item) => item.image_id as string);
  // A retry covers only some prompts, so the others get no row.
  const byPrompt = prompts.map((prompt, promptIndex) => ({ prompt, promptIndex, tiles: items.filter((item) => item.prompt_index === promptIndex) }))
    .filter((row) => row.tiles.length);
  return <><div class={"job" + (counts.isPaused ? " paused" : "")}>
    <JobHead job={job} counts={counts} controls={controls} waiting={waiting} onStop={onStop} aside={aside} />
    <Stats job={job} counts={counts} promptCount={prompts.length} />
    <Segments states={items.map((item) => SEGMENT[statusOf(item)])} label={t("images processed")} now={counts.finished} max={items.length} />
    <Legend counts={counts} />
    {counts.isPaused && <p class="hint">{counts.isPausing
      ? t("The image ComfyUI is on finishes first; then the render holds.")
      : t("Nothing is lost: resume carries on with the next image, with the same seeds.")}</p>}
  </div>
  <div class="rlist stack gap-10">
    {byPrompt.map(({ prompt, promptIndex, tiles }) => <PromptRow key={promptIndex} job={job} prompt={prompt} promptIndex={promptIndex}
      tiles={tiles} controls={controls} onOpen={setOpenId} />)}
  </div>
  {openId && <RenderLightbox ids={doneIds} id={openId} onClose={() => setOpenId(null)} />}</>;
}
