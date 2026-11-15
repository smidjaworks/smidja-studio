// The title bar's pill: the jobs whose stage is not on screen, the first one's progress as a
// ring, a click opens the list of strips. It is a part of the bar's row, so it takes its own
// room beside activity and the log and covers nothing. Red while a job waits to be looked at.
// What the pill and a strip say is progress_model.ts's.
//
// A dialog whose renders outlive it (state/dialog_sessions.ts) has one strip for all of them, with
// one text button that opens the dialog again where it had got ("pick the clips…"); it stays,
// ended, until it is dismissed or the dialog's work is finished.

import { useContext, useEffect, useRef, useState } from "../vendor/hooks.module.js";
import type { JSX } from "preact";
import { IconPause, IconPlay, IconRing, IconStop } from "../ui/icons.js";
import { useKeys } from "../lib/keys.js";
import { useClickAway } from "../lib/hooks.js";
import { JobContext } from "./progress_context.js";
import { clock, pillOf, stripDetail } from "./progress_model.js";
import type { TrackedJob } from "./progress_model.js";
import { t } from "../lib/i18n.js";
import { changeSession, reopenDialog, useDialogSessions, wordsOf } from "./dialog_sessions.js";
import { dialogStrips, taskStrips } from "./dialog_watch.js";
import type { DialogStrip, TaskStrip } from "./dialog_watch.js";
import { dropTask, markTask } from "./dialog_tasks.js";
import { useBanner } from "../ui/banner.js";

// The pill's popover: open or not, closed by a click away, Escape, or the last strip going.
function usePillPopover(stripCount: number) {
  const [isOpen, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement | null>(null);
  useClickAway(box, () => setOpen(false), isOpen);
  useKeys((_event, key) => (key === "escape" ? (setOpen(false), true) : false), { active: isOpen, typing: "escape" });
  useEffect(() => { if (stripCount === 0) setOpen(false); }, [stripCount]);
  return { isOpen, setOpen, box };
}

// A dialog session's strip: its renders as one job, the button that opens the dialog again.
function DialogStripRow({ strip, onReopen }: { strip: DialogStrip; onReopen: () => void }): JSX.Element {
  const { cancel, renders } = useContext(JobContext);
  const { session, job, current, mine } = strip;
  return <Strip job={job} waiting={0} onView={null}
    note={job.running ? (current ? current.label : "") : t("ready")}
    action={{ label: wordsOf(session)?.reopen(session) || t("open"), onClick: onReopen }}
    onCancel={() => { for (const one of mine) if (one.running) cancel(one.id); }}
    onPause={current ? (current.paused ? renders.resume : renders.pause) : null}
    onAbort={current ? () => renders.abort(current.id) : null}
    onDismiss={() => changeSession(session.id, { dismissed: true })} />;
}

// A session's task (dialog_tasks.ts): running, it can be hidden, stopped or its dialog opened;
// ended, the button opens what it made, and dismiss lets it go. Stopped, its request is given up
// (the server stops with it) and a toast says so.
function TaskStripRow({ strip, onReopen }: { strip: TaskStrip; onReopen: () => void }): JSX.Element {
  const showBanner = useBanner();
  const { session, task, job } = strip;
  const stop = (): void => {
    dropTask(session.id);
    showBanner.info(t("{what}: stopped", { what: job.label }), { key: "dialog:" + session.id });
  };
  return <Strip job={job} waiting={0} onView={null} note={task.running ? task.label : task.problem ? "" : t("ready")}
    action={{ label: task.running ? t("open") : wordsOf(session)?.reopen(session) || t("open"), onClick: onReopen }}
    onCancel={stop} onPause={null} onAbort={null} onStop={task.running ? stop : null}
    onHide={task.running ? () => markTask(session.id, { hidden: true }) : null}
    onDismiss={() => markTask(session.id, { seen: true })} />;
}

export function JobsPill(): JSX.Element | null {
  const { strips: every, jobs, waiting, view, cancel, dismiss, renders } = useContext(JobContext);
  const { sessions, opened } = useDialogSessions();
  const dialogs = dialogStrips(sessions, jobs);
  const tasks = taskStrips(opened, jobs);
  const strips = every.filter((job) => !dialogs.owned.has(job.id) && !tasks.owned.has(job.id));
  const all = [...strips, ...dialogs.strips.map((strip) => strip.job), ...tasks.strips.map((strip) => strip.job)];
  const { isOpen, setOpen, box } = usePillPopover(all.length);
  if (all.length === 0) return null;

  const { first, text, isKnown, isBad, percent, more } = pillOf(all);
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
        {dialogs.strips.map((strip) => <DialogStripRow key={strip.job.id} strip={strip}
          onReopen={() => { setOpen(false); reopenDialog(strip.session.id); }} />)}
        {tasks.strips.map((strip) => <TaskStripRow key={strip.job.id} strip={strip}
          onReopen={() => { setOpen(false); reopenDialog(strip.session.id); }} />)}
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
  // A task's strip while it runs: out of the pill, the work goes on and still says when it ends.
  onHide?: (() => void) | null;
  // A task's strip while it runs: the work is given up.
  onStop?: (() => void) | null;
  // A dialog's strip: what it is on now, and the one text button that opens the dialog again.
  note?: string;
  action?: { label: string; onClick: () => void } | null;
};

// How long the job's count has stood still, measured across draws.
function useIdleMs(done: number): number {
  const moved = useRef({ done, at: Date.now() });
  if (moved.current.done !== done) moved.current = { done, at: Date.now() };
  return Date.now() - moved.current.at;
}

function Strip({ job, waiting, onView, onCancel, onPause, onAbort, onDismiss, onHide = null, onStop = null, note = "", action = null }: StripProps): JSX.Element {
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
        {note && <span class="jstrip-detail">{note}</span>}
        <span class="grow"></span>
        {isLive && <span class="mono">{clock(job.elapsed_ms)}</span>}
        {action && <button type="button" class="btn text small jstrip-open" onClick={action.onClick}>{action.label}</button>}
        <StripButtons job={job} isLive={isLive} onCancel={onCancel} onView={onView} onPause={onPause}
          onAbort={onAbort} onDismiss={onDismiss} onHide={onHide} onStop={onStop} />
      </div>
    </div>
  );
}

