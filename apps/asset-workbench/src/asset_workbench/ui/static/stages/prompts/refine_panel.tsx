// The refine panel, opened from a prompt row: say what you want, then go round (render,
// describe, improve) until the render matches. It only proposes. The row's prompt changes
// when you press "use ... prompt", and the stage keeps the old one for "keep old".
// The loop itself is state/refine.tsx, and carries on with the panel closed; this is the drawing, a
// tool: the rounds on the left (refine_left.tsx, the round in refine_round.tsx), what you want on
// the right (refine_want.tsx), what it reads in refine_model.ts.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { toggledIn } from "../../lib/collections.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { DialogFoot } from "../../ui/dialog_foot.js";
import { PaneScroll, TwoPane } from "../../ui/two_pane.js";
import { MAX_AUTO, isBusy, recordOf } from "../../state/refine.js";
import { useJob } from "../../state/progress.js";
import { PicturePicker } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { ComfyNotice } from "../../shared/comfy_status.js";
import { useComfyDown } from "../../state/comfy.js";
import { useDescribePipelines } from "../../shared/describe_pick.js";
import { QUEUED, pictureChoice, stepName, useLoops } from "./refine_model.js";
import type { PanelPicture, Refine, RefineForm, RefineRound, RefineSession, RoundSettings } from "./refine_model.js";
import { RoundCard, RoundSteps } from "./refine_round.js";
import { RefineIntro, RoundsBar } from "./refine_left.js";
import { WantColumn } from "./refine_want.js";
import type { WantForm } from "./refine_want.js";
import { errorText, t, tx } from "../../lib/i18n.js";

export { mergeSeen } from "./refine_model.js";
export { RefineOnRow } from "./refine_parts.js";

// The panel's fields, started from what the loop kept: what is wanted, the picture, the lines to
// keep, images per round, the seed, and the describe pipeline (the one used before if it is still
// there, else the server's default).
function useWantForm(start: RefineForm): WantForm {
  const [target, setTarget] = useState(start.target);
  const [picture, setPicture] = useState<PanelPicture | null>(pictureChoice(start.picture));
  const [keep, setKeep] = useState<string[]>(start.keep);
  const [typedKeep, setTypedKeep] = useState("");
  const [per, setPer] = useState(start.per);
  const [sameSeed, setSameSeed] = useState(start.same_seed);
  const { pipelines, workflow, setWorkflow, none } = useDescribePipelines(start.workflow || "");
  const toggleKeep = (line: string) => setKeep((now) => toggledIn(now, line));
  const addKeep = () => {
    const text = typedKeep.trim();
    if (text && !keep.includes(text)) setKeep([...keep, text]);
    setTypedKeep("");
  };
  return { target, setTarget, picture, setPicture, keep, toggleKeep, typedKeep, setTypedKeep, addKeep, per, setPer,
    sameSeed, setSameSeed, pipelines, workflow, setWorkflow, isWithoutPipeline: none };
}

type PanelRow = { label: string; prompt: string; refine?: Refine | null };
// `pipeline` is the tab's, which a round renders with.
type UseRefinePanelOptions = { row: PanelRow; slot: number | null; rules: string; pipeline: string | null | undefined; onUse: (text: string, refine: Refine) => void;
  onSave: (refine: Refine) => void; onClose: () => void };

