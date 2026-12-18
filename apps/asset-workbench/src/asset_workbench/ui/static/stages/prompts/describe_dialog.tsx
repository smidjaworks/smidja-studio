// "From an image" on the prompts step: pick a picture, say what to look for, and
// get the answer back as lines to tick. It only reads and reports; the stage owns
// the anchor and the rules, so inserting is the stage's to do (onInsert). The question's
// form and the answer's lines are describe_parts.tsx's.
//
// A session dialog (state/dialog_sessions.ts), opened with `openDescribe`. Describing is a task
// (state/dialog_tasks.ts): the dialog can be closed under it, the jobs pill opens it again on the
// answer. Closed while nothing runs, it is forgotten, as it always was.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { openDialog, sessionId, sessionOf, useSessionState } from "../../state/dialog_sessions.js";
import { useTask } from "../../state/dialog_tasks.js";
import { useComfyDown } from "../../state/comfy.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useJob, useProgress } from "../../state/progress.js";
import { stepText } from "../../state/progress_model.js";
import { useBanner } from "../../ui/banner.js";
import { useAction } from "../../ui/action.js";
import { TextField } from "../../ui/fields.js";
import { PicturePicker, rememberPicture } from "../../shared/picturepicker.js";
import type { PictureChoice } from "../../shared/picturepicker.js";
import * as api from "../../lib/api.js";
import { isSendable, sourceOf } from "../../shared/sources.js";
import { Thumb } from "../../shared/thumb.js";
import { AskForm, Result } from "./describe_parts.js";
import type { AnswerLine, AskSettings, DescribePreset, DescribeState, Description } from "./describe_parts.js";
import { t, tx } from "../../lib/i18n.js";

type SourcePicture = Schema<"SourcePicture">;
// What "insert" hands the stage: the ticked lines for the anchor and the rules, and the picture.
export type Described = {
  anchor: string[];
  rules: string[];
  replaceAnchor: boolean;
  source: { name: string; preview: string; image: SourcePicture | null };
  question: string;
};

export const DESCRIBE = "describe-image";
// `initial`: the picture an earlier describe was made from, to ask again; null opens on the picker.
export type DescribeOpen = { initial: SourcePicture | null };
// The prompts step's side: inserting the ticked lines, and whether the step is still shown.
export type DescribeLive = { onInsert: (described: Described) => void; isShown: () => boolean };

// The step opens it: the one still describing or not yet looked at, else a new one.
export function openDescribe(initial: SourcePicture | null, live: DescribeLive): void {
  const held = sessionOf(sessionId(DESCRIBE, "prompts"));
  openDialog(DESCRIBE, "prompts", held ? held.props : { initial }, live);
}

// The stored picture an earlier describe was made from, as the picker's choice.
const choiceOf = (initial: SourcePicture): PictureChoice => {
  const id = initial.file.split("/").pop() || "";
  return { kind: "reference", id, name: initial.name || id, detail: initial.origin || "", preview: api.prompts.referenceUrl(initial.file, 160) };
};

// What the server is asked: the question and its settings, and the picture by where it lives.
function describeBody(question: string, settings: AskSettings, picked: PictureChoice): BodyOf<"describePicture"> {
  const { shape, detail, temperature, workflow } = settings;
  return {
    question, shape, detail, temperature, workflow: workflow || null,
    // a sendable kind always names its field (isSendable checks it)
    ...(isSendable(picked.kind) ? { [sourceOf(picked).field as string]: picked.id }
      : picked.kind === "reference" ? { reference: picked.id }
      : { upload: { name: picked.name, data: picked.data || "" } }),
  };
}

