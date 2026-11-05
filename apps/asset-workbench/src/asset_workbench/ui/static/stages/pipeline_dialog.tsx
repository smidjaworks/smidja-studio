// The pipeline dialog: the ComfyUI presets the game can render with -- this game's,
// everywhere's and the bundled starters -- as one lean list (canvas 2026-10-24, C). The one
// in use stands first; the rest are grouped by what they make, each row named by its model
// and task (the server's `title`) over its file name, what it needs and whether ComfyUI has
// its nodes, with where it is kept on the right. A filter narrows by name, model, kind or
// place. Text pipelines describe pictures and are chosen in the describe dialogs, so they
// are left out. Picking a row and pressing "use" (or double-clicking it) hands its ref
// (scope:name) up; the page saves it with the game. Importing, copying, setting a kind and
// removing are the game place's pipelines tab: "manage pipelines…" goes there.

import type { JSX } from "preact";
import { useEffect, useState } from "../vendor/hooks.module.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { TextField } from "../ui/fields.js";
import { KINDS, PipelineIcon, kindOf, makesLine } from "../shared/pipeline_kind.js";
import type { PipelineKind } from "../shared/pipeline_kind.js";
import { LacksBadge, WHOSE, runsHere } from "../shared/pipelines_table.js";
import type { Compat, Workflow } from "../shared/pipelines_model.js";
import { t, tn, tw } from "../lib/i18n.js";

// The kinds the dialog offers, in the order its groups come.
const OFFERED: PipelineKind[] = ["image", "video", "audio"];

type Group = { key: string; kind?: PipelineKind; rows: Workflow[] };

// What a row's second line says about the ComfyUI check: nothing until it answers.
function nodesLine(compat: Compat | null, workflow: Workflow): string {
  return runsHere(compat, workflow) ? tn(workflow.class_types.length, "{n} node, all here", "{n} nodes, all here") : "";
}

// Whether a preset answers the filter: every word somewhere in its name, model, kind or place.
function matches(workflow: Workflow, words: ReadonlyArray<string>): boolean {
  const hay = [workflow.title, workflow.name, workflow.model, kindOf(workflow.type), WHOSE[workflow.scope]?.word].join(" ").toLowerCase();
  return words.every((word) => hay.includes(word));
}

// The in-use preset first, then the offered kinds, each with the presets the filter leaves.
function groupsOf(workflows: ReadonlyArray<Workflow>, current: string | null | undefined, words: ReadonlyArray<string>): Group[] {
  const inUse = workflows.find((w) => w.ref === current || w.name === current) || null;
  const offered = workflows.filter((w) => OFFERED.includes(kindOf(w.type)) && matches(w, words));
  return [
    { key: "in use", rows: inUse && offered.includes(inUse) ? [inUse] : [] },
    ...OFFERED.map((kind) => ({ key: kind, kind, rows: offered.filter((w) => kindOf(w.type) === kind && w !== inUse) })),
  ].filter((group) => group.rows.length);
}

// A group's heading: "in use", or the kind its pipelines make.
const groupName = (group: Group): string => (group.kind ? tw(KINDS[group.kind].name) : t("in use"));

type RowProps = {
  workflow: Workflow;
  kind: PipelineKind;
  compat: Compat | null;
  picked: string | null;
  onPick: (ref: string) => void;
  onUse: (ref: string) => void;
};

function Row({ workflow, kind, compat, picked, onPick, onUse }: RowProps): JSX.Element {
  const sub = [workflow.name, workflow.needs.length ? tn(workflow.needs.length, "needs {n} source image", "needs {n} source images") : t("prompts only"),
    nodesLine(compat, workflow)].filter(Boolean).join(" · ");
  return <button type="button" class={"prow-pick k-" + kind + (workflow.ref === picked ? " on" : "")}
    aria-pressed={workflow.ref === picked} title={makesLine(workflow)}
    onClick={() => onPick(workflow.ref)} onDblClick={() => onUse(workflow.ref)}>
    <span class="pp-icon"><PipelineIcon type={kind} size="md" /></span>
    <span class="pp-text">
      <span class="pp-title">{workflow.title || workflow.name}</span>
      <span class="pp-sub">{sub}</span>
    </span>
    <LacksBadge compat={compat} wf={workflow} />
    <span class="badge where" title={tw(WHOSE[workflow.scope].hint)}>{tw(WHOSE[workflow.scope].word)}</span>
  </button>;
}

// The presets, the ComfyUI check of them, and the row picked (the one in use to begin with).
function usePipelineChoice(current: string | null | undefined) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  // Which presets use a node ComfyUI lacks; null until asked, and `live` false offline.
  const [compat, setCompat] = useState<Compat | null>(null);
  const [picked, setPicked] = useState<string | null>(current || null);

  useEffect(() => {
    api.generate.workflows().then((answer) => {
      setWorkflows(answer.workflows);
      // A bare name saved before scopes existed still points at something.
      setPicked((was) => answer.workflows.find((w) => w.ref === was || w.name === was)?.ref ?? was);
    }).catch((error) => showBanner.error(error));
  }, []);

  useEffect(() => { api.generate.compat().then(setCompat).catch(() => setCompat({ live: false, missing: {} })); }, [workflows.length]);
  return { workflows, compat, picked, setPicked };
}

type PipelineDialogProps = {
  current: string | null | undefined;
  onUse: (ref: string) => void;
  onClose: () => void;
  onManage?: (() => void) | null;
};

// `onManage()` leaves for the game place's pipelines tab.
export function PipelineDialog({ current, onUse, onClose, onManage }: PipelineDialogProps): JSX.Element {
  const { workflows, compat, picked, setPicked } = usePipelineChoice(current);
  const [query, setQuery] = useState("");
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const groups = groupsOf(workflows, current, words);
  const chosen = workflows.find((w) => w.ref === picked) || null;

  return <Dialog label={t("choose a pipeline")} className="pipe-dialog" onClose={onClose}>
    <DialogHeader title={t("choose a pipeline")} onClose={onClose} />
    <div class="pipe-find">
      <TextField bare type="search" className="plib-search" label={t("filter pipelines")} value={query}
        placeholder={t("filter by name, model or kind")} autoFocus onInput={(event) => setQuery(event.currentTarget.value)} />
    </div>
    <div class="dialog-body pipe-list">
      {groups.map((group) => <section key={group.key} aria-label={groupName(group)}>
        <div class={"pipe-group" + (group.kind ? " k-" + group.kind : "")}>
          <span class="pipe-group-name">{groupName(group)}</span>
          {group.kind && <span class="hint">{KINDS[group.kind].makes}</span>}
        </div>
        {group.rows.map((workflow) => <Row key={workflow.ref} workflow={workflow} kind={kindOf(workflow.type)} compat={compat}
          picked={picked} onPick={setPicked} onUse={onUse} />)}
      </section>)}
      {workflows.length > 0 && groups.length === 0 && <p class="hint">{words.length
        ? t("no pipeline matches the filter") : t("no pipeline renders yet; import one in the game place")}</p>}
    </div>
    <div class="dialog-footer">
      {onManage && <button type="button" class="btn text" onClick={onManage}>{t("manage pipelines…")}</button>}
      <span class="grow"></span>
      <button class="btn text" onClick={onClose}>{t("cancel")}</button>
      <button class="btn filled" disabled={!chosen || !OFFERED.includes(kindOf(chosen.type))}
        onClick={() => picked && onUse(picked)}>{t("use this pipeline")}</button>
    </div>
  </Dialog>;
}
