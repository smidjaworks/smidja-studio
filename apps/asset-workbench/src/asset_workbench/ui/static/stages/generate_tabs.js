"use strict";

// The generate place's tabs (canvas 2026-10-24, A + G): one per run setup, each its own
// pipeline and prompts, between the project tabs and the stepper. The steps under it are
// the active tab's; every tab's renders wait in the project's one line, so a tab shows its
// own render going (a ring with done / total) or waiting, and the strip's end says how
// long the line is. "+ new tab" duplicates this one, starts blank, or starts on a pipeline.
// A tab has a name of its own (`tab 2` until renamed), so several can share a pipeline; the
// pipeline is the tab's second line.

import { useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { TabStrip } from "../ui/tab_strip.js";
import { ContextMenu } from "../ui/menus.js";
import { IconPencil, IconRing, IconX } from "../ui/icons.js";
import { PipelineIcon, kindOf } from "../shared/pipeline_kind.js";
import { NameDialog } from "../shared/name_dialog.js";
import { plural } from "../lib/format.js";
import { t } from "../lib/i18n.js";

const fileName = (ref) => String(ref).split(":").pop().replace(/\.json$/, "");
const workflowOf = (workflows, ref) => ref && workflows.find((w) => w.ref === ref || w.name === ref);

// A pipeline as the page names it: its model and task (`flux · text to image`), else its file name.
export const pipelineTitle = (workflows, ref) => workflowOf(workflows, ref)?.title || fileName(ref);

// Each tab's name (its own, `tab <id>` until renamed) and what it renders with: its pipeline's
// model and task (`flux · text to image`), the file name when no loader names a model.
export function tabNames(tabs, workflows) {
  return Object.fromEntries(tabs.map((tab) => {
    const wf = workflowOf(workflows, tab.pipeline);
    const task = tab.pipeline ? pipelineTitle(workflows, tab.pipeline) : t("no pipeline yet");
    return [tab.id, { name: tab.name || `tab ${tab.id}`, task, kind: wf ? kindOf(wf.type) : null }];
  }));
}

// Where a tab's renders stand in the line: the one going (done of total), else how many wait.
export function tabStatus(line, id) {
  const mine = ((line && line.entries) || []).filter((e) => (e.tab || "1") === id);
  const running = mine.find((e) => e.state === "running");
  if (running) {
    const items = running.items || [];
    return { running: true, done: items.filter((i) => i.status !== "queued" && i.status !== "running").length, total: items.length };
  }
  const waiting = mine.filter((e) => e.state === "waiting").length;
  return waiting ? { waiting } : null;
}

// Pipelines offered for a new tab: those the open tabs use first (another setup on one of them is
// the usual wish), then a few image, video and audio ones.
function offered(workflows, tabs) {
  const used = new Set(tabs.map((t) => t.pipeline).filter(Boolean));
  const out = workflows.filter((w) => used.has(w.ref)).slice(0, 3);
  for (const kind of ["image", "video", "audio"]) {
    out.push(...workflows.filter((w) => kindOf(w.type) === kind && !used.has(w.ref)).slice(0, 2));
  }
  return out.slice(0, 6);
}

export function GenerateTabs({ tabs, closed, active, workflows, line, onOpen, onNew, onClose, onReopen, onEvery, onRename }) {
  const [menu, setMenu] = useState(null);
  const [renaming, setRenaming] = useState(null);
  const names = tabNames([...tabs, ...closed], workflows);
  const here = names[active] || { name: t("this tab") };
  const items = [
    { id: "this", label: t("duplicate {name}", { name: here.name }), desc: t("pipeline, how, prompts") },
    { id: "blank", label: t("blank"), desc: t("choose a pipeline first") },
    "divider",
    ...offered(workflows, tabs).map((w) => ({
      id: "wf:" + w.ref, label: w.title || w.name,
      icon: html`<span class=${"k-icon k-" + kindOf(w.type)}><${PipelineIcon} type=${w.type} size="sm" /></span>`,
    })),
    { id: "every", label: t("every pipeline…"), desc: t("the pipeline dialog") },
    ...(closed.length ? ["divider", ...closed.slice(0, 4).map((c) => ({
      id: "reopen:" + c.id, label: t("reopen {name}", { name: names[c.id].name }), desc: plural(c.prompts, "prompt"),
    }))] : []),
  ];
  const pick = (id) => {
    if (id === "this" || id === "blank") onNew(id);
    else if (id === "every") onEvery();
    else if (id.startsWith("wf:")) onNew("blank", { pipeline: id.slice(3) });
    else if (id.startsWith("reopen:")) onReopen(id.slice(7));
  };
  const pickMenu = (id) => {
    if (id === "rename") setRenaming(menu.id);
    else if (id === "close") onClose(menu.id);
  };
  const entries = (line && line.entries) || [];
  const rendering = entries.filter((e) => e.state === "running").length;
  const waiting = entries.filter((e) => e.state === "waiting").length;
  const shown = tabs.map((tab) => {
    const { name, task, kind } = names[tab.id];
    const status = tabStatus(line, tab.id);
    return {
      id: tab.id, name, sub: task, kind: kind ? "k-" + kind : "",
      title: tab.pipeline
        ? t("{name}: renders with {task} ({file}); double-click to rename", { name, task, file: fileName(tab.pipeline) })
        : t("{name}: no pipeline chosen yet; double-click to rename", { name }),
      lead: status && status.running
        ? html`<${IconRing} className="rt-ring" size="md" spin=${!status.total}
            percent=${status.total ? (100 * status.done) / status.total : 0} />`
        : html`<span class="rt-kind" aria-hidden="true">${kind && html`<${PipelineIcon} type=${kind} size="sm" />`}</span>`,
      tail: status && status.running
        ? html`<span class="rt-progress">${status.done}/${status.total}</span>`
        : status && status.waiting ? html`<span class="rt-waiting">${t("waiting")}</span>` : null,
      count: tab.prompts, countTitle: plural(tab.prompts, "prompt"),
    };
  });
  const renamed = renaming && names[renaming];
  return html`<${TabStrip} label="generate tabs" tabs=${shown} active=${active} onOpen=${onOpen}
    onClose=${onClose} closeTitle=${t("close this tab; its renders stay in assets")}
    onRename=${setRenaming} onMenu=${(id, at) => setMenu({ id, at })}
    newLabel=${t("new tab")} newTitle=${t("open another tab: a run setup of its own")} newItems=${items} onNew=${pick}
    end=${(rendering > 0 || waiting > 0) && html`<span class="run-line">${t("the line")}
      <b>${[rendering && `${rendering} rendering`, waiting && `${waiting} waiting`].filter(Boolean).join(" · ")}</b></span>`} />
    ${menu && html`<${ContextMenu} at=${menu.at} label=${t("the tab {name}", { name: names[menu.id]?.name || "" })}
      items=${[{ id: "rename", label: t("rename…"), icon: html`<${IconPencil} size="md" />` },
        ...(tabs.length > 1 ? [{ id: "close", label: t("close"), icon: html`<${IconX} size="md" />` }] : [])]}
      onPick=${pickMenu} onClose=${() => setMenu(null)} />`}
    ${renamed && html`<${NameDialog} title=${t("rename {name}", { name: renamed.name })} label=${t("tab name")} max=${40} value=${renamed.name}
      yes=${t("rename")} onYes=${(name) => onRename(renaming, name)} onClose=${() => setRenaming(null)} />`}`;
}