// The question presets: which is chosen (the session's), saving the question as one, and removing one.
function usePresets(question: string, setQuestion: (text: string) => void, presetId: string, setPresetId: (id: string) => void) {
  const [config, setConfig] = useState<DescribeState | null>(null);
  // The name a question is being saved under (null: not saving), and a preset waiting to be removed.
  const [presetName, setPresetName] = useState<string | null>(null);
  const [isRemoving, setRemoving] = useState(false);
  const presets = config ? config.presets : [];
  const preset = presets.find((p) => p.id === presetId) || null;
  const choose = (chosen: DescribePreset | undefined) => { if (!chosen) return; setPresetId(chosen.id); setQuestion(chosen.text); };
  const isEdited = !preset || preset.text !== question;
  const withPresets = (answer: { presets: DescribePreset[] }) => setConfig((now) => now && { ...now, presets: answer.presets });
  // A refused save or remove is said in the ask's DialogError.
  const action = useAction({ inline: true });
  const save = () => {
    const name = (presetName || "").trim();
    if (!name) return;
    const id = preset && !preset.builtin && !isEdited ? preset.id : null;
    action.run(() => api.describe.savePreset(name, question, id), {
      say: (answer) => t("saved “{name}”", { name: answer.saved.name }),
      onDone: (answer) => { withPresets(answer); setPresetId(answer.saved.id); setPresetName(null); },
    });
  };
  const remove = () => preset && action.run(() => api.describe.removePreset(preset.id), {
    onDone: (answer) => {
      withPresets(answer);
      const back = answer.presets.find((p) => p.id === preset.id);
      if (back) setQuestion(back.text); else choose(answer.presets[0]);
    },
  });
  const startSaving = () => setPresetName(preset && !preset.builtin ? preset.name : "");
  return { config, setConfig, presets, presetId, setPresetId, preset, choose, presetName, setPresetName, isRemoving, setRemoving, save, remove, startSaving, problem: action.problem };
}

type Presets = ReturnType<typeof usePresets>;

// On opening: the describe pipelines and presets; and, the first time only, the pipeline used
// before if it is still there (else the one set up now), and the preset the earlier question was, else "all".
function useDescribeSetup(presets: Presets, initial: SourcePicture | null, isSetUp: boolean, update: (change: Partial<DescribeSession>) => void): void {
  const showBanner = useBanner();
  useEffect(() => {
    api.describe.state().then((state) => {
      presets.setConfig(state);
      if (isSetUp) return;
      const isSame = !!initial?.workflow && state.workflows.some((w) => w.ref === initial.workflow);
      const workflow = isSame && initial?.workflow ? initial.workflow : state.workflow || "";
      const asked = initial?.question ? state.presets.find((p) => p.text === initial.question) : undefined;
      const first = state.presets.find((p) => p.id === "all") || state.presets[0];
      update({
        isSetUp: true, workflow,
        ...(initial?.question ? { presetId: asked ? asked.id : "" } : first ? { presetId: first.id, question: first.text } : {}),
      });
    }).catch((error) => showBanner.error(error));
  }, []);
}

// Where the dialog had got: the picture, the question and its settings, and the answer once it came.
type DescribeSession = AskSettings & {
  picked: PictureChoice | null;
  isChoosing: boolean; // on the picker; folded into a strip once a picture is chosen
  question: string;
  presetId: string;
  isSetUp: boolean;
  result: Description | null;
  items: AnswerLine[];
  isRawShown: boolean;
  // What the last answer was made from on the server: the stored copy of the picture and the pipeline.
  used: { reference: string; workflow: string } | null;
};

const freshDescribe = (initial: SourcePicture | null): DescribeSession => ({
  picked: initial && choiceOf(initial), isChoosing: !initial, question: initial?.question || "", presetId: "all", isSetUp: false,
  shape: initial?.shape || "labelled", detail: initial?.detail || "normal", temperature: initial?.temperature ?? 0.7, workflow: "",
  result: null, items: [], isRawShown: false, used: null,
});

// The dialog's state (its session's), and describing: a task that goes on when the dialog is closed.
function useDescribe(id: string, initial: SourcePicture | null) {
  const track = useProgress();
  const task = useTask(id);
  const { state, update } = useSessionState<DescribeSession>(id, () => freshDescribe(initial));
  const { picked, question } = state;
  const settings: AskSettings = { shape: state.shape, detail: state.detail, temperature: state.temperature, workflow: state.workflow };
  const [styleName, setStyleName] = useState<string | null>(null);
  const setQuestion = (text: string): void => update({ question: text });
  const presets = usePresets(question, setQuestion, state.presetId, (presetId) => update({ presetId }));
  useDescribeSetup(presets, initial, state.isSetUp, update);

  const run = () => {
    if (!picked) return;
    task.start(t("the describe pipeline"),
      (report) => track(t("describing image"), (jobId) => { report.follow(jobId); return api.describe.run(describeBody(question, settings, picked), jobId, report.signal); }, { stage: "describe" }),
      (answer) => {
        if (!answer.items) return; // taken off the line
        rememberPicture(picked);
        // Style words are ticked to start with only where they were asked for; every line is, here, since asking was the point.
        update({ used: { reference: answer.reference, workflow: answer.workflow }, result: answer, isRawShown: false,
          items: answer.items.map((item) => ({ ...item, on: true })) });
      });
  };
  return {
    ...state, settings, styleName, setStyleName, presets, run, setQuestion,
    isRunning: task.busy, problem: task.problem,
    setPicked: (choice: PictureChoice | null) => update({ picked: choice }),
    setChoosing: (isChoosing: boolean) => update({ isChoosing }),
    changeSettings: (change: Partial<AskSettings>) => update(change),
    setItems: (change: (now: AnswerLine[]) => AnswerLine[]) => update((now) => ({ items: change(now.items) })),
    setRawShown: (isRawShown: boolean) => update({ isRawShown }),
    askAgain: () => update({ result: null, items: [], isChoosing: false }),
  };
}

