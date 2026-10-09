"use strict";

// The pipeline dialog: every ComfyUI preset already imported -- this project's,
// the global ones, and the bundled starters -- in one list, with import for a
// new one into either place. Picking a row and pressing "use" hands its ref
// (scope:name) up; the page saves it with the project.

import { useEffect, useState } from "../vendor/hooks.module.js";
import { html } from "../lib/html.js";
import * as api from "../lib/api.js";
import { useBanner } from "../ui/banner.js";
import { IconArrowUp, IconCheck, IconFolder, IconImage, IconPlus } from "../ui/icons.js";
import { PipelineIcon } from "./pipeline.js";

const GROUPS = [
  { scope: "project", title: "this project", empty: "nothing imported for this project yet" },
  { scope: "global", title: "global", empty: "no global presets yet" },
  { scope: "starter", title: "starters", empty: "" },
];

const SCOPE_HINT = {
  project: "kept in this project's pipelines folder",
  global: "kept in your workflow folder, shared by every project",
  starter: "bundled with the app; import it to make it yours",
};

const MAKES = {
  image: "one image per prompt", video: "a clip per prompt", music: "a track per prompt",
  text: "words about a picture (for describe, not for rendering)",
};
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// What the node check says about one preset: a warning, an all-clear, or that it was not checked.
function nodeState(compat, wf) {
  if (compat === null) return { kind: "", text: "checking against ComfyUI…" };
  if (!compat.live) return { kind: "", text: "not checked: ComfyUI is not reachable" };
  const gone = compat.missing[wf.ref] || [];
  return gone.length
    ? { kind: "warn", text: "this ComfyUI lacks " + gone.join(", ") }
    : { kind: "ok", text: `all ${wf.class_types.length} are installed in this ComfyUI` };
}

