// The describe dialog's parts (describe_dialog.tsx): the question with its presets and settings,
// and the answer as lines to tick, each going to the anchor or to the rules.

import type { JSX } from "preact";
import { Check, Segmented } from "../../ui/toggles.js";
import { Select } from "../../ui/select.js";
import { TextArea, TextField } from "../../ui/fields.js";
import { IconStar } from "../../ui/icons.js";
import { ComfyOffline } from "../../shared/comfy_status.js";
import { describeOption } from "../../shared/pipeline_kind.js";
import { Chip, ChipGroup } from "../../ui/chip.js";
import { RemoveDialog } from "../../shared/remove_dialog.js";

export type DescribeState = Schema<"DescribeState">;
export type DescribePreset = Schema<"DescribePreset">;
export type Description = Schema<"Description">;
type Target = Description["items"][number]["target"];
// A line of the answer, with whether it is ticked.
export type AnswerLine = Description["items"][number] & { on: boolean };

const SHAPES: Segment[] = [["labelled", "labelled lines"], ["free", "free text"]];
const DETAILS: Segment[] = [["short", "short"], ["normal", "normal"], ["long", "long"]];
const TEMPERATURES = [0.2, 0.7, 1.0];
const TARGET_NAME: Record<Target, string> = { anchor: "to anchor", rules: "to rules" };

type FieldProps<T> = { label: string; value: T; options: ReadonlyArray<Segment>; onChange: (value: T) => void };

function Field<T>({ label, value, options, onChange }: FieldProps<T>): JSX.Element {
  return <div class="dsc-seg-field"><div class="dsc-lbl">{label}</div>
    <Segmented label={label} value={value} options={options} onChange={onChange} /></div>;
}

type ResultProps = {
  result: Description;
  items: AnswerLine[];
  onItems: (change: (now: AnswerLine[]) => AnswerLine[]) => void;
  isRawShown: boolean;
  onRawShown: (shown: boolean) => void;
  asked: string;
};

export function Result({ result, items, onItems, isRawShown, onRawShown, asked }: ResultProps): JSX.Element {
  const change = (index: number, patch: Partial<AnswerLine>) =>
    onItems((now) => now.map((item, i) => (i === index ? { ...item, ...patch } : item)));
  return <div class="dsc-result">
    <div class="dsc-asked hint">asked: “{asked.length > 120 ? asked.slice(0, 120) + "…" : asked}”</div>
    {result.prose && <p class="note-warn" role="note">note: the model answered in prose, so it is shown as one block.
      Tick what you want, or ask again with “labelled lines”.</p>}
    {items.length === 0 && <p class="hint">the model answered with nothing; ask again</p>}
    {items.map((item, i) => <div class="dsc-row" key={i}>
      <Check checked={item.on} ariaLabel={"use " + item.label}
        onChange={(event) => change(i, { on: (event.currentTarget as HTMLInputElement).checked })} />
      <span class="dsc-key">{item.label}</span>
      <TextArea bare className="dsc-val" rows="2" label={item.label} value={item.text}
        onInput={(event) => change(i, { text: event.currentTarget.value })} />
      <Chip on={item.target === "rules"} title="where this line goes"
        onClick={() => change(i, { target: item.target === "rules" ? "anchor" : "rules" })}>{TARGET_NAME[item.target]}</Chip>
    </div>)}
    <button type="button" class="btn text small" onClick={() => onRawShown(!isRawShown)}>{isRawShown ? "hide" : "show"} raw text</button>
    {isRawShown && <pre class="dsc-raw">{result.raw}</pre>}
  </div>;
}

type PresetActionsProps = {
  question: string;
  preset: DescribePreset | null;
  presetName: string | null;
  onPresetName: (name: string | null) => void;
  onStartSaving: () => void;
  onSave: () => void;
  onRemove: () => void;
  onAskRemove: () => void;
};

