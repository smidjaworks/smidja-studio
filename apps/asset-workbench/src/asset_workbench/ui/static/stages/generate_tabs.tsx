// The generate place's tabs (canvas 2026-10-24, A + G): one per run setup, each its own
// pipeline and prompts, between the project tabs and the stepper. The steps under it are
// the active tab's; every tab's renders wait in the project's one line, so a tab shows its
// own render going (a ring with done / total) or waiting, and the strip's end says how
// long the line is. "+ new tab" duplicates this one, starts blank, or starts on a pipeline.
// A tab has a name of its own (`tab 2` until renamed), so several can share a pipeline; the
// pipeline is the tab's second line.

import type { JSX } from "preact";
import { useState } from "../vendor/hooks.module.js";
import { TabStrip } from "../ui/tab_strip.js";
import type { StripTab } from "../ui/tab_strip.js";
import { IconCopy, IconHistory, IconList, IconPencil, IconPlus, IconRing } from "../ui/icons.js";
import { PipelineIcon, kindOf } from "../shared/pipeline_kind.js";
import type { PipelineKind } from "../shared/pipeline_kind.js";
import { NameDialog } from "../shared/name_dialog.js";
import { ConfirmDialog } from "../shared/confirm.js";
import { t, tn } from "../lib/i18n.js";
import { entryTab } from "../state/progress_model.js";

export type Workflow = Schema<"Workflow">;
export type GenerateTab = Schema<"GenerateTab">;
export type ClosedTab = Schema<"ClosedTab">;
export type RenderLine = Schema<"RenderLine">;
export type TabName = { name: string; task: string; kind: PipelineKind | null };
export type TabStatus = { running: true; done: number; total: number } | { running?: false; waiting?: number; held?: boolean };

const fileName = (ref: string): string => (String(ref).split(":").pop() || "").replace(/\.json$/, "");
const workflowOf = (workflows: ReadonlyArray<Workflow>, ref: string | null | undefined): Workflow | null | undefined =>
  ref ? workflows.find((w) => w.ref === ref || w.name === ref) : null;

// A pipeline as the page names it: its model and task (`flux · text to image`), else its file name.
export const pipelineTitle = (workflows: ReadonlyArray<Workflow>, ref: string): string =>
  workflowOf(workflows, ref)?.title || fileName(ref);

// Each tab's name (its own, `tab <id>` until renamed) and what it renders with: its pipeline's
// model and task (`flux · text to image`), the file name when no loader names a model.
export function tabNames(tabs: ReadonlyArray<GenerateTab>, workflows: ReadonlyArray<Workflow>): Record<string, TabName> {
  return Object.fromEntries(tabs.map((tab) => {
    const workflow = workflowOf(workflows, tab.pipeline);
    const task = tab.pipeline ? pipelineTitle(workflows, tab.pipeline) : t("no pipeline yet");
    return [tab.id, { name: tab.name || `tab ${tab.id}`, task, kind: workflow ? kindOf(workflow.type) : null }];
  }));
}

// Where a tab's renders stand in the line: the one going (done of total), else one held after a
// restart, else how many wait.
export function tabStatus(line: RenderLine | null | undefined, id: string): TabStatus | null {
  const mine = ((line && line.entries) || []).filter((entry) => entryTab(entry) === id);
  const running = mine.find((entry) => entry.state === "running");
  if (running) {
    const items = running.items || [];
    return { running: true, done: items.filter((item) => item.status !== "queued" && item.status !== "running").length, total: items.length };
  }
  // One a restart cut off is held with the line, and still the tab's to finish.
  if (mine.some((entry) => entry.state === "interrupted")) return { held: true };
  const waiting = mine.filter((entry) => entry.state === "waiting").length;
  return waiting ? { waiting } : null;
}

