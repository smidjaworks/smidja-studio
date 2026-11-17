// The refine panel, opened from a prompt row: say what you want, then go round (render,
// describe, improve) until the render matches. It only proposes. The row's prompt changes
// when you press "use ... prompt", and the stage keeps the old one for "keep old".
// The loop itself is state/refine.tsx, and carries on with the panel closed; this is the drawing:
// the left side here, the round on the right in refine_round.tsx, what it reads in refine_model.ts.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { DialogError } from "../../ui/dialog_error.js";
import { MAX_AUTO, differing, isBusy, recordOf } from "../../state/refine.js";
import { useJob } from "../../state/progress.js";
import { SelectBox } from "../../ui/select.js";
import { PicturePicker } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import { ComfyOffline } from "../../shared/comfy_status.js";
import * as api from "../../lib/api.js";
import { QUEUED, pictureChoice, stepName, stillOff, useLoops } from "./refine_model.js";
import type { PanelPicture, Refine, RefineForm, RefineRound, RefineSession, RoundSettings } from "./refine_model.js";
import { RoundCard, RoundSteps } from "./refine_round.js";
import { WantColumn } from "./refine_want.js";
import type { WantForm } from "./refine_want.js";
import { t, tn, tx } from "../../lib/i18n.js";

export { mergeSeen } from "./refine_model.js";
export { RefineOnRow } from "./refine_parts.js";

type DescribePipeline = Schema<"Workflow">;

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
  const [pipelines, setPipelines] = useState<DescribePipeline[] | null>(null);
  const [workflow, setWorkflow] = useState(start.workflow || "");
  useEffect(() => {
    api.describe.state().then((state) => {
      setPipelines(state.workflows);
      setWorkflow((now) => (now && state.workflows.some((w) => w.ref === now) ? now : state.workflow || ""));
    }).catch(() => setPipelines([]));
  }, []);
  const toggleKeep = (line: string) => setKeep((now) => (now.includes(line) ? now.filter((k) => k !== line) : [...now, line]));
  const addKeep = () => {
    const text = typedKeep.trim();
    if (text && !keep.includes(text)) setKeep([...keep, text]);
    setTypedKeep("");
  };
  return { target, setTarget, picture, setPicture, keep, toggleKeep, typedKeep, setTypedKeep, addKeep, per, setPer,
    sameSeed, setSameSeed, pipelines, workflow, setWorkflow, isWithoutPipeline: pipelines !== null && pipelines.length === 0 };
}

