// The activity rail's rows (activity.tsx): the job running now, a render's thumbnails, and one
// event's card, drawn by its shape (shapes.ts).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { agoText, timeText } from "../../lib/format.js";
import { clock } from "../../state/progress.js";
import type { TrackedJob } from "../../state/progress.js";
import { ProgressBar } from "../../shared/jobpanel.js";
import { IconArrowRight, IconChevronDown, IconStop } from "../../ui/icons.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { Facts } from "../../ui/facts.js";
import { shapeOf } from "./shapes.js";
import type { ActivityEvent, Shape } from "./shapes.js";
import { t, tx } from "../../lib/i18n.js";

const THUMBS = 4;

// A relative "how long ago", kept short the way the stepper keeps its labels.
const ago = (iso: string): string => agoText(iso, { short: true });

// The job running now, as state/progress.tsx tracks it: what the live card shows of it.
export type LiveJob = Pick<TrackedJob, "label" | "done" | "total" | "elapsed_ms" | "cancelling" | "items">;
// A rendered event's fields the row reads past its shape.
type RenderedFields = { image_ids?: string[] | null; workflow?: string | null; seed?: number | null; count?: number | null };

type LiveCardProps = { job: LiveJob; onCancel: () => void };

export function LiveCard({ job, onCancel }: LiveCardProps): JSX.Element {
  const total = job.total ?? 0;
  const isKnown = job.total != null && total > 0;
  const current = job.items.find((item) => item.status === "running" || item.status === "writing");
  return (
    <div class="rl-live" role="status">
      <div class="rl-live-row">
        <span class="jdot"></span>
        <span class="rl-live-title">
          {job.label}{isKnown && <> {tx("{done} of {total}", { done: <span class="mono">{Math.min(job.done + 1, total)}</span>, total: <span class="mono">{total}</span> })}</>}
        </span>
        <span class="grow"></span>
        <span class="mono rl-live-time">{clock(job.elapsed_ms)}</span>
        <button class="rl-stop" title={t("stop")} aria-label={t("stop {what}", { what: job.label })}
          disabled={job.cancelling} onClick={onCancel}>
          <IconStop size="xs" filled />
        </button>
      </div>
      <ProgressBar job={job} />
      {current && (current.label || current.prompt) &&
        <div class="rl-live-item mono">{current.label || current.prompt}</div>}
    </div>
  );
}

function Thumbs({ ids }: { ids: string[] | null | undefined }): JSX.Element | null {
  const [isBroken, setBroken] = useState(false);
  if (isBroken || !ids || ids.length === 0) return null;
  const more = ids.length - THUMBS;
  return (
    <div class="rl-thumbs">
      {ids.slice(0, THUMBS).map((id) => <Thumb key={id} className="rl-thumb" item={renderRef(id)} w={96}
        onError={() => setBroken(true)} />)}
      {more > 0 && <span class="rl-thumb more mono">+{more}</span>}
    </div>
  );
}

function RowFoot({ shape, onOpen }: { shape: Shape; onOpen: () => void }): JSX.Element | null {
  if (!(shape.chips.length > 0 || shape.open)) return null;
  return (
    <div class="rl-foot">
      {shape.chips.map((chip) => <span class="rl-chip mono" key={chip}>{chip}</span>)}
      <span class="grow"></span>
      {shape.open && <button class="rl-open" onClick={onOpen}>
        {shape.open} <IconArrowRight size="xs" /></button>}
    </div>
  );
}

type EventRowProps = {
  event: ActivityEvent;
  isLast: boolean;
  isExpanded: boolean;
  onToggle: () => void;
  onActivate: (event: ActivityEvent, shape: Shape) => void;
};

export function EventRow({ event, isLast, isExpanded, onToggle, onActivate }: EventRowProps): JSX.Element {
  const shape = shapeOf(event);
  const Icon = shape.icon;
  const isRender = event.kind === "rendered";
  const rendered = event as RenderedFields; // read only on a rendered event, which has these
  const at = event.at as string; // every event carries when it happened
  return (
    <div class={"rl" + (isLast ? " last" : "")}>
      <span class={"rl-node" + (shape.tint ? " " + shape.tint : "")}><Icon size="sm" /></span>
      <div class={"rl-card" + (isExpanded ? " open" : "")}>
        <div class="rl-top">
          <button class="rl-main" disabled={!shape.stage}
            title={shape.stage ? t("jump to {stage}", { stage: shape.stage }) : ""} onClick={() => onActivate(event, shape)}>
            <span class="rl-label">{shape.label}</span>
          </button>
          <span class="rl-time mono" title={at}>{ago(at)}</span>
          {isRender && <button class={"rl-chev" + (isExpanded ? " open" : "")}
            aria-expanded={isExpanded} aria-label={isExpanded ? t("hide details") : t("show details")}
            onClick={onToggle}><IconChevronDown size="sm" /></button>}
        </div>
        {isRender && <Thumbs ids={rendered.image_ids} />}
        {shape.quote && <div class="rl-quote mono">{shape.quote}</div>}
        {isExpanded && <Facts className="rl-kv" items={[
          [t("workflow"), rendered.workflow || null, { mono: true, wide: true }],
          [t("seed"), rendered.seed, { mono: true }],
          [t("images"), rendered.count, { mono: true }],
          [t("finished"), timeText(at), { mono: true }],
        ]} />}
        <RowFoot shape={shape} onOpen={() => onActivate(event, shape)} />
      </div>
    </div>
  );
}
