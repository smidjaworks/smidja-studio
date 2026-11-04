// One animation of the sheet being made or changed: its name, its timing, the player, what plays,
// the sheet strip, the run chosen, the loop's seam, and its preview file. The state is useDraft's
// (animate_draft.ts), the runs useRuns' (animate_runs.ts); this draws them from the rows in
// animate_parts.tsx and the strip in animate_strip.tsx.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { useKeymap } from "../../../lib/keymap.js";
import { PlayedSequence } from "./animate_seq.js";
import { SheetStrip } from "./animate_strip.js";
import { SeamCard } from "./animate_seam.js";
import { RunRow } from "./animate_run_row.js";
import { useRunMenu } from "./animate_run_menu.js";
import { PreviewFile } from "./animate_file.js";
import { AnimHead, AnimPlayer, StripMode, StripOrderHint, TimingKnobs } from "./animate_parts.js";
import { useDraft, useFrameEdits } from "./animate_draft.js";
import { useEditorActions } from "./animate_actions.js";
import { runsText } from "./animate_model.js";
import type { AnimRow, Draft, Plan, SheetAnimation, SheetState } from "./animate_model.js";

type AnimationEditorProps = {
  sheet: SheetState;
  item: AnimRow | null;
  start: Draft | null;
  names: string[];
  onStored: (animations: SheetAnimation[], name: string) => void;
  onDraft: (draft: Draft) => void;
  onRemoved: (animations: SheetAnimation[]) => void;
};

// What plays, said in the head: the parts of one kept in parts, else its time and its loop.
function planSummary(plan: Plan | null, loop: number | string): string {
  if (!plan) return "";
  if (plan.parts) return `${plan.played} played · start ${plan.parts.start} · loop ${plan.parts.loop} · end ${plan.parts.end}`;
  const loops = Number(loop) === 0 ? "loops forever" : `plays ${loop}×`;
  return `${plan.played} played · ${plan.total_ms} ms · ${loops}`;
}

// `item` is the saved animation (null for a new one); `start` what to open with (a draft left
// unsaved, or a copy).
export function AnimationEditor({ sheet, item, start, names, onStored, onDraft, onRemoved }: AnimationEditorProps): JSX.Element {
  const v = sheet.revision;
  const d = useDraft(sheet, item, start, onDraft);
  const { knobs, plan, play, runs: r, base } = d;
  const { player, order } = play;
  const frames = useFrameEdits(d);
  const actions = useEditorActions(d, { onStored, onRemoved });
  const turned = knobs.reverse || knobs.boomerang;
  const runMenu = useRunMenu({ r, turned, pause: () => player.setPlaying(false), takeOut: frames.takeOut });
  // What a click on the strip means (sheet canvas, R2): frames in or out, or picking runs.
  const [mode, setModeState] = useState("frames");
  const setMode = (to: string) => { setModeState(to); r.setPicking(null); };
  // Escape lets go of the frames picked, then of the run chosen; space plays and pauses.
  useKeymap("animate", {
    letGo: r.letGo,
    play: (event: KeyboardEvent) => (order.length > 1 ? (event.preventDefault(), player.setPlaying((p) => !p), true) : false),
  });

  const seam = plan && plan.seam && plan.seam.jumps ? plan.seam : null;
  const seamKey = seam ? `${seam.from}-${seam.to}-${seam.difference}` : null;
  const showSeam = seam && seamKey !== null && !d.fine.has(seamKey) ? seam : null;
  const trimmed = d.name.trim();
  const taken = !!trimmed && trimmed !== (item && item.name) && names.includes(trimmed);
  const reorder = mode === "frames" && frames.unique ? frames.reorder : null;
  return (
    <div class="anim-edit">
      <AnimHead name={d.name} onName={(name) => { d.setName(name); d.changed(); }} summary={planSummary(plan, knobs.loop)}
        dirty={d.dirty} taken={taken} canSave={!!plan && !!trimmed && !taken} onSave={actions.store} />
      <TimingKnobs knobs={knobs} set={d.set} runs={r.draft ?? runsText(r.runs)} onRuns={r.type} onRunsBlur={r.blur} looping={!!r.loopRun} />
      <AnimPlayer plan={plan} count={order.length} position={play.position} now={play.now} resample={knobs.resample}
        playing={player.playing} onToggle={() => player.setPlaying((p) => !p)} onStep={player.step} hint={play.hint(r.runs)} v={v} />
      {plan && order.length > 0 && <PlayedSequence plan={plan} runs={r.runs} selected={r.selected} picking={r.picking}
        base={base} mode={mode} position={play.position} v={v}
        onSeek={(p) => { player.setPlaying(false); player.setAt(p); }}
        onChooseRun={r.choose} />}
      <StripMode mode={mode} onMode={setMode} picking={r.picking} />
      <SheetStrip v={v} count={sheet.count} base={base} repeats={d.repeats} mode={mode} now={play.now}
        onToggle={(src) => { r.setPicking(null); frames.toggle(src); }} onPick={r.pick} onCount={frames.setCount}
        seam={showSeam} seamAfter={play.parts && r.loopRun ? r.loopRun.to : null}
        runs={r.runs} picking={r.picking} selected={r.selected}
        onShiftPick={r.shiftPick} onMenu={runMenu.open} onSelectRun={(from) => r.choose(from === r.selected ? null : from)}
        onDragEnd={r.dragEnd} reorder={reorder} />
      {reorder && <StripOrderHint base={base} reorder={reorder} />}
      {r.chosen && <RunRow r={r} chosen={r.chosen} turned={turned} playing={player.playing} stem={trimmed || "name"} onEnd={play.end} />}
      {runMenu.menu}
      {showSeam
        ? <SeamCard v={v} seam={showSeam} inLoop={!!play.parts}
            onShow={() => { player.setPlaying(false); player.setAt(order.length - 1); }}
            onBoomerang={() => d.set("boomerang", true)}
            onFine={() => { d.history.record(d.before()); d.setFine((now) => new Set([...now, seamKey!])); }} />
        : null}
      {plan && plan.notes.length
        ? <div class="notes">{plan.notes.map((note) => <p class="note">{note}</p>)}</div>
        : null}
      <PreviewFile knobs={knobs} set={d.set} item={item} dirty={d.dirty} onWrite={actions.writeFile} />
      {item && <div class="anim-foot">
        <button class="btn text danger" onClick={actions.remove}>remove "{item.name}" from the sheet…</button>
      </div>}
    </div>
  );
}