// Pipelines offered for a new tab: those the open tabs use first (another setup on one of them is
// the usual wish), then a few image, video and audio ones.
function offered(workflows: ReadonlyArray<Workflow>, tabs: ReadonlyArray<GenerateTab>): Workflow[] {
  const used = new Set(tabs.map((tab) => tab.pipeline).filter(Boolean));
  const out = workflows.filter((w) => used.has(w.ref)).slice(0, 3);
  for (const kind of ["image", "video", "audio"]) {
    out.push(...workflows.filter((w) => kindOf(w.type) === kind && !used.has(w.ref)).slice(0, 2));
  }
  return out.slice(0, 6);
}

// "+ new tab"'s menu: duplicate, blank, a pipeline, every pipeline, and the tabs closed lately.
function newTabItems(here: { name: string }, workflows: ReadonlyArray<Workflow>, tabs: ReadonlyArray<GenerateTab>,
  closed: ReadonlyArray<ClosedTab>, names: Record<string, TabName>): MenuItem[] {
  return [
    { id: "this", label: t("duplicate {name}", { name: here.name }), icon: <IconCopy size="sm" />, desc: t("pipeline, how, prompts") },
    { id: "blank", label: t("blank"), icon: <IconPlus size="sm" />, desc: t("choose a pipeline first") },
    "divider",
    ...offered(workflows, tabs).map((w) => ({
      id: "wf:" + w.ref, label: w.title || w.name,
      icon: <span class={"k-icon k-" + kindOf(w.type)}><PipelineIcon type={w.type} size="sm" /></span>,
    })),
    { id: "every", label: t("every pipeline…"), icon: <IconList size="sm" />, desc: t("the pipeline dialog") },
    ...(closed.length ? ["divider" as const, ...closed.slice(0, 4).map((tab) => ({
      id: "reopen:" + tab.id, label: t("reopen {name}", { name: names[tab.id].name }), icon: <IconHistory size="sm" />, desc: tn(tab.prompts, "{n} prompt", "{n} prompts"),
    }))] : []),
  ];
}

// What leads a tab: its render's ring while one runs, else its pipeline's kind.
function tabLead(status: TabStatus | null, kind: PipelineKind | null): JSX.Element {
  return status && status.running
    ? <IconRing className="rt-ring" size="md" spin={!status.total}
        percent={status.total ? (100 * status.done) / status.total : 0} />
    : <span class="rt-kind" aria-hidden="true">{kind && <PipelineIcon type={kind} size="sm" />}</span>;
}

// What ends a tab: done / total while its render runs, else "paused" while one a restart cut off
// is held, else "waiting" while one waits.
function tabTail(status: TabStatus | null): JSX.Element | null {
  if (status && status.running) return <span class="rt-progress">{status.done}/{status.total}</span>;
  if (status && status.held) return <span class="rt-waiting" title={t("cut off by a restart")}>{t("paused")}</span>;
  return status && status.waiting ? <span class="rt-waiting">{t("waiting")}</span> : null;
}

// One tab as the strip draws it.
function shownTab(tab: GenerateTab, names: Record<string, TabName>, line: RenderLine | null): StripTab {
  const { name, task, kind } = names[tab.id];
  const status = tabStatus(line, tab.id);
  return {
    id: tab.id, name, sub: task, kind: kind ? "k-" + kind : "",
    title: tab.pipeline
      ? t("{name}: renders with {task} ({file}); double-click to rename", { name, task, file: fileName(tab.pipeline) })
      : t("{name}: no pipeline chosen yet; double-click to rename", { name }),
    lead: tabLead(status, kind),
    tail: tabTail(status),
    count: tab.prompts, countTitle: tn(tab.prompts, "{n} prompt", "{n} prompts"),
  };
}

// The strip's end: how long the line is, while anything renders or waits.
function LineEnd({ line }: { line: RenderLine | null }): JSX.Element | null {
  const entries = (line && line.entries) || [];
  const rendering = entries.filter((entry) => entry.state === "running").length;
  const waiting = entries.filter((entry) => entry.state === "waiting").length;
  const held = entries.filter((entry) => entry.state === "interrupted").length;
  if (rendering === 0 && waiting === 0 && held === 0) return null;
  const said = [rendering && t("{n} rendering", { n: rendering }), held && t("{n} cut off by a restart", { n: held }), waiting && t("{n} waiting", { n: waiting })];
  return <span class="run-line">{t("the line")}
    <b>{said.filter(Boolean).join(" · ")}</b></span>;
}

