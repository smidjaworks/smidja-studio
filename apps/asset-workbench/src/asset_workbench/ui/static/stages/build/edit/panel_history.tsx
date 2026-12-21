// The panel's history tab: the steps of the active frame or of the whole set. Undo and redo are the
// options bar's.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { Loading } from "../../../ui/empty.js";
import { Body, clock } from "./panel_parts.js";
import type { SetStep, StepTarget } from "./set_steps.js";
import type { Frame } from "./model/types.js";
import { t } from "../../../lib/i18n.js";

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
};

// The steps of the active frame, or of every frame held and the set's layers; the one at the cursor
// is lit, those past it faded as undone. Clicking one jumps its frame there.
export function HistoryTab({ frame, steps, onJump, onJumpAt }: HistoryTabProps): JSX.Element {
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
    </Body>
  );
}
