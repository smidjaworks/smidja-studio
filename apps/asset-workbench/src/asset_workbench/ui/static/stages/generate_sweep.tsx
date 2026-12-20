// "Sweep", a fold of the render step (canvas D3 A2): renders the same prompts with the same seeds
// over a few values of one or two numeric settings (CFG 3, 5, 7), so the gallery can lay them out
// side by side. Each combination is an ordinary render in the line; the page only builds the axes.
// Seed is not an axis: every cell draws the same seeds, which is what makes the cells comparable.
// The axes are the page's (`axes`, `onAxes`), so the folded line can say what varies.

import type { JSX } from "preact";
import { SelectBox } from "../ui/select.js";
import { TextField } from "../ui/fields.js";
import { useBanner } from "../ui/banner.js";
import * as api from "../lib/api.js";
import { paramKind, sweepable } from "../shared/param_kinds.js";
import { useAnswer } from "../lib/hooks.js";
import { t, tn } from "../lib/i18n.js";
import { UNITS } from "../shared/pipeline_kind.js";
import type { Unit } from "../shared/pipeline_kind.js";

type Field = Schema<"RenderField">;
export type SweepAxis = Schema<"SweepAxis">;
// One axis as the fold holds it: the setting (`node::widget`), its name, and the values as typed.
export type AxisDraft = { key: string; label: string; text: string };

export const MAX_AXES = 2;
export const MAX_VALUES = 8;
export const MAX_CELLS = 48;
export const NO_SWEEP: AxisDraft[] = [{ key: "", label: "", text: "" }];
const SEEDS = new Set(["seed", "noise_seed"]);

// "3, 5, 7" -> [3, 5, 7]; anything that is not a number is dropped, repeats are kept once.
function parseValues(text: string, kind?: string): number[] {
  const out: number[] = [];
  for (const part of String(text || "").split(/[,\s]+/)) {
    if (part === "" || Number.isNaN(Number(part))) continue;
    const value = (paramKind(kind).number || Number)(Number(part));
    if (!out.includes(value)) out.push(value);
  }
  return out.slice(0, MAX_VALUES);
}

const keyOf = (field: Field): string => `${field.node}::${field.widget}`;

// The sweep fold's one line: "off", or what varies ("cfg 3, 5, 7 × steps 20, 30").
export function sweepSummary(axes: ReadonlyArray<AxisDraft>): { summary: string; changed: boolean } {
  const set = axes.filter((axis) => axis.key && axis.label);
  if (set.length === 0) return { summary: "off", changed: false };
  const said = set.map((axis) => `${axis.label} ${parseValues(axis.text).join(", ") || "…"}`).join(" × ");
  return { summary: said, changed: true };
}

type SweepPlan = { complete: SweepAxis[]; cells: number; problem: string };

// The axes that are ready, how many combinations they make, and what is wrong while it cannot run.
function planOf(axes: ReadonlyArray<AxisDraft>, byKey: Record<string, Field>): SweepPlan {
  const built = axes.map((axis) => {
    const field = byKey[axis.key];
    return field && { node: field.node, widget: field.widget, label: field.label, values: parseValues(axis.text, field.kind) };
  });
  const complete = built.filter((axis): axis is SweepAxis & { label: string } => !!axis && axis.values.length >= 2);
  const cells = complete.reduce((count, axis) => count * axis.values.length, 1);
  const problem = complete.length === 0 ? t("pick a setting and two or more values")
    : complete.length < axes.length ? t("give every setting two or more values")
    : cells > MAX_CELLS ? t("at most {n} combinations", { n: MAX_CELLS }) : "";
  return { complete, cells, problem };
}

// The settings a sweep can vary, read only while the fold is open.
function useSweepFields(pipeline: string | null | undefined, isOpen: boolean): Field[] {
  const showBanner = useBanner();
  const [fields] = useAnswer(() => (isOpen && pipeline
    ? api.generate.params(pipeline).then((answer) => answer.fields.filter((field) => sweepable(field.kind) && !SEEDS.has(field.widget)))
    : null), [isOpen, pipeline], { initial: [], onError: (error) => showBanner.error(error) });
  return fields ?? [];
}