type Describe = ReturnType<typeof useDescribe>;

// The answer's lines that are ticked and say something, and those going to one place.
const tickedOf = (items: ReadonlyArray<AnswerLine>): AnswerLine[] => items.filter((item) => item.on && item.text.trim());
const linesTo = (items: ReadonlyArray<AnswerLine>, target: AnswerLine["target"]): string[] =>
  tickedOf(items).filter((item) => item.target === target).map((item) => item.text.trim());

// What the saved batch keeps of the picture, so it can be asked again later.
function keptImage(describe: Describe): SourcePicture | null {
  const { used, picked, question, settings } = describe;
  if (!used || !used.reference || !picked) return null;
  return {
    file: used.reference, name: picked.name, origin: picked.detail || "", question,
    shape: settings.shape, detail: settings.detail, temperature: settings.temperature,
    ...(used.workflow ? { workflow: used.workflow } : {}),
  };
}

// `canInsert`: the prompts step that asked is still shown.
type AnswerFootProps = { describe: Describe; canInsert: boolean; onInsert: (replaceAnchor: boolean) => void };

// The answer's footer: what is ticked, ask again, save the rules as a style, and insert.
function AnswerFoot({ describe, canInsert, onInsert }: AnswerFootProps): JSX.Element {
  const showBanner = useBanner();
  const { items, styleName, setStyleName } = describe;
  const ticked = tickedOf(items);
  const anchorLines = linesTo(items, "anchor");
  const ruleLines = linesTo(items, "rules");
  const handleSaveStyle = () => {
    const name = (styleName || "").trim();
    if (!name) return;
    api.promptLibrary.saveStyle(name, ruleLines.join("; "))
      .then(() => { showBanner.done(t("saved style “{name}”", { name })); setStyleName(null); })
      .catch((error) => showBanner.error(error));
  };
  return <>
    <span class="hint grow">{t("{n} of {count} ticked", { n: ticked.length, count: items.length })}{
      anchorLines.length || ruleLines.length ? " · " + t("{anchor} to anchor, {rules} to rules", { anchor: anchorLines.length, rules: ruleLines.length }) : ""}</span>
    <button class="btn text" onClick={describe.askAgain}>{t("edit and ask again")}</button>
    {styleName === null
      ? <button class="btn tonal" disabled={!ruleLines.length} onClick={() => setStyleName("")}>{t("save style as…")}</button>
      : <><TextField bare className="" label={t("style name")} placeholder={t("style name")} value={styleName}
          onInput={(event) => setStyleName(event.currentTarget.value)} />
        <button class="btn tonal" disabled={!styleName.trim()} onClick={handleSaveStyle}>{t("save")}</button></>}
    <button class="btn tonal" disabled={!ticked.length || !canInsert} title={canInsert ? "" : t("open generate's prompts step, then “from an image”, to insert")}
      onClick={() => onInsert(true)}>{t("replace anchor")}</button>
    <button class="btn filled" disabled={!ticked.length || !canInsert} title={canInsert ? "" : t("open generate's prompts step, then “from an image”, to insert")}
      onClick={() => onInsert(false)}>{t("insert {n}", { n: ticked.length })}</button>
  </>;
}

type FootProps = AnswerFootProps & { phase: string | null; onClose: () => void };