export function PipelineDialog({ current, onUse, onClose, onCleared }) {
  const showBanner = useBanner();
  const [workflows, setWorkflows] = useState([]);
  // Which presets use a node ComfyUI lacks; null until asked, and `live` false offline.
  const [compat, setCompat] = useState(null);
  const [picked, setPicked] = useState(current || null);
  const [importing, setImporting] = useState(false);
  const [scope, setScope] = useState("project");
  const [path, setPath] = useState("");
  const [parent, setParent] = useState(null);
  const [entries, setEntries] = useState([]);

  useEffect(() => {
    api.generate.workflows().then((d) => {
      setWorkflows(d.workflows);
      // A bare name saved before scopes existed still points at something.
      setPicked((p) => d.workflows.find((w) => w.ref === p || w.name === p)?.ref ?? p);
    }).catch((e) => showBanner(e, true));
  }, []);

  useEffect(() => { api.generate.compat().then(setCompat).catch(() => setCompat({ live: false, missing: {} })); }, [workflows.length]);

  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const browse = (target) =>
    api.browse(target || undefined, "workflow")
      .then((payload) => {
        setPath(payload.path || "");
        setParent(payload.parent);
        setEntries(payload.entries);
      })
      .catch((error) => showBanner(error, true));

  const startImport = () => { setImporting(true); browse(); };

  const importFile = (filePath, into = scope) =>
    api.generate.importWorkflow(filePath, into)
      .then((data) => {
        setWorkflows(data.workflows);
        setPicked(data.imported.ref);
        setImporting(false);
        showBanner(`imported ${data.imported.name} ${into === "project" ? "into this project" : "globally"}`);
      })
      .catch((error) => showBanner(error, true));

  const remove = (wf) =>
    api.generate.removeWorkflow(wf.ref)
      .then((data) => {
        setWorkflows(data.workflows);
        if (picked === wf.ref) setPicked(null);
        // The server drops the project's choice when it was this one.
        if (current && data.pipeline == null && onCleared) onCleared();
        showBanner(`removed ${wf.name}`);
      })
      .catch((error) => showBanner(error, true));

  const chosen = workflows.find((w) => w.ref === picked) || null;

  return html`
    <div class="dialog-scrim" onClick=${(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div class="dialog wide" role="dialog" aria-label="choose a pipeline">
        <div class="dialog-header"><span>choose a pipeline</span></div>
        <div class="dialog-body handoff">
          <div class="handoff-main">
            ${GROUPS.map((group) => {
              const rows = workflows.filter((w) => w.scope === group.scope);
              if (group.scope === "starter" && rows.length === 0) return null;
              return html`<section key=${group.scope} aria-label=${group.title}>
                <div class="card-label">${group.title}</div>
                ${rows.length === 0
                  ? html`<p class="hint">${group.empty}</p>`
                  : html`<div class="pcards">
                      ${rows.map((wf) => {
                        const gone = (compat && compat.missing[wf.ref]) || [];
                        return html`<button key=${wf.ref}
                          class=${"pcard" + (wf.ref === picked ? " on" : "")}
                          onClick=${() => setPicked(wf.ref)}
                          onDblClick=${() => wf.type !== "text" && onUse(wf.ref)}>
                          <span class="pcard-head">
                            <span class="p-icon"><${PipelineIcon} type=${wf.type} /></span>
                            <span class="p-name">${wf.name}</span>
                            ${wf.ref === current && html`<span class="p-check" title="in use"><${IconCheck} size=${15} /></span>`}
                          </span>
                          <span class="pcard-badges">
                            <span class="badge">${wf.type}</span>
                            ${wf.needs.length > 0 && html`<span class="badge info">needs a source image</span>`}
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
                  <div class="card-label">${chosen.name}</div>
                  <span class="hint">${chosen.type} pipeline · ${chosen.scope}</span>
                  <span class="hint">${SCOPE_HINT[chosen.scope]}</span>
                  <dl class="facts">
                    <dt>needs</dt><dd>${chosen.needs.length ? plural(chosen.needs.length, "source image") + " (" + chosen.needs.join(", ") + ")" : "nothing but prompts"}</dd>
                    <dt>makes</dt><dd>${MAKES[chosen.type] || "one image per prompt"}</dd>
                    <dt>nodes</dt><dd class=${"nodes " + nodeState(compat, chosen).kind}>${nodeState(compat, chosen).text}</dd>
                  </dl>
                  ${chosen.scope === "starter"
                    ? html`<div class="handoff-choices">
                        <button class="btn small tonal" onClick=${() => importFile(chosen.path, "project")}>add to this project</button>
                        <button class="btn small tonal" onClick=${() => importFile(chosen.path, "global")}>add globally</button>
                      </div>`
                    : html`<div class="handoff-choices">
                        <button class="btn small text" onClick=${() => remove(chosen)}>remove</button>
                      </div>`}
                </div>`
              : html`<p class="hint">pick a pipeline on the left, or import one</p>`}

            <div class="handoff-field">
              <div class="card-label">import a ComfyUI workflow</div>
              <div class="handoff-choices scope-group" role="radiogroup" aria-label="import into">
                ${["project", "global"].map((s) => html`<button key=${s} role="radio"
                  aria-checked=${scope === s} class=${"fchip" + (scope === s ? " on" : "")}
                  onClick=${() => setScope(s)}>${s === "project" ? "this project" : "all projects"}</button>`)}
              </div>
              <button class="btn tonal" onClick=${importing ? () => setImporting(false) : startImport}>
                <${IconPlus} size=${14} /> ${importing ? "cancel import" : "import workflow…"}
              </button>
            </div>
            ${importing && html`<div class="handoff-field"
              onKeyDown=${(event) => {
                if (event.key === "Enter" && event.target.tagName === "INPUT") browse(path);
              }}>
              <div class="browse-bar">
                <input class="select text" aria-label="path" title="type or paste a path, then press Enter"
                  value=${path} placeholder="paste a path…" onInput=${(event) => setPath(event.target.value)} />
                <button class="btn tonal" title="up one folder" disabled=${parent == null}
                  onClick=${() => browse(parent)}><${IconArrowUp} size=${14} /></button>
              </div>
              <ul class="browse-list">
                ${entries.map((entry) => html`<li key=${entry.path}>
                  <button onClick=${() => (entry.kind === "dir" ? browse(entry.path) : importFile(entry.path))}>
                    <${entry.kind === "dir" ? IconFolder : IconImage} size=${14} /> ${entry.name}
                  </button>
                </li>`)}
              </ul>
              ${entries.length === 0 && html`<p class="hint">no subfolders or workflows here</p>`}
            </div>`}
          </div>
        </div>
        <div class="dialog-footer">
          <button class="btn text" onClick=${onClose}>cancel</button>
          <button class="btn filled" disabled=${!picked || !chosen || chosen.type === "text"}
            title=${chosen?.type === "text" ? "a text pipeline describes pictures; choose it in the describe dialog" : ""}
            onClick=${() => onUse(picked)}>use this pipeline</button>
        </div>
      </div>
    </div>
  `;
}
