"use strict";

// The pipeline dialog: every ComfyUI preset the game can use -- this game's, everywhere's and
// the bundled starters -- to choose one. Picking a row and pressing "use" hands its ref
// (scope:name) up; the page saves it with the game. Every card wears its kind
// (shared/pipeline_kind.js) and the side panel says which node decided it. Importing, copying
// between this game and everywhere, setting a kind and removing are the game place's
// pipelines tab (canvas 2026-10-24, 4A): "manage pipelines…" goes there.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import { plural } from "../lib/format.js";
import { Dialog, DialogHeader } from "../ui/dialog.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { Segmented } from "../ui/components.js";
import { IconCheck } from "../ui/icons.js";
import { KINDS, KindTag, PipelineIcon, becauseLine, kindOf, makesLine } from "../shared/pipeline_kind.js";
import { WHOSE } from "../shared/pipelines_table.js";
import { Facts } from "../ui/facts.js";

const GROUPS = [
  { scope: "project", title: "this game", empty: "none of this game's own yet" },
  { scope: "global", title: "everywhere", empty: "none kept for every game yet" },
  { scope: "starter", title: "starters", empty: "" },
];

// What the node check says about one preset: a warning, an all-clear, or that it was not checked.
function nodeState(compat, wf) {
  if (compat === null) return { kind: "", text: "checking against ComfyUI…" };
  if (!compat.live) return { kind: "", text: "not checked: ComfyUI is not reachable" };
  const gone = compat.missing[wf.ref] || [];
  return gone.length
    ? { kind: "warn", text: "this ComfyUI lacks " + gone.join(", ") }
    : { kind: "ok", text: `all ${wf.class_types.length} are installed in this ComfyUI` };
}

// `onManage()` leaves for the game place's pipelines tab.
export function PipelineDialog({ current, onUse, onClose, onManage }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState([]);
  // Which presets use a node ComfyUI lacks; null until asked, and `live` false offline.
  const [compat, setCompat] = useState(null);
  const [picked, setPicked] = useState(current || null);
  // Which kind the cards show: "all", or one of the kinds the presets come in.
  const [only, setOnly] = useState("all");

  useEffect(() => {
    api.generate.workflows().then((d) => {
      setWorkflows(d.workflows);
      // A bare name saved before scopes existed still points at something.
      setPicked((p) => d.workflows.find((w) => w.ref === p || w.name === p)?.ref ?? p);
    }).catch((e) => showBanner(e, true));
  }, []);

  useEffect(() => { api.generate.compat().then(setCompat).catch(() => setCompat({ live: false, missing: {} })); }, [workflows.length]);

  const chosen = workflows.find((w) => w.ref === picked) || null;
  const kindCounts = Object.keys(KINDS)
    .map((k) => [k, workflows.filter((w) => kindOf(w.type) === k).length])
    .filter(([, n]) => n > 0);
  const showing = (wf) => only === "all" || kindOf(wf.type) === only;

  return html`
    <${Dialog} wide label="choose a pipeline" onClose=${onClose}>
        <${DialogHeader} title="choose a pipeline" onClose=${onClose}>
          ${kindCounts.length > 1 && html`<span class="grow"></span><${Segmented} className="pkinds" label="show" value=${only} onChange=${setOnly}
            options=${[["all", workflows.length], ...kindCounts].map(([k, n]) => ({ value: k, className: k === "all" ? "" : "k-" + k, label: html`${k} <span class="mono">${n}</span>` }))} />`}
        <//>
        <div class="dialog-body handoff">
          <div class="handoff-main">
            ${GROUPS.map((group) => {
              const inScope = workflows.filter((w) => w.scope === group.scope);
              const rows = inScope.filter(showing);
              if (group.scope === "starter" && rows.length === 0) return null;
              // Filtered to a kind, a group with none of it is left out rather than said empty.
              if (only !== "all" && rows.length === 0) return null;
              return html`<section key=${group.scope} aria-label=${group.title}>
                <div class="card-label">${group.title}</div>
                ${rows.length === 0
                  ? html`<p class="hint">${group.empty}</p>`
                  : html`<div class="pcards">
                      ${rows.map((wf) => {
                        const gone = (compat && compat.missing[wf.ref]) || [];
                        return html`<button key=${wf.ref}
                          class=${"pcard" + (wf.ref === picked ? " on" : "") + (kindOf(wf.type) === "text" && only === "all" ? " dim" : "")}
                          onClick=${() => setPicked(wf.ref)}
                          onDblClick=${() => wf.type !== "text" && onUse(wf.ref)}>
                          <span class="pcard-head">
                            <span class=${"p-icon k-" + kindOf(wf.type)}><${PipelineIcon} type=${wf.type} /></span>
                            <span class="p-name">${wf.name}</span>
                            ${wf.ref === current && html`<span class="p-check" title="in use"><${IconCheck} size=${15} /></span>`}
                          </span>
                          <span class="pcard-badges">
                            <${KindTag} type=${wf.type} />
                            <span class="pcard-makes">${makesLine(wf)}</span>
                            ${gone.length > 0 && html`<span class="badge warn">missing ${gone[0]}${gone.length > 1 ? ` +${gone.length - 1}` : ""}</span>`}
                          </span>
                        </button>`;
                      })}
                    </div>`}
              </section>`;
            })}
          </div>

          <div class="handoff-side">
            ${chosen
              ? html`<div class="handoff-field">
                  <div class="pside-head">
                    <span class="card-label">${chosen.name}</span>
                  </div>
                  <span class="hint kind-line"><${KindTag} type=${chosen.type} /> ${WHOSE[chosen.scope].word}: ${WHOSE[chosen.scope].hint}</span>
                  <${Facts} items=${[
                    ["needs", chosen.needs.length ? plural(chosen.needs.length, "source image") + " (" + chosen.needs.join(", ") + ")" : "nothing but prompts"],
                    ["makes", KINDS[kindOf(chosen.type)].makes],
                    ["kind", `${kindOf(chosen.type)}, because it ${becauseLine(chosen)}`, { wide: true }],
                    ["nodes", html`<span class=${"nodes " + nodeState(compat, chosen).kind}>${nodeState(compat, chosen).text}</span>`, { wide: true }],
                  ]} />
                </div>`
              : html`<p class="hint">pick a pipeline on the left</p>`}
            <p class="hint">Importing a workflow, copying one between this game and everywhere, setting its kind
              and removing it are in the game place.</p>
            ${onManage && html`<button type="button" class="btn tonal small" onClick=${onManage}>manage pipelines…</button>`}
          </div>
        </div>
        <div class="dialog-footer">
          <button class="btn text" onClick=${onClose}>cancel</button>
          <button class="btn filled" disabled=${!picked || !chosen || chosen.type === "text"}
            title=${chosen?.type === "text" ? "a text pipeline describes pictures; choose it in the describe dialog" : ""}
            onClick=${() => onUse(picked)}>use this pipeline</button>
        </div>
    </${Dialog}>
  `;
}