type AxisRowProps = {
  axis: AxisDraft;
  index: number;
  axes: ReadonlyArray<AxisDraft>;
  fields: Field[];
  onSetting: (key: string) => void;
  onText: (text: string) => void;
  onRemove: () => void;
};

function AxisRow({ axis, index, axes, fields, onSetting, onText, onRemove }: AxisRowProps): JSX.Element {
  const choices = fields.filter((field) => keyOf(field) === axis.key || !axes.some((other) => other.key === keyOf(field)))
    .map((field): Choice => [keyOf(field), field.label]);
  return <div class="char-line row gap-10">
    <span class="knob-label">{index === 0 ? t("vary") : t("and")}</span>
    <div class="char-pick"><SelectBox label={t("sweep setting {n}", { n: index + 1 })} value={axis.key}
      onChange={(event) => onSetting(event.currentTarget.value)}
      options={[["", t("choose…")], ...choices]} /></div>
    <TextField label={t("sweep values {n}", { n: index + 1 })} value={axis.text} placeholder="3, 5, 7"
      onInput={(event) => onText(event.currentTarget.value)} />
    {index === 1 && <button type="button" class="btn text small" onClick={onRemove}>{t("remove")}</button>}
  </div>;
}

type SweepPanelProps = {
  pipeline: string | null | undefined;
  open: boolean;
  axes: AxisDraft[];
  onAxes: (axes: AxisDraft[]) => void;
  renders: number;
  unit?: Unit;
  disabled: boolean;
  onSweep: (axes: SweepAxis[]) => void;
};

// `onSweep(axes)` runs it; `renders` is what one cell makes, for the cost line. The pipeline's
// settings are read only while the fold is open (`open`).
export function SweepPanel({ pipeline, open, axes, onAxes, renders, unit = UNITS.image, disabled, onSweep }: SweepPanelProps): JSX.Element {
  const fields = useSweepFields(pipeline, open);
  const byKey = Object.fromEntries(fields.map((field) => [keyOf(field), field]));
  const { complete, cells, problem } = planOf(axes, byKey);
  const setAxis = (at: number, change: Partial<AxisDraft>) => onAxes(axes.map((axis, i) => (i === at ? { ...axis, ...change } : axis)));
  const chooseSetting = (at: number, key: string) => setAxis(at, { key, label: byKey[key] ? byKey[key].label : "" });

  return <div class="sweep-bar stack gap-8">
    <span class="hint">{t("the same seeds over a few values of CFG, steps…")}</span>
    {axes.map((axis, i) => <AxisRow key={i} axis={axis} index={i} axes={axes} fields={fields}
      onSetting={(key) => chooseSetting(i, key)} onText={(text) => setAxis(i, { text })} onRemove={() => onAxes(axes.slice(0, 1))} />)}
    <div class="char-line row gap-10">
      {axes.length < MAX_AXES && <button type="button" class="btn text small"
        onClick={() => onAxes([...axes, { key: "", label: "", text: "" }])}>{t("+ second setting")}</button>}
      {(axes.length > 1 || axes[0].key || axes[0].text) && <button type="button" class="btn text small"
        onClick={() => onAxes(NO_SWEEP)}>{t("clear")}</button>}
      <span class="grow"></span>
      <span class="hint">{problem || `${tn(cells, "{n} combination", "{n} combinations")} × ${unit.count(renders)} = ${tn(cells * renders, "{n} render", "{n} renders")} · ${t("same seeds in each")}`}</span>
      <button type="button" class="btn filled" disabled={disabled || !!problem}
        onClick={() => onSweep(complete)}>{problem ? t("sweep") : t("sweep {n}", { n: cells })}</button>
    </div>
  </div>;
}
