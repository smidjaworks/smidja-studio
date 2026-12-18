// The jobs bar's rows for the dialogs that outlive their window (state/dialog_sessions.ts): a
// session's renders as one row, and a session's task (dialog_tasks.ts) as one. Each has the one
// button that opens its dialog again where it had got.

import { percentOf } from "../../lib/format.js";
import { t } from "../../lib/i18n.js";
import type { Toaster } from "../../ui/banner.js";
import { changeSession, reopenDialog, wordsOf } from "../../state/dialog_sessions.js";
import type { DialogSession } from "../../state/dialog_sessions.js";
import { dropTask, markTask } from "../../state/dialog_tasks.js";
import { outcomeOf, outcomeText } from "../../state/dialog_watch.js";
import type { DialogStrip, TaskStrip } from "../../state/dialog_watch.js";
import type { JobState } from "../../state/progress_context.js";
import { isCutOff } from "../../state/progress_model.js";
import { placeText, renderButtons, resumeLine, reviewButton, rowOf } from "./rows.js";
import type { JobRow, Leave, RowButton, RunReview } from "./rows.js";

// What a session's dialog says waits in it ("pick the clips…").
const reopenWords = (session: DialogSession): string => wordsOf(session)?.reopen(session) || t("open");

// The button that opens the session's dialog again; the one to press once its work is done.
function opener(session: DialogSession, label: string, isDone: boolean, leave: Leave): RowButton {
  return { label, look: isDone ? "tonal" : "text", isOpener: true, onClick: () => { leave(); reopenDialog(session.id); } };
}

// A session's renders: running while one renders, waiting while all wait their turn (held, with
// the line's resume, when a restart cut one off), and, all ended, waiting for the person until
// the dialog's work is finished or the row dismissed: ready, or how it fell short (in red when a
// render did not run). A dialog whose renders wait in assets offers their review first.
function dialogRow(strip: DialogStrip, state: JobState, leave: Leave, review: RunReview): JobRow {
  const { session, job, current, mine } = strip;
  const key = job.id;
  if (!job.running) {
    const went = outcomeOf(session);
    // What waits in assets is reviewed there (TODO canvas 2026-11-16, R); the dialog steps down.
    const reviewIt = wordsOf(session)?.isReviewed ? reviewButton(jobsOf(session), review) : [];
    return rowOf({
      key, group: "you", tone: went.failed ? "bad" : "ready", kind: "render", title: job.label, line: outcomeText(went),
      buttons: [...reviewIt, opener(session, reopenWords(session), !reviewIt.length, leave),
        { label: t("dismiss"), onClick: () => changeSession(session.id, { dismissed: true }) }],
    });
  }
  const open = opener(session, reopenWords(session), false, leave);
  const count = `${job.done} / ${job.total}`;
  if (!current) {
    const takeOff = (): void => { for (const one of mine) if (one.running) state.cancel(one.id); };
    const held = strip.isCutOff;
    return rowOf({
      key, group: "waiting", tone: held ? "held" : "waiting", kind: "render", title: job.label, line: [t("render line"), count, placeText(0, held)].join(" · "),
      buttons: [open, ...(held ? [resumeLine(state.renders)] : []),
        { label: t("take it off"), title: held ? t("off the line; what it had made stays") : t("off the line; nothing of it is made"), onClick: takeOff }],
    });
  }
  return rowOf({
    key, group: "running", tone: current.paused ? "held" : "running", kind: "render", title: job.label,
    line: [t("render line"), count, current.label].filter(Boolean).join(" · "),
    clockMs: current.elapsed_ms, bar: percentOf(job.done, job.total), buttons: [open, ...renderButtons(current, state.renders)],
  });
}

export function dialogRows(strips: DialogStrip[], state: JobState, leave: Leave, review: RunReview): JobRow[] {
  return strips.map((strip) => dialogRow(strip, state, leave, review));
}

// The render jobs a session asked for: what its review is of.
export const jobsOf = (session: DialogSession): string[] =>
  Object.values(session.runs).map((run) => run.id || "").filter(Boolean);

// A task whose work waits its turn on the render line (a describe, a split): its place, and
// taking it off, which ends the task as its stop does.
function waitingTask(strip: TaskStrip, stop: () => void, leave: Leave): JobRow {
  const { session, job } = strip;
  return rowOf({
    key: job.id, group: "waiting", tone: isCutOff(job) ? "held" : "waiting", kind: "render", title: job.label,
    line: [t("render line"), placeText(job.place, isCutOff(job))].join(" · "),
    buttons: [opener(session, t("open"), false, leave), { label: t("take it off"), title: t("off the line; nothing of it is made"), onClick: stop }],
  });
}

// A task while it runs: open its dialog, hide it (out of the pill's count; it stays here) or stop it.
function runningTask(strip: TaskStrip, showBanner: Toaster, leave: Leave): JobRow {
  const { session, task, job } = strip;
  const stop = (): void => {
    dropTask(session.id);
    showBanner.info(t("{what}: stopped", { what: job.label }), { key: "dialog:" + session.id });
  };
  if (job.queued) return waitingTask(strip, stop, leave);
  const hide: RowButton[] = task.hidden ? []
    : [{ label: t("hide"), title: t("out of the pill's count; it goes on and says when it is ready"), onClick: () => markTask(session.id, { hidden: true }) }];
  return rowOf({
    key: job.id, group: "running", tone: "running", title: job.label, line: task.label, job, isCounted: !task.hidden,
    clockMs: job.elapsed_ms, bar: job.total ? percentOf(job.done, job.total) : "moving",
    buttons: [opener(session, t("open"), false, leave), ...hide, { label: t("stop"), title: t("give it up; nothing of it is kept"), onClick: stop }],
  });
}

// A session's task: running; or ended, waiting for the person until its dialog is opened or the
// row dismissed (failed, in red).
function taskRow(strip: TaskStrip, showBanner: Toaster, leave: Leave): JobRow {
  const { session, task, job } = strip;
  if (task.running) return runningTask(strip, showBanner, leave);
  return rowOf({
    key: job.id, group: "you", tone: task.problem ? "bad" : "ready", title: job.problem || job.label, line: task.problem ? "" : t("ready"),
    buttons: [opener(session, reopenWords(session), true, leave), { label: t("dismiss"), onClick: () => markTask(session.id, { seen: true }) }],
  });
}

export function taskRows(strips: TaskStrip[], showBanner: Toaster, leave: Leave): JobRow[] {
  return strips.map((strip) => taskRow(strip, showBanner, leave));
}
