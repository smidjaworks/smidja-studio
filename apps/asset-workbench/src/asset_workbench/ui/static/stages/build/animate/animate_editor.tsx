// One animation of the sheet being made or changed: its name, its timing, the player and its view
// row, what plays, the hold of the position in view, the sheet strip, the run chosen, the loop's
// seam, and its preview file. The state is useDraft's
// (animate_draft.ts), the runs useRuns' (animate_runs.ts); this draws them from the rows in
// animate_parts.tsx and the strip in animate_strip.tsx.

import type { JSX } from "preact";
import { useState } from "../../../vendor/hooks.module.js";
import { toggledIn } from "../../../lib/collections.js";
import { useKeymap } from "../../../lib/keymap.js";
import * as api from "../api.js";
import { PlayedSequence } from "./animate_seq.js";
import { SheetStrip } from "./animate_strip.js";
import { SeamCard } from "./animate_seam.js";
import { RunRow } from "./animate_run_row.js";
import { useRunMenu } from "./animate_run_menu.js";
import { PreviewFile } from "./animate_file.js";
import { AnimHead, AnimPlayer, StripMode, StripOrderHint, TimingKnobs } from "./animate_parts.js";
import { useDraft, useFrameEdits } from "./animate_draft.js";
import type { AnimDraft } from "./animate_draft.js";
import { useEditorActions } from "./animate_actions.js";
import { heldAt, runsText, withHold, isNameTaken } from "./animate_model.js";
import { holdKeys, HoldRow } from "../holds.js";
import { placeOf, StepTimes } from "./animate_steps.js";
import type { Holding } from "../holds.js";
import type { AnimRow, Draft, Plan, SheetAnimation, SheetState } from "./animate_model.js";
import { t } from "../../../lib/i18n.js";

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
  if (plan.parts) {
    return t("{played} played · start {start} · loop {loop} · end {end}", { played: plan.played, ...plan.parts });
  }
  const loops = Number(loop) === 0 ? t("loops forever") : t("plays {n}×", { n: loop });
  return t("{played} played · {ms} ms · {loops}", { played: plan.played, ms: plan.total_ms, loops });
}

// The loop's seam when it jumps and has not been waved through, and its key among those that were.
function seamOf(plan: Plan | null, fine: Set<string>) {
  const seam = plan && plan.seam && plan.seam.jumps ? plan.seam : null;
  const seamKey = seam ? `${seam.from}-${seam.to}-${seam.difference}` : null;
  return { seamKey, shownSeam: seam && seamKey !== null && !fine.has(seamKey) ? seam : null };
}

// The position in view held longer, as the holds knob says it (`6=280`, positions of the frames it
// is made of, from 1): the frame playing now's place among them, and the steps chosen beside it
// (shift-click on the ms row), all held by one number. None without a plan.
function sheetHolding({ plan, play, base, knobs, set }: AnimDraft, chosen: number[]): Holding | null {
  const k = base.indexOf(play.now);
  if (!plan || !play.order.length || k < 0) return null;
  const p = Math.min(play.position, play.order.length - 1);
  const places = [...new Set([k, ...chosen.map((step) => placeOf(plan, base, step))])].filter((at) => at >= 0);
  const steps = [...new Set([p, ...chosen])].sort((a, b) => a - b).map((step) => step + 1);
  return {
    position: k, held: heldAt(knobs.holds, k), own: (plan.durations ?? plan.effective)[p],
    hold: (ms) => set("holds", places.reduce((text, at) => withHold(text, at, ms), knobs.holds)),
    label: places.length > 1 ? t("steps {list} play", { list: steps.join(", ") }) : undefined,
  };
}

// Steps chosen with shift-click on the ms row, beside the one in view; a plain click lets them go.
function useChosenSteps(draft: AnimDraft) {
  const [chosen, setChosen] = useState<number[]>([]);
  const onStep = (position: number, add: boolean) => {
    const { player } = draft.play;
    if (add) { setChosen((now) => toggledIn(now, position)); return; }
    setChosen([]);
    player.setPlaying(false);
    player.setAt(position);
  };
  return { chosen, onStep };
}

// The editor's state: the draft, the strip's edits and mode, the run menu, the actions, the keys.
function useAnimationEditor({ sheet, item, start, names, onStored, onDraft, onRemoved }: AnimationEditorProps) {
  const draft = useDraft(sheet, item, start, onDraft);
  const { knobs, plan, play, runs } = draft;
  const { player, order } = play;
  const frames = useFrameEdits(draft);
  const actions = useEditorActions(draft, { onStored, onRemoved });
  const isTurned = knobs.reverse || knobs.boomerang;
  const runMenu = useRunMenu({ r: runs, turned: isTurned, pause: () => player.setPlaying(false), takeOut: frames.takeOut });
  // What a click on the strip means (sheet canvas, R2): frames in or out, or picking runs.
  const [mode, setModeState] = useState("frames");
  const setMode = (to: string) => { setModeState(to); runs.setPicking(null); };
  const steps = useChosenSteps(draft);
  const holding = sheetHolding(draft, steps.chosen);
  // Escape lets go of the frames picked, then of the run chosen; space plays and pauses; h holds.
  useKeymap("animate", {
    letGo: runs.letGo,
    play: (event: KeyboardEvent) => (order.length > 1 ? (event.preventDefault(), player.setPlaying((p) => !p), true) : false),
    ...holdKeys(holding),
  });
  const trimmed = draft.name.trim();
  const isTaken = isNameTaken(names, trimmed, item);
  const reorder = mode === "frames" && frames.unique ? frames.reorder : null;
  return {
    sheet, item, draft, frames, actions, runMenu, mode, setMode, isTurned, trimmed, isTaken, reorder, holding, steps,
    revision: sheet.revision, ...seamOf(plan, draft.fine),
  };
}