// The loop for this prompt (started now or still going from an earlier visit), the round shown,
// the proposal as edited, and the ways out: close, use a prompt, run a round.
function useRefinePanel({ row, slot, rules, onUse, onSave, onClose }: UseRefinePanelOptions) {
  const loops = useLoops();
  const [loop] = useState<RefineSession>(() => loops.ensure(row.label, slot, row.refine || null));
  useJob("refine"); // the strip steps aside while the panel shows the loop's progress itself
  const want = useWantForm(loop.form);
  const [gone, setGone] = useState<Record<number, boolean>>({}); // rounds whose renders a restart did not keep
  const [autoCount, setAutoCount] = useState(3);
  const [viewed, setViewed] = useState<number | null>(null);
  const [edit, setEdit] = useState<{ key: string; text: string } | null>(null);
  const [isEditing, setEditing] = useState(false);
  // While it is open the loop is watched here, so what it ends with is not news for the row.
  useEffect(() => {
    loops.update(loop, { open: true, unseen: false, wantsOpen: false });
    return () => loops.update(loop, { open: false });
  }, []);
  const last: RefineRound | null = loop.rounds[loop.rounds.length - 1] || null;
  const shown = loop.rounds.find((round) => round.n === viewed) || last;
  const isLast = !!shown && shown === last;
  const editKey = shown ? `${shown.n}:${shown.proposal}` : "";
  const proposalText = shown ? (edit && edit.key === editKey ? edit.text : shown.proposal) : "";
  // The panel's fields, handed to the loop with each run so a round that ends with the panel shut
  // is kept with the settings it ran with.
  const form = (): RefineForm => ({ target: want.target, keep: want.keep, per: want.per, same_seed: want.sameSeed, seed: loop.form.seed, workflow: want.workflow, picture: want.picture });
  // What the row keeps: the settings, the picture's description, and every round so far.
  const collect = (): Refine => recordOf(loop, form());
  // The rounds are kept on the row by the prompts step as they finish (see stages/prompts/);
  // the way out keeps the settings changed since. An untouched panel leaves the row as it was.
  const close = () => {
    loop.form = form();
    if (loop.rounds.length > 0 || want.target.trim() || want.picture) { onSave(collect()); loop.synced = loop.changed; }
    onClose();
  };
  const putOnRow = (text: string) => { onUse(text, collect()); loop.synced = loop.changed; onClose(); };
  const settings = (prompt: string): RoundSettings => ({
    prompt, target: want.target.trim(), picture: want.picture, keep: want.keep, per: want.per,
    seed: want.sameSeed ? loop.form.seed : undefined, workflow: want.workflow || null, rules,
  });
  const runRounds = (count: number) => {
    setViewed(null); setEditing(false);
    return loops.run(loop, form(), settings(isLast && shown ? proposalText : row.prompt), count);
  };
  const askAgain = () => { if (!shown) return; loop.form = form(); loops.improveAgain(loop, { target: want.target.trim(), keep: want.keep, rules }, shown); };
  return { loops, loop, job: loops.jobOf(loop), want, gone, setGone, autoCount, setAutoCount, setViewed, shown, last, isLast, editKey, setEdit,
    isEditing, setEditing, proposalText, close, putOnRow, runRounds, askAgain };
}

type Panel = ReturnType<typeof useRefinePanel>;

// The words on the foot's left: what is missing to start, or that the row waits for a prompt to be used.
function idleOutcome(panel: Panel): string {
  const { want } = panel;
  const isWanted = !!(want.target.trim() || want.picture);
  if (!isWanted && !want.isWithoutPipeline) return t("say what you want, or choose a picture, to start");
  return t("nothing on the row changes until you use a prompt");
}

// The foot while idle: close, use the round shown, and run the next. Auto-run sits beside its count.
function IdleFoot({ panel, canRun }: { panel: Panel; canRun: boolean }): JSX.Element {
  const { loop, shown, isLast } = panel;
  const { rounds, failure } = loop;
  const isStarting = rounds.length === 0;
  const runLabel = failure ? t("try again") : isStarting ? t("start round 1") : t("run round {n}", { n: rounds.length + 1 });
  const second = shown ? { label: t("use round {n}", { n: shown.n }), title: t("put round {n}'s prompt on the row", { n: shown.n }), onClick: () => panel.putOnRow(shown.prompt) } : null;
  return <DialogFoot outcome={idleOutcome(panel)} onCancel={panel.close} cancelLabel={t("close")} second={second}
    commit={runLabel} disabled={!canRun || (!!shown && !isLast)} onCommit={() => panel.runRounds(1)}
    title={failure || isStarting ? undefined : t("accept and run round {n}", { n: rounds.length + 1 })} />;
}

function PanelFoot({ panel, canRun }: { panel: Panel; canRun: boolean }): JSX.Element {
  if (!isBusy(panel.loop)) return <IdleFoot panel={panel} canRun={canRun} />;
  const { auto } = panel.loop;
  const going = t("stopping keeps what was rendered and described so far; closing leaves it running, on the row");
  return <DialogFoot outcome={auto ? `${t("auto-run, {n} left", { n: auto })} · ${going}` : going}
    onCancel={panel.close} cancelLabel={t("close")} commit={t("stop")} onCommit={() => panel.loops.stop(panel.loop)} />;
}

