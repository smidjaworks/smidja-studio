// "From an image" on the prompts step: pick a picture, say what to look for, and
// get the answer back as lines to tick. It only reads and reports; the stage owns
// the anchor and the rules, so inserting is the stage's to do (onInsert). The question's
// form and the answer's lines are describe_parts.tsx's.

import type { JSX } from "preact";
import { useEffect, useState } from "../../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../../ui/dialog.js";
import { useJob, useProgress } from "../../state/progress.js";
import { useBanner } from "../../ui/banner.js";
import { TextField } from "../../ui/fields.js";
import { IconCheck } from "../../ui/icons.js";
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

// The question presets: which is chosen, saving the question as one, and removing one.
function usePresets(question: string, setQuestion: (text: string) => void) {
  const showBanner = useBanner();
  const [config, setConfig] = useState<DescribeState | null>(null);
  const [presetId, setPresetId] = useState("all");
  // The name a question is being saved under (null: not saving), and a preset waiting to be removed.
  const [presetName, setPresetName] = useState<string | null>(null);
  const [isRemoving, setRemoving] = useState(false);
  const presets = config ? config.presets : [];
  const preset = presets.find((p) => p.id === presetId) || null;
  const choose = (chosen: DescribePreset | undefined) => { if (!chosen) return; setPresetId(chosen.id); setQuestion(chosen.text); };
  const isEdited = !preset || preset.text !== question;
  const withPresets = (answer: { presets: DescribePreset[] }) => setConfig((now) => now && { ...now, presets: answer.presets });
  const save = () => {
    const name = (presetName || "").trim();
    if (!name) return;
    const id = preset && !preset.builtin && !isEdited ? preset.id : null;
    api.describe.savePreset(name, question, id)
      .then((answer) => { withPresets(answer); setPresetId(answer.saved.id); setPresetName(null); showBanner.done(t("saved “{name}”", { name: answer.saved.name })); })
      .catch((error) => showBanner.error(error));
  };
  const remove = () => preset && api.describe.removePreset(preset.id)
    .then((answer) => {
      withPresets(answer);
      const back = answer.presets.find((p) => p.id === preset.id);
      if (back) setQuestion(back.text); else choose(answer.presets[0]);
    })
    .catch((error) => showBanner.error(error));
  const startSaving = () => setPresetName(preset && !preset.builtin ? preset.name : "");
  return { config, setConfig, presets, presetId, setPresetId, preset, choose, presetName, setPresetName, isRemoving, setRemoving, save, remove, startSaving };
}

type Presets = ReturnType<typeof usePresets>;

// On opening: the describe pipelines and presets, the pipeline used before if it is still there
// (else the one set up now), and the preset the earlier question was, else "all".
function useDescribeSetup(presets: Presets, initial: SourcePicture | null, onSettings: (change: Partial<AskSettings>) => void,
  setQuestion: (text: string) => void): void {
  const showBanner = useBanner();
  useEffect(() => {
    api.describe.state().then((state) => {
      presets.setConfig(state);
      const isSame = !!initial?.workflow && state.workflows.some((w) => w.ref === initial.workflow);
      onSettings({ workflow: isSame && initial?.workflow ? initial.workflow : state.workflow || "" });
      if (initial?.question) {
        const asked = state.presets.find((p) => p.text === initial.question);
        presets.setPresetId(asked ? asked.id : "");
        return;
      }
      const first = state.presets.find((p) => p.id === "all") || state.presets[0];
      if (first) { presets.setPresetId(first.id); setQuestion(first.text); }
    }).catch((error) => showBanner.error(error));
  }, []);
}

