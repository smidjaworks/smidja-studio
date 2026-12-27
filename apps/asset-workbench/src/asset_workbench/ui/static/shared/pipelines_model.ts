// What the game place's pipelines tab (pipelines_table.tsx) and the pipeline dialog say of a
// ComfyUI preset: whose it is, what this ComfyUI lacks to run it, what an import did, and the
// rows a kind shows in order. Pure.

import { joined } from "../lib/format.js";
import { listText, t, tn, tw, w } from "../lib/i18n.js";
import { KINDS, becauseLine, kindOf } from "./pipeline_kind.js";
import type { PipelineKind } from "./pipeline_kind.js";

export type Workflow = Schema<"Workflow">;
export type Scope = Workflow["scope"];
type MissingValue = Schema<"MissingValue">;
type UnsetInput = Schema<"UnsetInput">;
// The ComfyUI check; `values` and `unset` are left out when it could not be asked. `unchecked` are the
// pipelines (by ref) whose own ComfyUI could not be asked, left out when nothing could.
export type Compat = {
  live: boolean; missing: Record<string, string[]>; values?: Record<string, MissingValue[]>;
  unset?: Record<string, UnsetInput[]>; unchecked?: string[];
};
// What keeps one preset from running: nodes and choices its ComfyUI lacks, inputs left empty.
export type Lacks = { nodes: ReadonlyArray<string>; values: ReadonlyArray<MissingValue>; unset: ReadonlyArray<UnsetInput> };
export type WorkflowCheck = Schema<"WorkflowCheck">;

// The pipeline `ref` names: by its ref, or by the bare name one was saved under before scopes were.
export const workflowOf = (workflows: ReadonlyArray<Workflow>, ref: string | null | undefined): Workflow | undefined =>
  (ref ? workflows.find((workflow) => workflow.ref === ref || workflow.name === ref) : undefined);

// Marked words, drawn with tw().
export const WHOSE: Record<Scope, { word: string; hint: string }> = {
  project: { word: w("this game"), hint: w("kept in this game's pipelines folder") },
  global: { word: w("everywhere"), hint: w("kept in your workflow folder, shared by every game") },
  starter: { word: w("starter"), hint: w("bundled with the workbench; add it to make it yours") },
};
const ORDER: Scope[] = ["project", "global", "starter"];

// "this ComfyUI lacks KSamplerX and juggernaut.safetensors (ckpt_name); the workflow gives nothing
// to model (KSampler)", or "" when nothing is in the way.
export function lacksLine({ nodes, values, unset }: Lacks): string {
  const all = [...nodes, ...values.map((value) => `${value.value} (${value.input})`)];
  const empty = unset.map((one) => `${one.input} (${one.class_type})`);
  return [all.length && t("this ComfyUI lacks {what}", { what: listText(all) }),
    empty.length && t("the workflow gives nothing to {what}", { what: listText(empty) })].filter(Boolean).join("; ");
}

// "imported wan.json into this game: a video pipeline, since it saves with VHS_VideoCombine",
// then what this ComfyUI lacks to run it (`check`, the import's answer), or that it could not be asked.
export function importedLine(workflow: Workflow, into: string, check: WorkflowCheck | null | undefined): string {
  const kind = kindOf(workflow.type);
  const said = { name: workflow.name, kind: tw(KINDS[kind].one), because: becauseLine(workflow) };
  const line = into === "project" ? t("imported {name} into this game: {kind}, since it {because}", said)
    : t("imported {name} everywhere: {kind}, since it {because}", said);
  if (!check) return line;
  if (!check.live) return `${line}. ${t("Not checked: ComfyUI is not reachable.")}`;
  const lacks = lacksLine({ nodes: check.missing, values: check.values, unset: check.unset });
  return lacks ? `${line}; ${lacks}.` : line;
}

export const lacksOf = (compat: Compat | null | undefined, workflow: Workflow): Lacks => ({
  nodes: (compat && compat.missing[workflow.ref]) || [],
  values: (compat && compat.values?.[workflow.ref]) || [],
  unset: (compat && compat.unset?.[workflow.ref]) || [],
});

// Whether the ComfyUI a preset runs on was asked what it has.
export const isChecked = (compat: Compat, workflow: Workflow): boolean =>
  (compat.unchecked ? !compat.unchecked.includes(workflow.ref) : compat.live);

export const isLacking = ({ nodes, values, unset }: Lacks): boolean => nodes.length + values.length + unset.length > 0;

// Whether that ComfyUI can run a preset as it is (false too while it is unknown).
export const runsHere = (compat: Compat | null | undefined, workflow: Workflow): boolean => {
  if (!compat || !isChecked(compat, workflow)) return false;
  return !isLacking(lacksOf(compat, workflow));
};

// A file is a model, a LoRA or such; anything else a setting this ComfyUI does not offer.
const isFile = (value: MissingValue) => /\.[a-z0-9]{2,12}$/i.test(value.value);

// What a preset lacks, in a word or two: its missing node, file or input when it is one, else the
// counts ("2 nodes · 1 file").
export function lacksWord({ nodes, values, unset }: Lacks): string {
  const files = values.filter(isFile).length, settings = values.length - files;
  return nodes.length + values.length + unset.length === 1
    ? (nodes[0] || values[0]?.value || unset[0].input)
    : joined(nodes.length && tn(nodes.length, "{n} node", "{n} nodes"), files && tn(files, "{n} file", "{n} files"),
      settings && tn(settings, "{n} setting", "{n} settings"), unset.length && tn(unset.length, "{n} input", "{n} inputs"));
}

// How many presets of each kind there are, the kinds with none left out.
export const kindCounts = (workflows: ReadonlyArray<Workflow>): Array<[string, number]> => Object.keys(KINDS)
  .map((kind): [string, number] => [kind, workflows.filter((workflow) => kindOf(workflow.type) === kind).length])
  .filter(([, count]) => count > 0);

// The presets of the kind shown, this game's first, then everywhere's, then the starters, by name.
export const shownWorkflows = (workflows: ReadonlyArray<Workflow>, only: "all" | PipelineKind | string): Workflow[] => workflows
  .filter((workflow) => only === "all" || kindOf(workflow.type) === only)
  .sort((a, b) => ORDER.indexOf(a.scope) - ORDER.indexOf(b.scope) || a.name.localeCompare(b.name));