type StripButtonsProps = Omit<StripProps, "waiting" | "note" | "action"> & { isLive: boolean };

// A strip's controls: pause or resume and stop now while it renders, cancel while it waits,
// view its stage, dismiss once it has ended.
function StripButtons({ job, isLive, onView, onCancel, onPause, onAbort, onDismiss, onHide = null, onStop = null }: StripButtonsProps): JSX.Element {
  return (
    <>
      {isLive && onPause && <button type="button" class="icon-btn" title={job.paused ? "resume" : "pause after this image"}
        aria-label={job.paused ? "resume rendering" : "pause rendering"} onClick={onPause}>
        {job.paused ? <IconPlay size="sm" /> : <IconPause size="sm" />}</button>}
      {isLive && onAbort && <button type="button" class="icon-btn danger" title={t("stop now")} aria-label={t("stop rendering now")}
        disabled={job.cancelling} onClick={onAbort}><IconStop size="sm" /></button>}
      {job.queued && <button class="btn tonal small" onClick={onCancel}>{t("cancel")}</button>}
      {onView && <button class="btn text small" onClick={onView}>{t("view")}</button>}
      {job.running && onHide && <button class="btn text small" title={t("out of this list; it goes on and says when it is ready")} onClick={onHide}>{t("hide")}</button>}
      {job.running && onStop && <button class="btn tonal small" title={t("give it up; nothing of it is kept")} onClick={onStop}>{t("stop")}</button>}
      {!job.running && <button class="btn tonal small" onClick={onDismiss}>{t("dismiss")}</button>}
    </>
  );
}
