// The bar pinned under the generate step: what pressing render will cost, and the
// one thing standing in the way when it cannot be pressed. Counts use the pipeline's
// own word -- images, clips or tracks (`unit`, pipeline_kind.tsx UNITS) -- so a video pipeline's
// button says "render 8 clips".

import type { JSX } from "preact";
import { IconAlert, IconArrowUp, IconCheck } from "../ui/icons.js";
import { ComfyNotice } from "../shared/comfy_status.js";
import { RenderHostSelect } from "../shared/host_select.js";
import type { RenderHost } from "../shared/render_host.js";
import { healthOf, useComfyDown } from "../state/comfy.js";
import { durationText } from "../lib/format.js";
import { t, tn } from "../lib/i18n.js";
import { UNITS } from "../shared/pipeline_kind.js";
import type { Unit } from "../shared/pipeline_kind.js";

const IMAGES: Unit = UNITS.image;

type CostLine = { line: string; note: string; total: number };

// The sum the bar shows, and a time guess from how long earlier renders took.
export function costLine(prompts: number, per: number, seconds: number | null | undefined, unit: Unit = IMAGES): CostLine {
  const total = prompts * per;
  const line = `${tn(prompts, "{n} prompt", "{n} prompts")} × ${unit.count(per)} = ${tn(total, "{n} render", "{n} renders")}`;
  if (!seconds || !total) return { line, note: "", total };
  const guess = total * seconds;
  return { line, note: t("about {span}, from {seconds} s each so far", { span: durationText(guess), seconds: Math.round(seconds) }), total };
}

type RenderStateProps = { blocker: string | null; isRendering: boolean; waiting: number; onBlocker: (() => void) | null };

// The pill before the button: what is in the way, ready, or rendering (and how many wait).
function RenderState({ blocker, isRendering, waiting, onBlocker }: RenderStateProps): JSX.Element | null {
  if (isRendering) {
    if (blocker) return null;
    return <span class="render-state ready"><IconCheck size="lg" />
      {waiting ? t("rendering, {n} waiting", { n: waiting }) : t("rendering")}</span>;
  }
  if (!blocker) return <span class="render-state ready"><IconCheck size="lg" /> {t("ready")}</span>;
  return onBlocker
    ? <button type="button" class="render-state blocked render-blocker" title={t("show what is in the way")}
        onClick={onBlocker}><IconAlert size="md" /> {blocker} <IconArrowUp size="sm" /></button>
    : <span class="render-state blocked render-blocker"><IconAlert size="md" /> {blocker}</span>;
}

// The way round a host that does not answer: the first other one that does.
function elsewhereOf({ home, at, others }: RenderHost, choose: (id: string) => void) {
  const answering = [home, ...others].find((host) => host && host.id !== at?.id && healthOf(host).ok);
  return answering ? { label: t("render on {name}", { name: answering.name }), onClick: () => choose(answering.id) } : null;
}

type RenderBarProps = {
  // Where they go: said, and switched, while more than one ComfyUI is saved.
  to: RenderHost;
  prompts: number;
  per: number;
  seconds: number | null | undefined;
  blocker: string | null;
  rendering: boolean;
  waiting?: number;
  unit?: Unit;
  each?: string;
  onRender: () => void;
  onBlocker?: (() => void) | null;
};

// While a render runs the button stays live: another press waits its turn. While ComfyUI does
// not answer, its notice sits on top of the bar (the one place that says it, with its settings and
// check again), the bar has no state pill and the button is off until it answers again.
// The host it renders on stands before the button, this tab's own choice; the notice then offers
// another that answers.
// `each` says how long one clip is, for a video pipeline whose graph says so.
// The blocker is a warn pill; with `onBlocker` it is a button (↑) that takes the person to what
// is in the way (the slot a render waits on).
export function RenderBar({ to, prompts, per, seconds, blocker, rendering, waiting = 0, unit = IMAGES, each = "", onRender, onBlocker = null }: RenderBarProps): JSX.Element {
  const { line, note, total } = costLine(prompts, per, seconds, unit);
  const target = { host: to.at?.id };
  const comfyDown = useComfyDown(target);
  return <div class="render-bar" role="region" aria-label={t("render")}>
    <ComfyNotice {...target} elsewhere={elsewhereOf(to, to.choose)} />
    <div class="render-cost">
      <span class="render-line">{line}{each ? ` · ${each}` : ""}</span>
      {note && <span class="hint">{note}</span>}
    </div>
    <span class="grow"></span>
    {!comfyDown && <RenderState blocker={blocker} isRendering={rendering} waiting={waiting} onBlocker={onBlocker} />}
    <RenderHostSelect to={to} />
    <button type="button" class="btn filled" disabled={!!blocker || comfyDown} onClick={onRender}>
      {rendering ? t("queue {what}", { what: unit.count(total) }) : t("render {what}", { what: unit.count(total) })}</button>
  </div>;
}
