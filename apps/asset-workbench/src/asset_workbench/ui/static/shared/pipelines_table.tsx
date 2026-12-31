// The game place's pipelines tab (canvas 2026-10-24, 4A): every ComfyUI preset the open game can
// use, a row each, in one table. "whose" says in words whether it is this game's (its pipelines/
// folder), everywhere's (the workflow folder in settings › comfyui) or a starter (bundled,
// read-only); "used for" which step picks it. Here a preset is imported, copied between this game
// and everywhere, given its kind by hand and removed, and, with more than one ComfyUI saved, told
// which it runs on; generate's pipeline step only chooses.
// What it says of a preset is pipelines_model.ts's.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented, counted } from "../ui/toggles.js";
import { SelectBox } from "../ui/select.js";
import { IconComfy, IconPlus } from "../ui/icons.js";
import { FolderField, useFolder } from "./folder_browser.js";
import { KINDS, KindTag, PipelineIcon, kindName, kindOf } from "./pipeline_kind.js";
import { StarterCredit } from "./starter_credit.js";
import { RemoveDialog } from "./remove_dialog.js";
import { useCompat, useWorkflowList } from "./edit_workflows.js";
import { EmptyState, Loading } from "../ui/empty.js";
import { RunsOnSelect, useSetHost } from "./host_select.js";
import { WHOSE, importedLine, isChecked, isLacking, kindCounts, lacksLine, lacksOf, lacksWord, runsHere, shownWorkflows } from "./pipelines_model.js";
import type { Compat, Scope, Workflow, WorkflowCheck } from "./pipelines_model.js";
import { useComfyHosts } from "../state/comfy_hosts.js";
import { t, tw } from "../lib/i18n.js";

export { WHOSE, runsHere } from "./pipelines_model.js";

type PresetProps = { compat: Compat | null; wf: Workflow };

// The badge for a preset this ComfyUI cannot run, or nothing: its missing node, file or input when
// it is one, else the counts ("missing 2 nodes · 1 file").
export function LacksBadge({ compat, wf }: PresetProps): JSX.Element | null {
  const lacks = lacksOf(compat, wf);
  if (!isLacking(lacks)) return null;
  return <span class="badge warn" title={lacksLine(lacks)}>{t("missing {what}", { what: lacksWord(lacks) })}</span>;
}

// What the ComfyUI check says about one preset, in a cell.
function NodesCell({ compat, wf }: PresetProps): JSX.Element | null {
  if (compat === null) return <span class="hint">{t("checking…")}</span>;
  if (!isChecked(compat, wf)) return <span class="hint" title={t("ComfyUI is not reachable")}>{t("not checked")}</span>;
  return runsHere(compat, wf)
    ? <span class="hint">{t("all {n} nodes", { n: wf.class_types.length })}</span>
    : <LacksBadge compat={compat} wf={wf} />;
}

type PipelinesOptions = { current?: string | null; onCleared?: (() => void) | null; onChanged?: (() => void) | null };

// The presets and the ComfyUI check of them, and what changes them: import, copy, remove, kind.
// `onChanged()` after each, for whoever holds the list too; `onCopied()` after an import or a copy is kept.
function usePipelines({ current, onCleared, onChanged, onCopied }: PipelinesOptions & { onCopied: () => void }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useWorkflowList();
  const compat = useCompat(workflows);
  const copy = (path: string, scope: string, line: (workflow: Workflow, check: WorkflowCheck) => string) =>
    api.generate.importWorkflow(path, scope).then((data) => {
      setWorkflows(data.workflows);
      if (onChanged) onChanged();
      onCopied();
      const check = data.check;
      // A pipeline this ComfyUI cannot run is still kept; the toast warns until it is read.
      (check && check.live && (check.missing.length || check.values.length || check.unset.length) ? showBanner.warn : showBanner)(line(data.imported, check));
    }).catch((error) => showBanner.error(error));
  const remove = (wf: Workflow) => api.generate.removeWorkflow(wf.ref).then((data) => {
    setWorkflows(data.workflows);
    if (onChanged) onChanged();
    if (current && data.pipeline == null && onCleared) onCleared();
    showBanner.done(t("removed {name}", { name: wf.name }));
  }).catch((error) => showBanner.error(error));
  const setKind = (wf: Workflow, kind: string) => api.generate.setKind(wf.ref, (kind || null) as string).then((data) => {
    setWorkflows(data.workflows);
    if (onChanged) onChanged();
    showBanner(kind ? t("{name} is treated as {kind} now", { name: wf.name, kind: kindName(kind) })
      : t("{name} is back to its guess, {kind}", { name: wf.name, kind: kindName(data.workflow.type) }));
  }).catch((error) => showBanner.error(error));
  const setHost = useSetHost((listed) => { setWorkflows(listed); if (onChanged) onChanged(); });
  return { workflows, compat, copy, remove, setKind, setHost };
}

type Pipelines = ReturnType<typeof usePipelines>;

type ToolsProps = {
  workflows: Workflow[]; only: string; onOnly: (only: string) => void; into: string; onInto: (into: string) => void;
  isImporting: boolean; onImport: () => void;
};

// Which kind is shown, where an import goes, and the import button.
function PipelinesTools({ workflows, only, onOnly, into, onInto, isImporting, onImport }: ToolsProps): JSX.Element {
  const counts = kindCounts(workflows);
  return <div class="game-tab-tools row gap-10">
    {counts.length > 1 && <Segmented className="pkinds" label={t("show")} value={only} onChange={onOnly}
      options={[["all", workflows.length] as [string, number], ...counts].map(([kind, count]) => ({ value: kind, className: kind === "all" ? "" : "k-" + kind,
        label: counted(kind === "all" ? t("all") : kindName(kind), count) }))} />}
    <span class="grow"></span>
    <span class="hint">{t("import into")}</span>
    <Segmented label={t("import into")} value={into} onChange={onInto}
      options={[{ value: "project", label: t("this game") }, { value: "global", label: t("everywhere") }]} />
    <button type="button" class="btn filled small" onClick={onImport}>
      <IconPlus size="sm" /> {isImporting ? t("cancel import") : t("import workflow…")}</button>
  </div>;
}