function DescribeFoot({ describe, phase, canInsert, onInsert, onClose }: FootProps): JSX.Element {
  const { result, isChoosing, picked, isRunning, question, presets } = describe;
  const isWithoutPipeline = !!presets.config && !presets.config.workflow;
  const isComfyDown = useComfyDown(); // describing runs a pipeline: off while ComfyUI is down, its notice says why
  if (result) return <div class="dialog-footer dsc-foot"><AnswerFoot describe={describe} canInsert={canInsert} onInsert={onInsert} /></div>;
  if (isChoosing) {
    return <div class="dialog-footer dsc-foot">
      <span class="hint grow">{picked ? <>{tx("picked: {name}", { name: <b>{picked.name}</b> })} · {picked.detail}</> : t("choose a picture, or double-click one to use it")}</span>
      <button class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button class="btn filled" disabled={!picked} onClick={() => describe.setChoosing(false)}>{t("use this picture")}</button>
    </div>;
  }
  return <div class="dialog-footer dsc-foot">
    <span class="hint grow">{isRunning ? t("{step} close this and it goes on; the title bar says when it is ready", { step: phase ? phase + "…" : t("starting…") })
      : ""}</span>
    <button class="btn text" onClick={onClose}>{isRunning ? t("close") : t("cancel")}</button>
    <button class="btn filled" aria-busy={isRunning} disabled={isRunning || !picked || !question.trim() || isWithoutPipeline || isComfyDown} onClick={describe.run}>
      {isRunning ? t("describing…") : t("describe")}</button>
  </div>;
}

function PickedStrip({ describe }: { describe: Describe }): JSX.Element | null {
  const { picked, isRunning } = describe;
  if (!picked) return null;
  return <div class="dsc-picked">
    <Thumb src={picked.preview} lazy={false} />
    <span class="hint grow"><b>{picked.name}</b><br />{picked.detail}</span>
    <button type="button" class="btn tonal small" disabled={isRunning} onClick={() => describe.setChoosing(true)}>{t("change picture")}</button></div>;
}

// `onDone`: the session is finished with (inserted, or closed while nothing runs); `onClose` only shuts it.
type DescribeDialogProps = { sessionId: string; initial: SourcePicture | null; live: DescribeLive | null; onDone: () => void; onClose: () => void };

// `initial` is the picture an earlier describe was made from (as the saved batch keeps it): the dialog
// then opens on the question, with that picture and the settings used, to ask again.
export function DescribeDialog({ sessionId: id, initial, live, onDone, onClose }: DescribeDialogProps): JSX.Element {
  // Waiting its turn on the render line, the job is among the queued: its place is said then.
  const { job, queued } = useJob("describe");
  const describe = useDescribe(id, initial);
  const { result, isChoosing, picked, isRunning, presets } = describe;
  const close = isRunning ? onClose : onDone;
  const handleInsert = (replaceAnchor: boolean) => {
    if (!picked || !live) return;
    live.onInsert({
      anchor: linesTo(describe.items, "anchor"), rules: linesTo(describe.items, "rules"), replaceAnchor,
      source: { name: picked.name, preview: picked.preview, image: keptImage(describe) }, question: describe.question,
    });
    onDone();
  };
  return <Dialog size="large" className="dsc" label={t("describe an image")} onClose={close}>
    <DialogHeader title={result ? t("what the model saw") : t("describe an image")} onClose={close}
      step={!result && (isChoosing ? t("1 of 2 · choose a picture") : t("2 of 2 · ask"))} />
    {!result && isChoosing && <div class="dialog-body">
      <PicturePicker picked={picked} onPick={describe.setPicked}
        onUse={(choice) => { describe.setPicked(choice); describe.setChoosing(false); }} /></div>}
    {!result && !isChoosing && <PickedStrip describe={describe} />}
    {!result && !isChoosing && <AskForm config={presets.config} presets={presets.presets} presetId={presets.presetId}
      preset={presets.preset} onChoose={presets.choose} question={describe.question} onQuestion={describe.setQuestion}
      settings={describe.settings} onSettings={describe.changeSettings} presetName={presets.presetName}
      onPresetName={presets.setPresetName} onStartSaving={presets.startSaving} onSave={presets.save} onRemove={presets.remove}
      isRemoving={presets.isRemoving} onRemoving={presets.setRemoving} problem={describe.problem || presets.problem} />}
    {result && <div class="dialog-body"><Result result={result} items={describe.items} onItems={describe.setItems}
      isRawShown={describe.isRawShown} onRawShown={describe.setRawShown} asked={describe.question} /></div>}
    <DescribeFoot describe={describe} phase={stepText(job || queued[0] || null)} canInsert={!!live && live.isShown()} onInsert={handleInsert} onClose={close} />
  </Dialog>;
}
