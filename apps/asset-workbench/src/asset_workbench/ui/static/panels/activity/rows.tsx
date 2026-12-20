// The history rail's rows (activity.tsx): a render's thumbnails, and one
// event's card, drawn by its shape (shapes.ts).

import type { JSX } from "preact";
import { useState } from "../../vendor/hooks.module.js";
import { agoText, timeText } from "../../lib/format.js";
import { IconChevronDown } from "../../ui/icons.js";
import { Thumb, renderRef } from "../../shared/thumb.js";
import { Facts } from "../../ui/facts.js";
import { shapeOf } from "./shapes.js";
import type { ActivityEvent, Shape } from "./shapes.js";
import { t } from "../../lib/i18n.js";
import { IconButton } from "../../ui/icon_button.js";
import { classes } from "../../lib/format.js";

const THUMBS = 4;

// A relative "how long ago", kept short the way the stepper keeps its labels.
const ago = (iso: string): string => agoText(iso, { short: true });

// A rendered event's fields the row reads past its shape.
type RenderedFields = { image_ids?: string[] | null; workflow?: string | null; seed?: number | null; count?: number | null };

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
    <div class="rl-foot row gap-6">
      {shape.chips.map((chip) => <span class="rl-chip mono" key={chip}>{chip}</span>)}
      <span class="grow"></span>
      {shape.open && <button class="rl-open" onClick={onOpen}>
        {shape.open}</button>}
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
          {isRender && <IconButton icon={IconChevronDown} size="sm" look={classes("rl-chev", isExpanded && "open")}
            aria-expanded={isExpanded} label={isExpanded ? t("hide details") : t("show details")} onClick={onToggle} />}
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