type Editor = ReturnType<typeof useAnimationEditor>;

// `item` is the saved animation (null for a new one); `start` what to open with (a draft left
// unsaved, or a copy).
export function AnimationEditor(props: AnimationEditorProps): JSX.Element {
  const editor = useAnimationEditor(props);
  const { draft, actions, mode, trimmed, isTaken, holding, revision, steps } = editor;
  const { knobs, plan, play, runs, base } = draft;
  const { player, order } = play;
  return (
    <div class="anim-edit">
      <AnimHead name={draft.name} onName={(name) => { draft.setName(name); draft.changed(); }} summary={planSummary(plan, knobs.loop)}
        dirty={draft.dirty} taken={isTaken} canSave={!!plan && !!trimmed && !isTaken} busy={actions.busy} onSave={actions.store} />
      <TimingKnobs knobs={knobs} set={draft.set} runs={runs.draft ?? runsText(runs.runs)} onRuns={runs.type} onRunsBlur={runs.blur} looping={!!runs.loopRun} />
      <AnimPlayer plan={plan} count={order.length} position={play.position} now={play.now} before={play.before} resample={knobs.resample}
        view={play.view} playing={player.playing} onToggle={() => player.setPlaying((p) => !p)} onStep={player.step} hint={play.hint(runs.runs)} v={revision} />
      {plan && order.length > 0 && <PlayedSequence plan={plan} runs={runs.runs} selected={runs.selected} picking={runs.picking}
        base={base} mode={mode} position={play.position} thumbOf={(frame) => api.animate.thumbUrl(frame, 96, revision)}
        onSeek={(p) => { player.setPlaying(false); player.setAt(p); }}
        onChooseRun={runs.choose} />}
      {plan && order.length > 0 && <StepTimes plan={plan} base={base} holds={knobs.holds} position={play.position}
        chosen={steps.chosen} onStep={steps.onStep} thumbOf={(frame) => api.animate.thumbUrl(frame, 96, revision)} />}
      {holding && <HoldRow holding={holding} title={t("hold this position longer: written into the holds knob; empty plays it as the timing says")} />}
      <EditorStrip editor={editor} />
      <EditorFoot editor={editor} />
    </div>
  );
}

// The sheet strip and its mode, the order hint, the run chosen, and the run menu.
function EditorStrip({ editor }: { editor: Editor }): JSX.Element {
  const { sheet, draft, frames, runMenu, mode, setMode, isTurned, trimmed, reorder, shownSeam, revision } = editor;
  const { play, runs, base } = draft;
  return (
    <>
      <StripMode mode={mode} onMode={setMode} picking={runs.picking} />
      <SheetStrip v={revision} count={sheet.count} base={base} repeats={draft.repeats} mode={mode} now={play.now}
        onToggle={(src) => { runs.setPicking(null); frames.toggle(src); }} onPick={runs.pick} onCount={frames.setCount}
        seam={shownSeam} seamAfter={play.parts && runs.loopRun ? runs.loopRun.to : null}
        runs={runs.runs} picking={runs.picking} selected={runs.selected}
        onShiftPick={runs.shiftPick} onMenu={runMenu.open} onSelectRun={(from) => runs.choose(from === runs.selected ? null : from)}
        onDragEnd={runs.dragEnd} reorder={reorder} />
      {reorder && <StripOrderHint base={base} reorder={reorder} />}
      {runs.chosen && <RunRow r={runs} chosen={runs.chosen} turned={isTurned} playing={play.player.playing} stem={trimmed || "name"} onEnd={play.end} />}
      {runMenu.menu}
    </>
  );
}

// The seam card, the plan's notes, the preview file, and removing a saved animation.
function EditorFoot({ editor }: { editor: Editor }): JSX.Element {
  const { item, draft, actions, shownSeam, seamKey, revision } = editor;
  const { knobs, plan, play } = draft;
  return (
    <>
      {shownSeam
        ? <SeamCard thumbOf={(frame) => api.animate.thumbUrl(frame, 96, revision)} seam={shownSeam} inLoop={!!play.parts}
            onShow={() => { play.player.setPlaying(false); play.player.setAt(play.order.length - 1); }}
            onBoomerang={() => draft.set("boomerang", true)}
            onFine={() => { draft.history.record(draft.before()); draft.setFine((now) => new Set([...now, seamKey!])); }} /* a shown seam has a key */ />
        : null}
      {plan && plan.notes.length
        ? <div class="notes">{plan.notes.map((note) => <p key={note} class="note">{note}</p>)}</div>
        : null}
      <PreviewFile knobs={knobs} set={draft.set} item={item} dirty={draft.dirty} busy={actions.busy} onWrite={actions.writeFile} />
      {item && <div class="anim-foot">
        <button type="button" class="btn text danger" disabled={actions.busy} aria-busy={actions.busy} onClick={actions.remove}>{t("remove \"{name}\" from the sheet…", { name: item.name })}</button>
      </div>}
    </>
  );
}