// The left pane: the rounds at its head, then what starting does, the steps of a running round,
// why one stopped, and the round shown, which scrolls on its own.
function RoundSide({ panel, prompt, waitsOn }: { panel: Panel; prompt: string; waitsOn: string | null }): JSX.Element {
  const { loop, job, shown, want } = panel;
  const isRunning = isBusy(loop);
  const isWaiting = (!!job && !!job.queued) || loop.phase === QUEUED;
  return <>
    <ComfyNotice what={t("refining")} pipeline={waitsOn} />
    {loop.rounds.length > 0 && <RoundsBar rounds={loop.rounds} shown={shown} last={panel.last} onView={panel.setViewed} />}
    {loop.rounds.length === 0 && !isRunning && loop.step !== "failed" && <RefineIntro prompt={prompt} per={want.per} />}
    {isRunning && <RoundSteps step={loop.step} isWaiting={isWaiting} job={job} />}
    {loop.failure && !isRunning && <DialogError error={loop.failure}>{tx("Stopped at {step}: {why}. Nothing on the row changed. Trying again repeats the round.",
      { step: <b>{stepName(loop.failure.step)}</b>, why: errorText(loop.failure) })}</DialogError>}
    {shown && <PaneScroll><RoundCard round={shown} isLast={panel.isLast} isBusy={isRunning} isEditing={panel.isEditing}
      isGone={!!panel.gone[shown.n]} onGone={() => panel.setGone((now) => ({ ...now, [shown.n]: true }))}
      proposalText={panel.proposalText} keep={want.keep} onKeep={want.toggleKeep} onEditing={panel.setEditing}
      onProposal={(text) => panel.setEdit({ key: panel.editKey, text })} onAskAgain={panel.askAgain} onUse={panel.putOnRow} /></PaneScroll>}
  </>;
}

type PictureDialogProps = { picked: PictureChoice | null; onPick: (choice: PictureChoice) => void; onUse: (choice: PictureChoice) => void; onClose: () => void };

// Choosing the picture to match, in a dialog over the panel.
function PictureDialog({ picked, onPick, onUse, onClose }: PictureDialogProps): JSX.Element {
  return <Dialog size="tool" scrimClass="rf-picker" label={t("choose the picture to match")} onClose={onClose}>
    <DialogHeader title={t("the picture to match")} onClose={onClose} />
    <PicturePicker picked={picked} onPick={onPick} onUse={onUse} />
    <DialogFoot outcome={picked ? picked.name : ""} onCancel={onClose} commit={t("use this picture")} disabled={!picked} onCommit={() => picked && onUse(picked)} />
  </Dialog>;
}

type RefinePanelProps = UseRefinePanelOptions;

// `row.refine` is what an earlier visit kept: the settings and the rounds. `onSave` hands the
// stage the same shape back to keep on the row; `onUse(text, refine)` does that and sets the prompt.
// A tool (approved 2026-12-19, D23): the rounds on the left, what you want and how a round runs on the right.
export function RefinePanel(props: RefinePanelProps): JSX.Element {
  const panel = useRefinePanel(props);
  const [choosing, setChoosing] = useState<{ picked: PictureChoice | null } | null>(null); // the picker's pending choice while it is open
  const { loop, want } = panel;
  const isRunning = isBusy(loop);
  // A round renders, then describes: not while the ComfyUI of either is down (the notice says which).
  const isRenderDown = useComfyDown({ pipeline: props.pipeline });
  const isDescribeDown = useComfyDown({ pipeline: want.workflow });
  const waitsOn = (isRenderDown ? props.pipeline : want.workflow) ?? null;
  const canRun = !!(want.target.trim() || want.picture) && !want.isWithoutPipeline && !isRenderDown && !isDescribeDown;
  const auto = { count: panel.autoCount, most: MAX_AUTO, onCount: panel.setAutoCount, canRun, onRun: () => panel.runRounds(panel.autoCount) };
  return <>
    <Dialog size="tool" className="rf" label={t("refine a prompt")} onClose={panel.close}>
      <DialogHeader title={t("refine {name}", { name: props.row.label })} onClose={panel.close}
        closeTitle={isRunning ? t("close; the round carries on, and shows on the row") : t("close")} />
      <TwoPane main={<RoundSide panel={panel} prompt={props.row.prompt} waitsOn={waitsOn} />}
        side={<WantColumn want={want} isBusy={isRunning} onChoose={() => setChoosing({ picked: null })} auto={auto} />} />
      <PanelFoot panel={panel} canRun={canRun} />
    </Dialog>
    {choosing && <PictureDialog picked={choosing.picked} onPick={(picked) => setChoosing({ picked })}
      onUse={(picked) => { want.setPicture(picked); setChoosing(null); }} onClose={() => setChoosing(null)} />}
  </>;
}
