"use strict";

// The generate place's tabs (canvas 2026-10-24, A + G): one per run setup, each its own
// pipeline and prompts, between the project tabs and the stepper. The steps under it are
// the active tab's; every tab's renders wait in the project's one line, so a tab shows its
// own render going (a ring with done / total) or waiting, and the strip's end says how
// long the line is. "+ new tab" duplicates this one, starts blank, or starts on a pipeline.

import { html } from "../lib/html.js";
import { MenuButton } from "../ui/components.js";
import { IconChevronDown, IconPlus, IconX } from "../ui/icons.js";
import { PipelineIcon, kindOf } from "../shared/pipeline_kind.js";
import { plural } from "../lib/format.js";

const fileName = (ref) => String(ref).split(":").pop().replace(/\.json$/, "");
const workflowOf = (workflows, ref) => ref && workflows.find((w) => w.ref === ref || w.name === ref);

// What each tab is called: its pipeline's model and task (`flux · text to image`), the file
// name when no loader names a model, "new tab" before it has a pipeline. Two tabs on one
// pipeline are told apart by a number.
export function tabNames(tabs, workflows) {
  const seen = {};
  return Object.fromEntries(tabs.map((t) => {
    const wf = workflowOf(workflows, t.pipeline);
    const [name, task] = t.pipeline ? (wf?.title || fileName(t.pipeline)).split(" · ") : ["new tab", "no pipeline yet"];
    seen[name] = (seen[name] || 0) + 1;
    return [t.id, { name: seen[name] > 1 ? `${name} ${seen[name]}` : name, task: task || "", kind: wf ? kindOf(wf.type) : null }];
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

function Ring({ done, total }) {
  const length = 2 * Math.PI * 5.5;
  const part = total ? Math.min(1, done / total) : 0;
  return html`<svg class="rt-ring" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
    <circle cx="7" cy="7" r="5.5" fill="none" stroke-width="2" class="rt-ring-track"></circle>
    <circle cx="7" cy="7" r="5.5" fill="none" stroke-width="2" class="rt-ring-done"
      stroke-dasharray=${`${part * length} ${length}`} transform="rotate(-90 7 7)"></circle>
  </svg>`;
}

// Pipelines offered for a new tab: the image, video and audio ones no open tab uses, a few of each.
function offered(workflows, tabs) {
  const used = new Set(tabs.map((t) => t.pipeline).filter(Boolean));
  const out = [];
  for (const kind of ["image", "video", "audio"]) {
    out.push(...workflows.filter((w) => kindOf(w.type) === kind && !used.has(w.ref)).slice(0, 2));
  }
  return out.slice(0, 5);
}

export function GenerateTabs({ tabs, closed, active, workflows, line, onOpen, onNew, onClose, onReopen, onEvery }) {
  const names = tabNames([...tabs, ...closed], workflows);
  const here = names[active] || { name: "this tab" };
  const items = [
    { id: "this", label: `duplicate ${here.name}`, desc: "pipeline, how, prompts" },
    { id: "blank", label: "blank", desc: "choose a pipeline first" },
    "divider",
    ...offered(workflows, tabs).map((w) => ({
      id: "wf:" + w.ref, label: w.title || w.name,
      icon: html`<span class=${"k-icon k-" + kindOf(w.type)}><${PipelineIcon} type=${w.type} size=${12} /></span>`,
    })),
    { id: "every", label: "every pipeline…", desc: "the pipeline dialog" },
    ...(closed.length ? ["divider", ...closed.slice(0, 4).map((t) => ({
      id: "reopen:" + t.id, label: `reopen ${names[t.id].name}`, desc: plural(t.prompts, "prompt"),
    }))] : []),
  ];
  const pick = (id) => {
    if (id === "this" || id === "blank") onNew(id);
    else if (id === "every") onEvery();
    else if (id.startsWith("wf:")) onNew("blank", { pipeline: id.slice(3) });
    else if (id.startsWith("reopen:")) onReopen(id.slice(7));
  };
  const entries = (line && line.entries) || [];
  const rendering = entries.filter((e) => e.state === "running").length;
  const waiting = entries.filter((e) => e.state === "waiting").length;
  return html`<div class="run-tabs" aria-label="generate tabs">
    ${tabs.map((t) => {
      const { name, task, kind } = names[t.id];
      const status = tabStatus(line, t.id);
      const on = t.id === active;
      return html`<span key=${t.id} class=${"run-tab" + (on ? " on" : "") + (kind ? " k-" + kind : "")}
        title=${t.pipeline ? `${name}${task ? " · " + task : ""} (${fileName(t.pipeline)})` : "no pipeline chosen yet"}>
        <button type="button" class="rt-open" aria-pressed=${on} onClick=${() => !on && onOpen(t.id)}>
          ${status && status.running
            ? html`<${Ring} done=${status.done} total=${status.total} />`
            : html`<span class="rt-kind" aria-hidden="true">${kind && html`<${PipelineIcon} type=${kind} size=${12} />`}</span>`}
          <b class="rt-name">${name}</b>
          ${task && html`<span class="rt-task">· ${task}</span>`}
          ${status && status.running
            ? html`<span class="rt-progress">${status.done}/${status.total}</span>`
            : status && status.waiting
            ? html`<span class="rt-waiting">waiting</span>`
            : html`<span class="rt-count" title=${plural(t.prompts, "prompt")}>${t.prompts}</span>`}
        </button>
        ${tabs.length > 1 && html`<button type="button" class="close" title="close this tab; its renders stay in the gallery"
          aria-label=${"close " + name} onClick=${() => onClose(t.id)}><${IconX} size=${12} /></button>`}
      </span>`;
    })}
    <${MenuButton} className="run-tab-new" title="open another tab: a run setup of its own"
      label=${html`<${IconPlus} size=${13} /> new tab <${IconChevronDown} size=${12} />`}
      items=${items} onPick=${pick} />
    <span class="grow"></span>
    ${(rendering > 0 || waiting > 0) && html`<span class="run-line">the line
      <b>${[rendering && `${rendering} rendering`, waiting && `${waiting} waiting`].filter(Boolean).join(" · ")}</b></span>`}
  </div>`;
}
