// The game place's pipelines tab (canvas 2026-10-24, 4A): every ComfyUI preset the open game can
// use, a row each, in one table. "whose" says in words whether it is this game's (its pipelines/
// folder), everywhere's (the workflow folder in settings › comfyui) or a starter (bundled,
// read-only); "used for" which step picks it. Here a preset is imported, copied between this game
// and everywhere, given its kind by hand and removed; generate's pipeline step only chooses.
// What it says of a preset is pipelines_model.ts's.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { IconComfy, IconImage, IconPlus } from "../ui/icons.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { KINDS, KindTag, PipelineIcon, kindOf } from "./pipeline_kind.js";
import { RemoveDialog } from "./remove_dialog.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { WHOSE, importedLine, kindCounts, lacksLine, lacksOf, lacksWord, runsHere, shownWorkflows } from "./pipelines_model.js";
import type { Compat, Scope, Workflow, WorkflowCheck } from "./pipelines_model.js";

export { WHOSE, lacksLine, runsHere } from "./pipelines_model.js";

type PresetProps = { compat: Compat | null; wf: Workflow };

// The badge for a preset this ComfyUI cannot run, or nothing: its missing node or file when it
// is one, else the counts ("missing 2 nodes · 1 file").
export function LacksBadge({ compat, wf }: PresetProps): JSX.Element | null {
  const { nodes, values } = lacksOf(compat, wf);
  if (!nodes.length && !values.length) return null;
  return <span class="badge warn" title={lacksLine(nodes, values)}>missing {lacksWord(nodes, values)}</span>;
}

// What the ComfyUI check says about one preset, in a cell.
function NodesCell({ compat, wf }: PresetProps): JSX.Element | null {
  if (compat === null) return <span class="hint">checking…</span>;
  if (!compat.live) return <span class="hint" title="ComfyUI is not reachable">not checked</span>;
  return runsHere(compat, wf)
    ? <span class="hint">all {wf.class_types.length} nodes</span>
    : <LacksBadge compat={compat} wf={wf} />;
}

type PipelinesOptions = { current?: string | null; onCleared?: (() => void) | null; onChanged?: (() => void) | null };

// The presets and the ComfyUI check of them, and what changes them: import, copy, remove, kind.
// `onCopied()` after an import or a copy is kept.
function usePipelines({ current, onCleared, onChanged, onCopied }: PipelinesOptions & { onCopied: () => void }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState<Workflow[] | null>(null);
  const [compat, setCompat] = useState<Compat | null>(null);
  useEffect(() => { api.generate.workflows().then((data) => setWorkflows(data.workflows)).catch((error) => showBanner.error(error)); }, []);
  useEffect(() => {
    if (workflows === null) return;
    api.generate.compat().then(setCompat).catch(() => setCompat({ live: false, missing: {} }));
  }, [workflows && workflows.length]);
  const copy = (path: string, scope: string, line: (workflow: Workflow, check: WorkflowCheck) => string) =>
    api.generate.importWorkflow(path, scope).then((data) => {
      setWorkflows(data.workflows);
      onCopied();
      const check = data.check;
      // A pipeline this ComfyUI cannot run is still kept; the toast warns until it is read.
      (check && check.live && (check.missing.length || check.values.length) ? showBanner.warn : showBanner)(line(data.imported, check));
    }).catch((error) => showBanner.error(error));
  const remove = (wf: Workflow) => api.generate.removeWorkflow(wf.ref).then((data) => {
    setWorkflows(data.workflows);
    if (current && data.pipeline == null && onCleared) onCleared();
    showBanner.done(`removed ${wf.name}`);
  }).catch((error) => showBanner.error(error));
  const setKind = (wf: Workflow, kind: string) => api.generate.setKind(wf.ref, (kind || null) as string).then((data) => {
    setWorkflows(data.workflows);
    if (onChanged) onChanged();
    showBanner(kind ? `${wf.name} is treated as ${kind} now` : `${wf.name} is back to its guess, ${data.workflow.type}`);
  }).catch((error) => showBanner.error(error));
  return { workflows, compat, copy, remove, setKind };
}

type Pipelines = ReturnType<typeof usePipelines>;

type ToolsProps = {
  workflows: Workflow[]; only: string; onOnly: (only: string) => void; into: string; onInto: (into: string) => void;
  isImporting: boolean; onImport: () => void;
};

// Which kind is shown, where an import goes, and the import button.
function PipelinesTools({ workflows, only, onOnly, into, onInto, isImporting, onImport }: ToolsProps): JSX.Element {
  const counts = kindCounts(workflows);
  return <div class="game-tab-tools">
    {counts.length > 1 && <Segmented className="pkinds" label="show" value={only} onChange={onOnly}
      options={[["all", workflows.length] as [string, number], ...counts].map(([kind, count]) => ({ value: kind, className: kind === "all" ? "" : "k-" + kind,
        label: <>{kind} <span class="mono">{count}</span></> }))} />}
    <span class="grow"></span>
    <span class="hint">import into</span>
    <Segmented label="import into" value={into} onChange={onInto}
      options={[{ value: "project", label: "this game" }, { value: "global", label: "everywhere" }]} />
    <button type="button" class="btn filled small" onClick={onImport}>
      <IconPlus size="sm" /> {isImporting ? "cancel import" : "import workflow…"}</button>
  </div>;
}

type ActionsProps = { wf: Workflow; has: (scope: Scope, name: string) => boolean; pipelines: Pipelines; onRemove: () => void };

