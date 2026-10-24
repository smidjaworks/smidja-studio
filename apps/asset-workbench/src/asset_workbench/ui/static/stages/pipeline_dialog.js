"use strict";

// The pipeline dialog: the ComfyUI presets the game can render with -- this game's,
// everywhere's and the bundled starters -- as one lean list (canvas 2026-10-24, C). The one
// in use stands first; the rest are grouped by what they make, each row named by its model
// and task (the server's `title`) over its file name, what it needs and whether ComfyUI has
// its nodes, with where it is kept on the right. A filter narrows by name, model, kind or
// place. Text pipelines describe pictures and are chosen in the describe dialogs, so they
// are left out. Picking a row and pressing "use" (or double-clicking it) hands its ref
// (scope:name) up; the page saves it with the game. Importing, copying, setting a kind and
// removing are the game place's pipelines tab: "manage pipelines…" goes there.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { TextField } from "../ui/components.js";
import { KINDS, PipelineIcon, kindOf, makesLine } from "../shared/pipeline_kind.js";
import { WHOSE } from "../shared/pipelines_table.js";

// The kinds the dialog offers, in the order its groups come.
const OFFERED = ["image", "video", "audio"];

// What a row's second line says about the ComfyUI check: nothing until it answers.
function nodesLine(compat, wf) {
  if (!compat || !compat.live) return "";
  return (compat.missing[wf.ref] || []).length ? "" : `${wf.class_types.length} nodes ✓`;
}

// Whether a preset answers the filter: every word somewhere in its name, model, kind or place.
function matches(wf, words) {
  const hay = [wf.title, wf.name, wf.model, kindOf(wf.type), WHOSE[wf.scope]?.word].join(" ").toLowerCase();
  return words.every((w) => hay.includes(w));
}

function Row({ wf, kind, compat, picked, onPick, onUse }) {
  const gone = (compat && compat.missing[wf.ref]) || [];
  const sub = [wf.name, wf.needs.length ? "needs " + plural(wf.needs.length, "source image") : "prompts only",
    nodesLine(compat, wf)].filter(Boolean).join(" · ");
  return html`<button type="button" class=${"prow-pick k-" + kind + (wf.ref === picked ? " on" : "")}
    aria-pressed=${wf.ref === picked} title=${makesLine(wf)}
    onClick=${() => onPick(wf.ref)} onDblClick=${() => onUse(wf.ref)}>
    <span class="pp-icon"><${PipelineIcon} type=${kind} size=${15} /></span>
    <span class="pp-text">
      <span class="pp-title">${wf.title || wf.name}</span>
      <span class="pp-sub">${sub}</span>
    </span>
    ${gone.length > 0 && html`<span class="badge warn" title=${"this ComfyUI lacks " + gone.join(", ")}>
      missing ${gone.length === 1 ? gone[0] : `${gone.length} nodes`}</span>`}
    <span class="badge where" title=${WHOSE[wf.scope].hint}>${WHOSE[wf.scope].word}</span>
  </button>`;
}

// `onManage()` leaves for the game place's pipelines tab.
export function PipelineDialog({ current, onUse, onClose, onManage }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState([]);
  // Which presets use a node ComfyUI lacks; null until asked, and `live` false offline.
  const [compat, setCompat] = useState(null);
  const [picked, setPicked] = useState(current || null);
  const [query, setQuery] = useState("");

  useEffect(() => {
    api.generate.workflows().then((d) => {
      setWorkflows(d.workflows);
      // A bare name saved before scopes existed still points at something.
      setPicked((p) => d.workflows.find((w) => w.ref === p || w.name === p)?.ref ?? p);
    }).catch((e) => showBanner(e, true));
  }, []);

  useEffect(() => { api.generate.compat().then(setCompat).catch(() => setCompat({ live: false, missing: {} })); }, [workflows.length]);

  const inUse = workflows.find((w) => w.ref === current || w.name === current) || null;
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const offered = workflows.filter((w) => OFFERED.includes(kindOf(w.type)) && matches(w, words));
  const groups = [
    { key: "in use", rows: inUse && offered.includes(inUse) ? [inUse] : [] },
    ...OFFERED.map((k) => ({ key: k, kind: k, rows: offered.filter((w) => kindOf(w.type) === k && w !== inUse) })),
  ].filter((g) => g.rows.length);
  const chosen = workflows.find((w) => w.ref === picked) || null;
  const row = (wf) => html`<${Row} key=${wf.ref} wf=${wf} kind=${kindOf(wf.type)} compat=${compat}
    picked=${picked} onPick=${setPicked} onUse=${onUse} />`;

  return html`
    <${Dialog} label="choose a pipeline" className="pipe-dialog" onClose=${onClose}>
        <${DialogHeader} title="choose a pipeline" onClose=${onClose} />
        <div class="pipe-find">
          <${TextField} bare type="search" className="plib-search" label="filter pipelines" value=${query}
            placeholder="filter by name, model or kind" autoFocus onInput=${(e) => setQuery(e.target.value)} />
        </div>
        <div class="dialog-body pipe-list">
          ${groups.map((g) => html`<section key=${g.key} aria-label=${g.key}>
            <div class=${"pipe-group" + (g.kind ? " k-" + g.kind : "")}>
              <span class="pipe-group-name">${g.key}</span>
              ${g.kind && html`<span class="hint">${KINDS[g.kind].makes}</span>`}
            </div>
            ${g.rows.map(row)}
          </section>`)}
          ${workflows.length > 0 && groups.length === 0 && html`<p class="hint">${words.length
            ? "no pipeline matches the filter" : "no pipeline renders yet; import one in the game place"}</p>`}
        </div>
        <div class="dialog-footer">
          ${onManage && html`<button type="button" class="btn text" onClick=${onManage}>manage pipelines…</button>`}
          <span class="grow"></span>
          <button class="btn text" onClick=${onClose}>cancel</button>
          <button class="btn filled" disabled=${!chosen || !OFFERED.includes(kindOf(chosen.type))}
            onClick=${() => onUse(picked)}>use this pipeline</button>
        </div>
    </${Dialog}>
  `;
}
