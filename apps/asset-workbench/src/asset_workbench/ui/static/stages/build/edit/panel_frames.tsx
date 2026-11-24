// The panel's frames and history tabs: the set at a glance (how many frames are cleaned and
// checked, a tile per frame to check, the ways to check many at once), and the steps of the active
// frame or of the whole set.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { IconCheck } from "../../../ui/icons.js";
import { Loading } from "../../../ui/empty.js";
import { Body, clock } from "./panel_parts.js";
import type { FrameEntry } from "./live.js";
import type { SetStep, StepTarget } from "./set_steps.js";
import type { Frame } from "./model/types.js";
import { t } from "../../../lib/i18n.js";
import { firstKeyOf } from "../../../lib/keymap.js";

type FrameCellProps = { index: number; isOn: boolean; isClean: boolean; isCurrent: boolean; thumb: string; onToggle: (index: number) => void };

function FrameCell({ index, isOn, isClean, isCurrent, thumb, onToggle }: FrameCellProps): JSX.Element {
  return (
    <button type="button" class={"frames-cell" + (isOn ? " checked" : "") + (isCurrent ? " current" : "")}
      aria-pressed={isOn} title={isOn ? t("uncheck frame {n}", { n: index + 1 }) : t("check frame {n}", { n: index + 1 })} onClick={() => onToggle(index)}>
      <span class="frames-thumb"><img src={thumb} alt="" draggable={false} loading="lazy" />
        <span class={"frames-check" + (isOn ? " on" : "")} aria-hidden="true">{isOn && <IconCheck size="xs" />}</span>
      </span>
      <span class="frames-meta"><span class="frames-num">{String(index + 1).padStart(3, "0")}</span>
        <span class={isClean ? "frames-clean" : "frames-raw"}>{isClean ? t("cleaned") : t("raw")}</span></span>
    </button>
  );
}

export type FramesTabProps = {
  frames: FrameEntry[]; cleaned: Set<number>; checked: Set<number>; active: number; thumbOf: (index: number) => string;
  onToggle: (index: number) => void; onCheckAll: () => void; onCheckNone: () => void; onCheckUncleaned: () => void; onResetChecked: () => void;
};

// The set at a glance: how many frames are cleaned and checked, a tile per frame to check, and the
// ways to check many at once. The filmstrip stays the way to move between frames.
export function FramesTab({ frames, cleaned, checked, active, thumbOf, onToggle, onCheckAll, onCheckNone, onCheckUncleaned, onResetChecked }: FramesTabProps): JSX.Element {
  return (
    <Body className="frames-tab">
      <div class="tab-count">
        <b class="tab-big">{cleaned.size} / {frames.length}</b>
        <span class="panel-hint">{t("cleaned · {n} checked", { n: checked.size })}</span>
      </div>
      <div class="frames-grid" role="group" aria-label={t("frames")}>
        {frames.map((f) => <FrameCell key={f.index} index={f.index} isOn={checked.has(f.index)} isClean={cleaned.has(f.index)}
          isCurrent={f.index === active} thumb={thumbOf(f.index)} onToggle={onToggle} />)}
      </div>
      <div class="pair">
        <button type="button" class="btn tonal small" title={t("check every frame (ctrl+A)")} disabled={checked.size === frames.length}
          onClick={onCheckAll}>{t("check all")} <kbd class="sel-key">{firstKeyOf("edit", "checkAll")}</kbd></button>
        <button type="button" class="btn tonal small" disabled={checked.size === 0} onClick={onCheckNone}>{t("check none")}</button>
      </div>
      <div class="pair">
        <button type="button" class="btn tonal small" title={t("check the frames with no key and no hand work")}
          disabled={cleaned.size === frames.length} onClick={onCheckUncleaned}>{t("check uncleaned")}</button>
        <button type="button" class="btn tonal small" title={t("take the hand work and the key off every checked frame (undoable, frame by frame)")}
          disabled={checked.size === 0} onClick={onResetChecked}>{t("reset checked")}</button>
      </div>
      <p class="panel-hint tab-foot">{t("cleaned: the frame has a key or hand work · the filmstrip below moves between frames")}</p>
    </Body>
  );
}

type StepItemProps = { n: number; label: string; at: number | null; className: string; onClick: (() => void) | null; title?: string };

function StepItem({ n, label, at, className, onClick, title }: StepItemProps): JSX.Element {
  return (
    <button type="button" class={"history-item" + className} disabled={!onClick} title={title} onClick={onClick || undefined}>
      <span class="history-n">{n}</span><span class="history-label">{label}</span><span class="history-at">{clock(at)}</span>
    </button>
  );
}

type FrameStepsProps = { frame: Frame | null; onJump: (cursor: number) => void };

function FrameSteps({ frame, onJump }: FrameStepsProps): JSX.Element {
  if (!frame) return <Loading inline>{t("reading the steps…")}</Loading>;
  return (
    <>
      {frame.ops.map((op, i) => <StepItem key={i} n={i + 1} label={op.label} at={op.at}
        className={(i === frame.cursor - 1 ? " on" : "") + (i >= frame.cursor ? " undone" : "")} onClick={() => onJump(i + 1)} />)}
    </>
  );
}

export type HistoryTabProps = {
  frame: Frame | null; steps: SetStep[]; onJump: (cursor: number) => void; onJumpAt: (targets: StepTarget[]) => void;
  onUndo: () => void; onRedo: () => void; canUndo: boolean; canRedo: boolean;
};

// The steps of the active frame, or of every frame held and the set's layers; the one at the cursor
// is lit, those past it faded as undone. Clicking one jumps its frame there.
export function HistoryTab({ frame, steps, onJump, onJumpAt, onUndo, onRedo, canUndo, canRedo }: HistoryTabProps): JSX.Element {
  const [scope, setScope] = useState("frame");
  const isSet = scope === "set";
  return (
    <Body className="history-tab" scope={{ label: t("history of"), value: scope, options: [["frame", t("this frame")], ["set", t("the set")]], onChange: setScope }}>
      <div class="history">
        {!isSet && <FrameSteps frame={frame} onJump={onJump} />}
        {isSet && steps.map((s, i) => {
          const targets = s.targets;
          return <StepItem key={s.key} n={i + 1} label={s.label} at={s.at} className={(s.on ? " on" : "") + (s.undone ? " undone" : "")}
            onClick={targets ? () => onJumpAt(targets) : null} title={targets ? undefined : t("a change to the set's layers: undo and redo take it back")} />;
        })}
      </div>
      <p class="panel-hint">{isSet ? t("every frame held and the set's layers, oldest first; a click jumps that frame") : t("click a step to go back to it; the steps after it fade until you draw again")}</p>
      <div class="pair tab-foot">
        <button type="button" class="btn tonal small" disabled={!canUndo} title={t("undo (ctrl+z)")} onClick={onUndo}>{t("undo")} <kbd class="sel-key">{firstKeyOf("edit", "undo")}</kbd></button>
        <button type="button" class="btn tonal small" disabled={!canRedo} title={t("redo (ctrl+shift+z)")} onClick={onRedo}>{t("redo")} <kbd class="sel-key">{firstKeyOf("edit", "redo")}</kbd></button>
      </div>
    </Body>
  );
}
