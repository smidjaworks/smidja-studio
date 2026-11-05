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
  // Escape lets go of the frames picked, then of the run chosen; space plays and pauses.
  useKeymap("animate", {
    letGo: runs.letGo,
    play: (event: KeyboardEvent) => (order.length > 1 ? (event.preventDefault(), player.setPlaying((p) => !p), true) : false),
  });
  const trimmed = draft.name.trim();
  const isTaken = !!trimmed && trimmed !== (item && item.name) && names.includes(trimmed);
  const reorder = mode === "frames" && frames.unique ? frames.reorder : null;
  return {
    sheet, item, draft, frames, actions, runMenu, mode, setMode, isTurned, trimmed, isTaken, reorder,
    revision: sheet.revision, ...seamOf(plan, draft.fine),
  };
}

type Editor = ReturnType<typeof useAnimationEditor>;

// `item` is the saved animation (null for a new one); `start` what to open with (a draft left
// unsaved, or a copy).
export function AnimationEditor(props: AnimationEditorProps): JSX.Element {
  const editor = useAnimationEditor(props);
  const { draft, actions, mode, trimmed, isTaken, revision } = editor;
  const { knobs, plan, play, runs, base } = draft;
  const { player, order } = play;
  return (
    <div class="anim-edit">
      <AnimHead name={draft.name} onName={(name) => { draft.setName(name); draft.changed(); }} summary={planSummary(plan, knobs.loop)}
        dirty={draft.dirty} taken={isTaken} canSave={!!plan && !!trimmed && !isTaken} onSave={actions.store} />
      <TimingKnobs knobs={knobs} set={draft.set} runs={runs.draft ?? runsText(runs.runs)} onRuns={runs.type} onRunsBlur={runs.blur} looping={!!runs.loopRun} />
      <AnimPlayer plan={plan} count={order.length} position={play.position} now={play.now} resample={knobs.resample}
        playing={player.playing} onToggle={() => player.setPlaying((p) => !p)} onStep={player.step} hint={play.hint(runs.runs)} v={revision} />
      {plan && order.length > 0 && <PlayedSequence plan={plan} runs={runs.runs} selected={runs.selected} picking={runs.picking}
        base={base} mode={mode} position={play.position} v={revision}
        onSeek={(p) => { player.setPlaying(false); player.setAt(p); }}
        onChooseRun={runs.choose} />}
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
        ? <SeamCard v={revision} seam={shownSeam} inLoop={!!play.parts}
            onShow={() => { play.player.setPlaying(false); play.player.setAt(play.order.length - 1); }}
            onBoomerang={() => draft.set("boomerang", true)}
            onFine={() => { draft.history.record(draft.before()); draft.setFine((now) => new Set([...now, seamKey!])); }} /* a shown seam has a key */ />
        : null}
      {plan && plan.notes.length
        ? <div class="notes">{plan.notes.map((note) => <p class="note">{note}</p>)}</div>
        : null}
      <PreviewFile knobs={knobs} set={draft.set} item={item} dirty={draft.dirty} onWrite={actions.writeFile} />
      {item && <div class="anim-foot">
        <button class="btn text danger" onClick={actions.remove}>{t("remove \"{name}\" from the sheet…", { name: item.name })}</button>
      </div>}
    </>
  );
}