type PanelRow = { label: string; prompt: string; refine?: Refine | null };
type UseRefinePanelOptions = { row: PanelRow; slot: number | null; rules: string; onUse: (text: string, refine: Refine) => void;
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

// The header's row of rounds, each with how many lines differ, and what is still off.
function RoundsBar({ rounds, shown, last, onView }: { rounds: RefineRound[]; shown: RefineRound | null; last: RefineRound | null; onView: (n: number) => void }): JSX.Element {
  const off = last ? stillOff(last) : [];
  return <div class="rf-rounds" role="group" aria-label={t("rounds")}>
    {rounds.map((round) => <button type="button" key={round.n} class={"rf-hist" + (shown && shown.n === round.n ? " on" : "")}
      aria-pressed={!!shown && shown.n === round.n} title={t("show round {n}", { n: round.n })} onClick={() => onView(round.n)}>
      <span class="rf-n">{round.n}</span>{round.lines.length ? t("{n} of {count} differ", { n: differing(round.lines), count: round.lines.length }) : t("no verdicts")}</button>)}
    {last && <span class={"rf-still" + (off.length ? "" : " ok")}>{
      !last.lines.length ? "" : off.length ? t("{lines} still off", { lines: off.slice(0, 2).join(", ") }) : t("everything matches")}</span>}
  </div>;
}

// The footer while idle: what is missing, close, how many rounds to run unasked, use a round, and run the next.
function IdleFoot({ panel }: { panel: Panel }): JSX.Element {
  const { loop, want, shown, isLast, autoCount } = panel;
  const { rounds, failure } = loop;
  const isWanted = !!(want.target.trim() || want.picture) && !want.isWithoutPipeline;
  const isStarting = rounds.length === 0;
  const runLabel = failure ? t("try again") : isStarting ? t("start round 1") : t("run round {n}", { n: rounds.length + 1 });
  return <>
    <span class="hint grow">{isWanted || want.isWithoutPipeline ? "" : t("say what you want, or choose a picture, to start")}</span>
    <button class="btn text small" onClick={panel.close} title={rounds.length || want.target.trim() || want.picture ? t("close") : t("close, change nothing")}>{t("close")}</button>
    <SelectBox className="rf-auto" label={t("rounds to run unasked")} value={String(autoCount)}
      options={Array.from({ length: MAX_AUTO }, (_, k): Choice => [String(k + 1), `${k + 1}×`])}
      onChange={(event) => panel.setAutoCount(Number(event.currentTarget.value))} />
    <button class="btn tonal small" disabled={!isWanted} aria-label={t("auto-run {n}", { n: autoCount })}
      title={tn(autoCount, "run {n} round without asking", "run {n} rounds without asking")} onClick={() => panel.runRounds(autoCount)}>{t("auto-run")}</button>
    {shown && <button class="btn tonal small"
      title={t("put round {n}'s prompt on the row", { n: shown.n })} onClick={() => panel.putOnRow(shown.prompt)}>{t("use round {n}", { n: shown.n })}</button>}
    <button class="btn filled small" disabled={!isWanted || (!!shown && !isLast)} onClick={() => panel.runRounds(1)}
      aria-label={failure ? t("try again") : isStarting ? t("start round 1") : t("accept and run round {n}", { n: rounds.length + 1 })}>
      {runLabel}</button>
  </>;
}

function PanelFoot({ panel }: { panel: Panel }): JSX.Element {
  return <div class="dialog-footer rf-foot">
    {isBusy(panel.loop)
      ? <><span class="hint grow">{t("stopping keeps what was rendered and described so far; closing leaves it running, on the row")}</span>
          <button class="btn text small" onClick={panel.close}>{t("close")}</button>
          <button class="btn filled small" onClick={() => panel.loops.stop(panel.loop)}>{t("stop")}</button></>
      : <IdleFoot panel={panel} />}
  </div>;
}

// The round side: what starting does, the steps of a running round, why one stopped, the round shown.
function RoundSide({ panel, prompt }: { panel: Panel; prompt: string }): JSX.Element {
  const { loop, job, shown, want } = panel;
  const isRunning = isBusy(loop);
  const isWaiting = (!!job && !!job.queued) || loop.phase === QUEUED;
  return <div class="rf-round">
    {loop.rounds.length === 0 && !isRunning && loop.step !== "failed" && <p class="hint rf-empty">{tn(want.per,
      "Starting renders “{prompt}” {n} time, has a vision model describe the pictures, and asks the writer for a prompt closer to what you want. Nothing on the row changes until you use a prompt.",
      "Starting renders “{prompt}” {n} times, has a vision model describe the pictures, and asks the writer for a prompt closer to what you want. Nothing on the row changes until you use a prompt.",
      { prompt })}</p>}
    {isRunning && <RoundSteps step={loop.step} isWaiting={isWaiting} job={job} />}
    {loop.failure && !isRunning && <DialogError error={loop.failure}>{tx("Stopped at {step}: {why}. Nothing on the row changed. Trying again repeats the round.",
      { step: <b>{stepName(loop.failure.step)}</b>, why: loop.failure.message })}</DialogError>}
    {shown && <RoundCard round={shown} isLast={panel.isLast} isBusy={isRunning} isEditing={panel.isEditing}
      isGone={!!panel.gone[shown.n]} onGone={() => panel.setGone((now) => ({ ...now, [shown.n]: true }))}
      proposalText={panel.proposalText} keep={want.keep} onKeep={want.toggleKeep} onEditing={panel.setEditing}
      onProposal={(text) => panel.setEdit({ key: panel.editKey, text })} onAskAgain={panel.askAgain} onUse={panel.putOnRow} />}
  </div>;
}

type PictureDialogProps = { picked: PictureChoice | null; onPick: (choice: PictureChoice) => void; onUse: (choice: PictureChoice) => void; onClose: () => void };

// Choosing the picture to match, in a dialog over the panel.
function PictureDialog({ picked, onPick, onUse, onClose }: PictureDialogProps): JSX.Element {
  return <Dialog size="large" wide scrimClass="rf-picker" label={t("choose the picture to match")} onClose={onClose}>
    <DialogHeader title={t("the picture to match")} onClose={onClose} />
    <div class="dialog-body"><PicturePicker picked={picked} onPick={onPick} onUse={onUse} /></div>
    <div class="dialog-footer">
      <span class="grow"></span>
      <button class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button class="btn filled" disabled={!picked}
        onClick={() => picked && onUse(picked)}>{t("use this picture")}</button>
    </div>
  </Dialog>;
}

type RefinePanelProps = UseRefinePanelOptions;

// `row.refine` is what an earlier visit kept: the settings and the rounds. `onSave` hands the
// stage the same shape back to keep on the row; `onUse(text, refine)` does that and sets the prompt.
export function RefinePanel(props: RefinePanelProps): JSX.Element {
  const panel = useRefinePanel(props);
  const [choosing, setChoosing] = useState<{ picked: PictureChoice | null } | null>(null); // the picker's pending choice while it is open
  const { loop, want } = panel;
  const isRunning = isBusy(loop);
  const step = (loop.rounds.length === 0 ? t("say what you want, then start") : t("round {n}", { n: loop.rounds.length + (isRunning ? 1 : 0) }))
    + (loop.auto ? " · " + t("auto-run, {n} left", { n: loop.auto }) : "");
  return <>
    <Dialog size="large" className="rf" label={t("refine a prompt")} onClose={panel.close}>
      <DialogHeader title={t("refine “{name}”", { name: props.row.label })} onClose={panel.close} step={step}
        closeTitle={isRunning ? t("close; the round carries on, and shows on the row") : t("close")}>
        {loop.rounds.length > 0 && <RoundsBar rounds={loop.rounds} shown={panel.shown} last={panel.last} onView={panel.setViewed} />}
      </DialogHeader>
      <div class="dialog-body rf-body">
        <ComfyOffline what={t("refining")} />
        <WantColumn want={want} isBusy={isRunning} onChoose={() => setChoosing({ picked: null })} />
        <RoundSide panel={panel} prompt={props.row.prompt} />
      </div>
      <PanelFoot panel={panel} />
    </Dialog>
    {choosing && <PictureDialog picked={choosing.picked} onPick={(picked) => setChoosing({ picked })}
      onUse={(picked) => { want.setPicture(picked); setChoosing(null); }} onClose={() => setChoosing(null)} />}
  </>;
}
