// The title bar's pill: the jobs whose stage is not on screen, the first one's progress as a
// ring, a click opens the list of strips. It is a part of the bar's row, so it takes its own
// room beside activity and the log and covers nothing. Red while a job waits to be looked at.
// What the pill and a strip say is progress_model.ts's.

import { useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import { IconPause, IconPlay, IconRing, IconStop } from "../ui/icons.js";
import { useKeys } from "../lib/keys.js";
import { useClickAway } from "../lib/hooks.js";
import { JobContext } from "./progress_context.js";
import { clock, pillOf, stripDetail } from "./progress_model.js";
import type { TrackedJob } from "./progress_model.js";
import { t } from "../lib/i18n.js";

// The pill's popover: open or not, closed by a click away, Escape, or the last strip going.
function usePillPopover(stripCount: number) {
  const [isOpen, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement | null>(null);
  useClickAway(box, () => setOpen(false), isOpen);
  useKeys((_event, key) => (key === "escape" ? (setOpen(false), true) : false), { active: isOpen, typing: "escape" });
  useEffect(() => { if (stripCount === 0) setOpen(false); }, [stripCount]);
  return { isOpen, setOpen, box };
}

export function JobsPill(): JSX.Element | null {
  const { strips, waiting, view, cancel, dismiss, renders } = useContext(JobContext);
  const { isOpen, setOpen, box } = usePillPopover(strips.length);
  if (strips.length === 0) return null;

  const { first, text, isKnown, isBad, percent, more } = pillOf(strips);
  const viewOf = (job: TrackedJob) => {
    const stage = job.stage;
    return stage && view ? () => { setOpen(false); view(stage); } : null;
  };
  return (
    <span class="jobs" ref={box}>
      <button type="button" class={"jobs-pill" + (isBad ? " bad" : first.paused ? " held" : "")} aria-expanded={isOpen}
        aria-haspopup="true" aria-label={t("running jobs: {text}", { text }) + (more ? ", " + t("{n} more", { n: more }) : "")}
        title={first.problem || first.label} onClick={() => setOpen(!isOpen)}>
        <IconRing className="jobs-ring" percent={first.running ? percent : 100} spin={first.running && !isKnown} />
        <span class="jobs-text">{text}</span>
        {more > 0 && <span class="jobs-more">+{more}</span>}
      </button>
      {isOpen && <div class="jobs-pop" role="region" aria-label={t("running jobs")}>
        {strips.map((job) => <Strip key={job.id} job={job} waiting={job.render ? waiting : 0}
          onView={viewOf(job)}
          onCancel={() => cancel(job.id)}
          onPause={job.render && job.running ? (job.paused ? renders.resume : renders.pause) : null}
          onAbort={job.render && job.running ? () => renders.abort(job.id) : null}
          onDismiss={() => dismiss(job.id)} />)}
      </div>}
    </span>
  );
}

type StripProps = {
  job: TrackedJob;
  waiting: number;
  onView: (() => void) | null;
  onCancel: () => void;
  onPause: (() => void) | null;
  onAbort: (() => void) | null;
  onDismiss: () => void;
};

// How long the job's count has stood still, measured across draws.
function useIdleMs(done: number): number {
  const moved = useRef({ done, at: Date.now() });
  if (moved.current.done !== done) moved.current = { done, at: Date.now() };
  return Date.now() - moved.current.at;
}

function Strip({ job, waiting, onView, onCancel, onPause, onAbort, onDismiss }: StripProps): JSX.Element {
  const { detail, slow: isSlow, percent, known: isKnown } = stripDetail(job, useIdleMs(job.done));
  const isLive = job.running && !job.queued;
  const isFilled = isKnown || !job.running;
  return (
    <div class={"jstrip" + (job.problem ? " bad" : job.paused ? " held" : isSlow ? " slow" : "")} role="status">
      <div class="jstrip-bar" role="progressbar" aria-label={job.label}
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={isKnown ? percent : undefined}>
        <span class={"jstrip-fill" + (isFilled ? "" : " indeterminate")}
          style={isFilled ? `width: ${job.running ? percent : 100}%` : undefined}></span>
      </div>
      <div class="jstrip-row">
        <span class="jdot"></span>
        <span class="jstrip-title">{job.problem || (job.paused ? `${job.label} · ${t("paused")}` : job.label)}</span>
        <span class="jstrip-detail">{job.queued ? t("waiting for the one before") : detail}</span>
        {waiting > 0 && isLive && <span class="jstrip-detail">{t("+ {n} waiting", { n: waiting })}</span>}
        <span class="grow"></span>
        {isLive && <span class="mono">{clock(job.elapsed_ms)}</span>}
        <StripButtons job={job} isLive={isLive} onCancel={onCancel} onView={onView} onPause={onPause}
          onAbort={onAbort} onDismiss={onDismiss} />
      </div>
    </div>
  );
}

type StripButtonsProps = Omit<StripProps, "waiting"> & { isLive: boolean };

// A strip's controls: pause or resume and stop now while it renders, cancel while it waits,
// view its stage, dismiss once it has ended.
function StripButtons({ job, isLive, onView, onCancel, onPause, onAbort, onDismiss }: StripButtonsProps): JSX.Element {
  return (
    <>
      {isLive && onPause && <button type="button" class="icon-btn" title={job.paused ? "resume" : "pause after this image"}
        aria-label={job.paused ? "resume rendering" : "pause rendering"} onClick={onPause}>
        {job.paused ? <IconPlay size="sm" /> : <IconPause size="sm" />}</button>}
      {isLive && onAbort && <button type="button" class="icon-btn danger" title={t("stop now")} aria-label={t("stop rendering now")}
        disabled={job.cancelling} onClick={onAbort}><IconStop size="sm" /></button>}
      {job.queued && <button class="btn tonal small" onClick={onCancel}>{t("cancel")}</button>}
      {onView && <button class="btn text small" onClick={onView}>{t("view")}</button>}
      {!job.running && <button class="btn tonal small" onClick={onDismiss}>{t("dismiss")}</button>}
    </>
  );
}