// A row's copies to the other scopes, its kind by hand and its remove.
function PipelineActions({ wf, has, pipelines, onRemove }: ActionsProps): JSX.Element {
  const copyTo = (scope: Scope) => pipelines.copy(wf.path, scope, () => `copied ${wf.name} ${scope === "project" ? "into this game" : "everywhere"}`);
  return <td class="pipes-actions">
    {wf.scope !== "project" && !has("project", wf.name) && <button type="button" class="btn text small"
      onClick={() => copyTo("project")}>{wf.scope === "starter" ? "add to this game" : "copy into this game"}</button>}
    {wf.scope !== "global" && !has("global", wf.name) && <button type="button" class="btn text small"
      onClick={() => copyTo("global")}>{wf.scope === "starter" ? "add everywhere" : "copy everywhere"}</button>}
    {wf.scope !== "starter" && <SelectBox label={`treat ${wf.name} as`} value={wf.set_by_hand ? wf.type : ""}
      options={[["", `${wf.guessed} (the guess)`] as Choice, ...Object.keys(KINDS).map((kind): Choice => [kind, kind])]}
      onChange={(event) => pipelines.setKind(wf, event.currentTarget.value)} />}
    {wf.scope !== "starter" && <button type="button" class="btn text small danger-text"
      onClick={onRemove}>remove…</button>}
  </td>;
}

type RowProps = ActionsProps & { compat: Compat | null; current?: string | null };

// One preset: its name and kind, whose it is, whether this ComfyUI runs it, what uses it.
function PipelineRow({ wf, compat, current, ...actions }: RowProps): JSX.Element {
  const usedFor = wf.ref === current ? <>generate <span class="hint">(chosen)</span></>
    : kindOf(wf.type) === "text" ? "describe" : <span class="hint">–</span>;
  return <tr class={wf.ref === current ? "on" : ""}>
    <th scope="row"><span class="pipes-name">
      <span class={"p-icon k-" + kindOf(wf.type)}><PipelineIcon type={wf.type} /></span>
      <span title={wf.path}>{wf.name}</span></span></th>
    <td><KindTag type={wf.type} /></td>
    <td><span class={"whose whose-" + wf.scope} title={WHOSE[wf.scope].hint}>{WHOSE[wf.scope].word}</span></td>
    <td><NodesCell compat={compat} wf={wf} /></td>
    <td>{usedFor}</td>
    <PipelineActions wf={wf} {...actions} />
  </tr>;
}

type TableProps = { rows: Workflow[]; workflows: Workflow[]; pipelines: Pipelines; current?: string | null; onRemove: (wf: Workflow) => void };

// The table of presets, and the note on whose is whose.
function PipelinesTable({ rows, workflows, pipelines, current, onRemove }: TableProps): JSX.Element {
  // A preset already in the other scope under the same name is not offered there again.
  const has = (scope: Scope, name: string) => workflows.some((workflow) => workflow.scope === scope && workflow.name === name);
  return <><table class="disk-table pipes-table" aria-label="pipelines">
      <thead><tr>
        <th scope="col">pipeline</th><th scope="col">kind</th><th scope="col">whose</th>
        <th scope="col">ComfyUI has it</th><th scope="col">used for</th><th scope="col"><span class="sr-only">actions</span></th>
      </tr></thead>
      <tbody>
        {rows.map((wf) => <PipelineRow key={wf.ref} wf={wf} compat={pipelines.compat} current={current} has={has}
          pipelines={pipelines} onRemove={() => onRemove(wf)} />)}
      </tbody>
    </table>
    <p class="hint disk-note">this game: its pipelines/ folder · everywhere: the workflow folder in settings › comfyui ·
      starters: come with the workbench, read-only. Generate's pipeline step chooses among them.</p></>;
}

// `current` is the ref generate uses; `onCleared()` when removing it dropped the choice;
// `onChanged()` after anything that changes what a step shows (a kind set by hand).
export function PipelinesTab({ current, onCleared, onChanged }: PipelinesOptions): JSX.Element {
  const [isImporting, setImporting] = useState(false);
  const pipelines = usePipelines({ current, onCleared, onChanged, onCopied: () => setImporting(false) });
  const [only, setOnly] = useState("all");
  const [into, setInto] = useState("project");
  const [removing, setRemoving] = useState<Workflow | null>(null);
  const folder = useFolder("workflow");
  const workflows = pipelines.workflows;
  if (workflows === null) return <Loading>reading the pipelines…</Loading>;
  const rows = shownWorkflows(workflows, only);
  const importFile = (path: string) => pipelines.copy(path, into, (wf, check) => importedLine(wf, into, check));
  return <div class="game-tab">
    <PipelinesTools workflows={workflows} only={only} onOnly={setOnly} into={into} onInto={setInto} isImporting={isImporting}
      onImport={() => { if (isImporting) setImporting(false); else { setImporting(true); folder.browse(); } }} />
    {isImporting && <div class="pipes-import">
      <FolderField folder={folder} open fileIcon={IconImage} onFile={importFile} empty="no subfolders or workflows here" />
    </div>}
    {rows.length === 0
      ? <EmptyState inline icon={IconComfy} title={`no ${only === "all" ? "" : only + " "}pipelines yet`}>Import a
          ComfyUI workflow.</EmptyState>
      : <PipelinesTable rows={rows} workflows={workflows} pipelines={pipelines} current={current} onRemove={setRemoving} />}
    {removing && <RemoveDialog what={removing.name} kind="pipeline"
      stays="Renders made with it stay." onConfirm={() => pipelines.remove(removing)} onClose={() => setRemoving(null)} />}
  </div>;
}