// Under the question: save it as a preset (then its name), and reset or remove the one chosen.
function PresetActions({ question, preset, presetName, onPresetName, onStartSaving, onSave, onRemove, onAskRemove }: PresetActionsProps): JSX.Element {
  if (presetName === null) {
    return <div class="actions">
      <button type="button" class="btn tonal small" disabled={!question.trim()} onClick={onStartSaving}>save as preset…</button>
      {preset && ((!preset.builtin) || preset.edited) && <button type="button" class="btn text small"
        onClick={() => (preset.builtin ? onRemove() : onAskRemove())}>
        {preset.builtin ? "reset preset" : "remove preset…"}</button>}
    </div>;
  }
  return <div class="actions">
    <TextField bare label="preset name" placeholder="name this question" value={presetName} maxLength={60}
      autoFocus onInput={(event) => onPresetName(event.currentTarget.value)} onEnter={onSave}
      onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); onPresetName(null); } }} />
    <button type="button" class="btn text small" onClick={() => onPresetName(null)}>cancel</button>
    <button type="button" class="btn filled small" disabled={!presetName.trim()} onClick={onSave}>save preset</button>
  </div>;
}

// The question's settings: the shape of the answer, its detail and its temperature.
export type AskSettings = { shape: string; detail: string; temperature: number; workflow: string };

type AskFormProps = Omit<PresetActionsProps, "onAskRemove"> & {
  config: DescribeState | null;
  presets: DescribePreset[];
  presetId: string;
  onChoose: (preset: DescribePreset | undefined) => void;
  onQuestion: (question: string) => void;
  settings: AskSettings;
  onSettings: (change: Partial<AskSettings>) => void;
  isRemoving: boolean;
  onRemoving: (removing: boolean) => void;
};

// The second screen: what to look for, from a preset or typed, and how to answer.
export function AskForm(props: AskFormProps): JSX.Element {
  const { config, presets, presetId, preset, question, settings, onChoose, onQuestion, onSettings, isRemoving, onRemoving } = props;
  const isWithoutPipeline = !!config && !config.workflow;
  return <div class="dialog-body dsc-form">
    <ComfyOffline what="describing" />
    <div class="dsc-ask">
      <div class="dsc-lbl">start from</div>
      <ChipGroup className="tag-row" label="question presets" value={presetId}
        onChange={(id) => onChoose(presets.find((p) => p.id === id))}
        options={presets.map((p): [string, JSX.Element | string] => [p.id, p.builtin ? p.name : <><IconStar size="xs" filled /> {p.name}</>])} />
      <TextArea label="what should it look for?" rows="6" value={question} onInput={(event) => onQuestion(event.currentTarget.value)} />
      <PresetActions {...props} onAskRemove={() => onRemoving(true)} />
      {isRemoving && preset && <RemoveDialog what={`the preset “${preset.name}”`} kind="preset"
        stays="The question goes from the presets of every game; answers already given stay."
        onConfirm={props.onRemove} onClose={() => onRemoving(false)} />}
      <p class="hint">Your words go to the model as written. With “labelled lines” it is also asked to
        answer as <code>label: text</code> lines, which become the ticks on the next screen.</p>
      <div class="dsc-opts">
        <Field label="answer shape" value={settings.shape} options={SHAPES} onChange={(shape) => onSettings({ shape })} />
        <Field label="detail" value={settings.detail} options={DETAILS} onChange={(detail) => onSettings({ detail })} />
        <Field label="temperature" value={settings.temperature}
          options={TEMPERATURES.map((value): Segment => [value, String(value)])} onChange={(temperature) => onSettings({ temperature })} />
      </div>
      {config && config.workflows.length > 1 && <Select label="describe pipeline" value={settings.workflow}
        options={config.workflows.map(describeOption)} onChange={(event) => onSettings({ workflow: event.currentTarget.value })} />}
      {isWithoutPipeline && <p class="note-warn" role="alert">No describe pipeline is set up. Import a workflow with a
        Generate Text node from the pipeline step, or use the bundled starter.</p>}
    </div>
  </div>;
}