// The closed tabs the server keeps to reopen (features/make/tabs.py MAX_CLOSED).
const REOPENABLE = 8;

// Several tabs to close: those whose renders are in the line stay (`going`), and more than can be
// reopened are asked about first, since the oldest of them go with their prompts.
type Closing = { ids: string[]; going: number };

function CloseManyAsk({ closing, onYes, onClose }: { closing: Closing; onYes: () => void; onClose: () => void }): JSX.Element {
  const lost = closing.ids.length - REOPENABLE;
  return <ConfirmDialog title={t("close {n} tabs?", { n: closing.ids.length })} danger action={t("close them")}
    body={tn(lost, "Only the last {kept} closed can be reopened: {n} tab goes for good, with its prompts. The renders stay in assets.",
      "Only the last {kept} closed can be reopened: {n} tabs go for good, with their prompts. The renders stay in assets.", { kept: REOPENABLE })}
    onConfirm={onYes} onClose={onClose} />;
}

type GenerateTabsProps = {
  tabs: GenerateTab[];
  closed: ClosedTab[];
  active: string;
  workflows: Workflow[];
  line: RenderLine | null;
  onOpen: (id: string) => void;
  onNew: (start: "this" | "blank", options?: { pipeline: string }) => void;
  onClose: (id: string) => void;
  onCloseMany: (ids: string[], going: number) => void;
  onReopen: (id: string) => void;
  onEvery: () => void;
  onRename: (id: string, name: string) => unknown;
};

export function GenerateTabs({ tabs, closed, active, workflows, line, onOpen, onNew, onClose, onCloseMany, onReopen, onEvery, onRename }: GenerateTabsProps): JSX.Element {
  const [asking, setAsking] = useState<Closing | null>(null);
  const [renaming, setRenaming] = useState<string | null>(null);
  const names = tabNames([...tabs, ...closed], workflows);
  const here = names[active] || { name: t("this tab") };
  const handleNew = (id: string) => {
    if (id === "this" || id === "blank") onNew(id);
    else if (id === "every") onEvery();
    else if (id.startsWith("wf:")) onNew("blank", { pipeline: id.slice(3) });
    else if (id.startsWith("reopen:")) onReopen(id.slice(7));
  };
  const handleCloseMany = (wanted: string[]) => {
    const ids = wanted.filter((id) => !tabStatus(line, id));
    const closing = { ids, going: wanted.length - ids.length };
    if (ids.length > REOPENABLE) setAsking(closing);
    else onCloseMany(closing.ids, closing.going);
  };
  const renamed = renaming && names[renaming];
  const end = <LineEnd line={line} />;
  return <>
    <TabStrip label={t("generate tabs")} tabs={tabs.map((tab) => shownTab(tab, names, line))} active={active} onOpen={onOpen}
      onClose={onClose} closeTitle={t("close this tab; its renders stay in assets")}
      onRename={setRenaming} onCloseMany={handleCloseMany}
      menuItems={[{ id: "rename", label: t("rename…"), icon: <IconPencil size="md" /> }]} onMenuPick={setRenaming}
      newLabel={t("new tab")} newTitle={t("open another tab: a run setup of its own")}
      newItems={newTabItems(here, workflows, tabs, closed, names)} onNew={handleNew} end={end} />
    {asking && <CloseManyAsk closing={asking} onYes={() => onCloseMany(asking.ids, asking.going)} onClose={() => setAsking(null)} />}
    {renamed && renaming && <NameDialog title={t("rename {name}", { name: renamed.name })} label={t("tab name")} max={40} value={renamed.name}
      yes={t("rename")} onYes={(name) => onRename(renaming, name)} onClose={() => setRenaming(null)} />}
  </>;
}