type ActionsProps = { wf: Workflow; has: (scope: Scope, name: string) => boolean; pipelines: Pipelines; onRemove: () => void };

// A row's copies to the other scopes, its kind by hand and its remove.
function PipelineActions({ wf, has, pipelines, onRemove }: ActionsProps): JSX.Element {
  const copyTo = (scope: Scope) => pipelines.copy(wf.path, scope, () => (scope === "project" ? t("copied {name} into this game", { name: wf.name }) : t("copied {name} everywhere", { name: wf.name })));
  return <td><div class="pipes-actions">
    {wf.scope !== "project" && !has("project", wf.name) && <button type="button" class="btn text small"
      onClick={() => copyTo("project")}>{wf.scope === "starter" ? t("add to this game") : t("copy into this game")}</button>}
    {wf.scope !== "global" && !has("global", wf.name) && <button type="button" class="btn text small"
      onClick={() => copyTo("global")}>{wf.scope === "starter" ? t("add everywhere") : t("copy everywhere")}</button>}
    {wf.scope !== "starter" && <SelectBox label={t("treat {name} as", { name: wf.name })} value={wf.set_by_hand ? wf.type : ""}
      options={[["", t("{kind} (the guess)", { kind: kindName(wf.guessed) })] as Choice, ...Object.keys(KINDS).map((kind): Choice => [kind, kindName(kind)])]}
      onChange={(event) => pipelines.setKind(wf, event.currentTarget.value)} />}
    {wf.scope !== "starter" && <button type="button" class="btn text small danger"
      onClick={onRemove}>{t("remove…")}</button>}
  </div></td>;
}

type RowProps = ActionsProps & { compat: Compat | null; current?: string | null; hasHosts: boolean };

// One preset: its name and kind, whose it is, whether this ComfyUI runs it, what uses it.
function PipelineRow({ wf, compat, current, hasHosts, ...actions }: RowProps): JSX.Element {
  const usedFor = wf.ref === current ? <>{t("generate")} <span class="hint">{t("(chosen)")}</span></>
    : kindOf(wf.type) === "text" ? t("describe") : <span class="hint">–</span>;
  return <tr class={wf.ref === current ? "on" : ""}>
    <th scope="row"><span class="pipes-name">
      <span class={"p-icon k-" + kindOf(wf.type)}><PipelineIcon type={wf.type} /></span>
      <span title={wf.path}>{wf.name}</span></span></th>
    <td><KindTag type={wf.type} /></td>
    <td><span class={"whose whose-" + wf.scope} title={tw(WHOSE[wf.scope].hint)}>{tw(WHOSE[wf.scope].word)}</span></td>
    {hasHosts && <td><RunsOnSelect workflow={wf} onHost={(host) => actions.pipelines.setHost(wf, host)} /></td>}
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
  const hasHosts = useComfyHosts().hosts.length > 0;
  return <><table class="disk-table pipes-table" aria-label={t("pipelines")}>
      <thead><tr>
        <th scope="col">{t("pipeline")}</th><th scope="col">{t("kind")}</th><th scope="col">{t("whose")}</th>
        {hasHosts && <th scope="col">{t("runs on")}</th>}<th scope="col">{hasHosts ? t("it has the nodes") : t("ComfyUI has it")}</th><th scope="col">{t("used for")}</th><th scope="col"><span class="sr-only">{t("actions")}</span></th>
      </tr></thead>
      <tbody>
        {rows.map((wf) => <PipelineRow key={wf.ref} wf={wf} compat={pipelines.compat} current={current} has={has} hasHosts={hasHosts}
          pipelines={pipelines} onRemove={() => onRemove(wf)} />)}
      </tbody>
    </table>
    <p class="hint disk-note">{t("this game: its pipelines/ folder · everywhere: the workflow folder in settings › comfyui · starters: come with the workbench, read-only. Generate's pipeline step chooses among them.")} <StarterCredit /></p></>;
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
  if (workflows === null) return <Loading>{t("reading the pipelines…")}</Loading>;
  const rows = shownWorkflows(workflows, only);
  const importFile = (path: string) => pipelines.copy(path, into, (wf, check) => importedLine(wf, into, check));
  return <div class="game-tab stack">
    <PipelinesTools workflows={workflows} only={only} onOnly={setOnly} into={into} onInto={setInto} isImporting={isImporting}
      onImport={() => setImporting(!isImporting)} />
    {isImporting && <div class="pipes-import">
      <FolderField folder={folder} open onFile={importFile} onEnter={(path) => path.trim() && importFile(path.trim())} />
      <button type="button" class="btn tonal" disabled={!folder.path.trim()} onClick={() => importFile(folder.path.trim())}>{t("import")}</button>
    </div>}
    {rows.length === 0
      ? <EmptyState inline icon={IconComfy} title={only === "all" ? t("no pipelines yet") : t("no {kind} pipelines yet", { kind: kindName(only) })}>{t("Import a ComfyUI workflow.")}</EmptyState>
      : <PipelinesTable rows={rows} workflows={workflows} pipelines={pipelines} current={current} onRemove={setRemoving} />}
    {removing && <RemoveDialog what={removing.name} kind={t("pipeline")}
      stays={t("Renders made with it stay.")} onConfirm={() => pipelines.remove(removing)} onClose={() => setRemoving(null)} />}
  </div>;
}