// The dialog's state: the picture, the question and its settings, and the answer once it came.
function useDescribe(initial: SourcePicture | null) {
  const track = useProgress();
  const showBanner = useBanner();
  const [picked, setPicked] = useState<PictureChoice | null>(() => initial && choiceOf(initial));
  // The dialog opens on choosing the picture, and folds it into a strip once chosen.
  const [isChoosing, setChoosing] = useState(!initial);
  const [question, setQuestion] = useState(initial?.question || "");
  const [settings, setSettings] = useState<AskSettings>({
    shape: initial?.shape || "labelled", detail: initial?.detail || "normal", temperature: initial?.temperature ?? 0.7, workflow: "",
  });
  const changeSettings = (change: Partial<AskSettings>) => setSettings((now) => ({ ...now, ...change }));
  const [isRunning, setRunning] = useState(false);
  const [result, setResult] = useState<Description | null>(null);
  const [items, setItems] = useState<AnswerLine[]>([]);
  const [isRawShown, setRawShown] = useState(false);
  const [styleName, setStyleName] = useState<string | null>(null);
  // What the last answer was made from on the server: the stored copy of the picture and the pipeline.
  const [used, setUsed] = useState<{ reference: string; workflow: string } | null>(null);
  const presets = usePresets(question, setQuestion);
  useDescribeSetup(presets, initial, changeSettings, setQuestion);

  const run = () => {
    if (!picked) return;
    setRunning(true);
    track(t("describing image"), (id) => api.describe.run(describeBody(question, settings, picked), id), { stage: "describe" })
      .then((answer) => {
        rememberPicture(picked);
        setUsed({ reference: answer.reference, workflow: answer.workflow });
        setResult(answer);
        // Style words are ticked to start with only where they were asked for; every line is, here, since asking was the point.
        setItems(answer.items.map((item) => ({ ...item, on: true })));
        setRawShown(false);
      })
      .catch((error) => showBanner.error(error))
      .finally(() => setRunning(false));
  };
  const askAgain = () => { setResult(null); setItems([]); setChoosing(false); };
  return { picked, setPicked, isChoosing, setChoosing, question, setQuestion, settings, changeSettings, isRunning, result, items, setItems,
    isRawShown, setRawShown, styleName, setStyleName, used, presets, run, askAgain };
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

type AnswerFootProps = { describe: Describe; onInsert: (replaceAnchor: boolean) => void };

// The answer's footer: what is ticked, ask again, save the rules as a style, and insert.
function AnswerFoot({ describe, onInsert }: AnswerFootProps): JSX.Element {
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
    <button class="btn text" onClick={describe.askAgain}>{t("edit & ask again")}</button>
    {styleName === null
      ? <button class="btn tonal" disabled={!ruleLines.length} onClick={() => setStyleName("")}>{t("save style as…")}</button>
      : <><TextField bare className="" label={t("style name")} placeholder={t("style name")} value={styleName}
          onInput={(event) => setStyleName(event.currentTarget.value)} />
        <button class="btn tonal" disabled={!styleName.trim()} onClick={handleSaveStyle}><IconCheck size="sm" /> {t("save")}</button></>}
    <button class="btn tonal" disabled={!ticked.length} onClick={() => onInsert(true)}>{t("replace anchor")}</button>
    <button class="btn filled" disabled={!ticked.length} onClick={() => onInsert(false)}>{t("insert {n}", { n: ticked.length })}</button>
  </>;
}

type FootProps = AnswerFootProps & { phase: string | null; onClose: () => void };

function DescribeFoot({ describe, phase, onInsert, onClose }: FootProps): JSX.Element {
  const { result, isChoosing, picked, isRunning, question, presets } = describe;
  const isWithoutPipeline = !!presets.config && !presets.config.workflow;
  if (result) return <div class="dialog-footer dsc-foot"><AnswerFoot describe={describe} onInsert={onInsert} /></div>;
  if (isChoosing) {
    return <div class="dialog-footer dsc-foot">
      <span class="hint grow">{picked ? <>{tx("picked: {name}", { name: <b>{picked.name}</b> })} · {picked.detail}</> : t("choose a picture, or double-click one to use it")}</span>
      <button class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button class="btn filled" disabled={!picked} onClick={() => describe.setChoosing(false)}>{t("use this picture")}</button>
    </div>;
  }
  return <div class="dialog-footer dsc-foot">
    <span class="hint grow">{isRunning ? (phase ? phase + "…" : t("starting…")) : ""}</span>
    <button class="btn text" disabled={isRunning} onClick={onClose}>{t("cancel")}</button>
    <button class="btn filled" disabled={isRunning || !picked || !question.trim() || isWithoutPipeline} onClick={describe.run}>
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

type DescribeDialogProps = { onInsert: (described: Described) => void; onClose: () => void; initial?: SourcePicture | null };

// `initial` is the picture an earlier describe was made from (as the saved batch keeps it): the dialog
// then opens on the question, with that picture and the settings used, to ask again.
export function DescribeDialog({ onInsert, onClose, initial = null }: DescribeDialogProps): JSX.Element {
  const { job } = useJob("describe");
  const describe = useDescribe(initial);
  const { result, isChoosing, picked, isRunning, presets } = describe;
  const handleInsert = (replaceAnchor: boolean) => {
    if (!picked) return;
    onInsert({
      anchor: linesTo(describe.items, "anchor"), rules: linesTo(describe.items, "rules"), replaceAnchor,
      source: { name: picked.name, preview: picked.preview, image: keptImage(describe) }, question: describe.question,
    });
    onClose();
  };
  return <Dialog size="large" className="dsc" label={t("describe an image")} locked={isRunning} onClose={onClose}>
    <DialogHeader title={result ? t("what the model saw") : t("describe an image")} disabled={isRunning} onClose={onClose}
      step={!result && (isChoosing ? t("1 of 2 · choose a picture") : t("2 of 2 · ask"))} />
    {!result && isChoosing && <div class="dialog-body">
      <PicturePicker picked={picked} onPick={describe.setPicked}
        onUse={(choice) => { describe.setPicked(choice); describe.setChoosing(false); }} /></div>}
    {!result && !isChoosing && <PickedStrip describe={describe} />}
    {!result && !isChoosing && <AskForm config={presets.config} presets={presets.presets} presetId={presets.presetId}
      preset={presets.preset} onChoose={presets.choose} question={describe.question} onQuestion={describe.setQuestion}
      settings={describe.settings} onSettings={describe.changeSettings} presetName={presets.presetName}
      onPresetName={presets.setPresetName} onStartSaving={presets.startSaving} onSave={presets.save} onRemove={presets.remove}
      isRemoving={presets.isRemoving} onRemoving={presets.setRemoving} />}
    {result && <div class="dialog-body"><Result result={result} items={describe.items} onItems={describe.setItems}
      isRawShown={describe.isRawShown} onRawShown={describe.setRawShown} asked={describe.question} /></div>}
    <DescribeFoot describe={describe} phase={job && job.phase ? job.phase : null} onInsert={handleInsert} onClose={onClose} />
  </Dialog>;
}
