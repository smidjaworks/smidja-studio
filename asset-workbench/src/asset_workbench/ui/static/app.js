"use strict";

// The root: a title bar, the open projects as tabs, a five-step stepper, and
// one stage at a time. Project selection, stage navigation, the chosen pipeline
// and settings live here; each stage fetches and owns its own data.

import { render } from "./vendor/preact.module.js";
import { useEffect, useState } from "./vendor/hooks.module.js";
import { html } from "./html.js";
import { useTheme } from "./hooks.js";
import { BannerProvider, useBanner } from "./banner.js";
import { ProgressProvider, useViewer } from "./progress.js";
import { SelectBox, Switch, TARGET_MODELS } from "./components.js";
import { IconActivity, IconAlert, IconCheck, IconClock, IconGear, IconPlus, IconX } from "./icons.js";
import * as api from "./api.js";
import { ActivityRail } from "./activity.js";
import { OpenStage, SourceStage } from "./stages/open.js";
import { PipelineStage } from "./stages/pipeline.js";
import { PromptsStage } from "./stages/prompts.js";
import { GenerateStage } from "./stages/generate.js";
import { GalleryStage } from "./stages/gallery.js";

const STEPS = [
  { id: "open", name: "open" },
  { id: "pipeline", name: "pipeline" },
  { id: "prompts", name: "prompts" },
  { id: "generate", name: "generate" },
  { id: "gallery", name: "gallery" },
];
const STEP_NAMES = STEPS.map((s) => s.id);
// A folder opened from the command line has no projects.json entry.
const CLI_ID = "cli";
const DRAFT_ID = "draft";

const ASKED = new URLSearchParams(location.search);
const DEFAULT_STAGE = STEP_NAMES.includes(ASKED.get("stage")) ? ASKED.get("stage") : "pipeline";

function folderName(path) {
  return String(path).split(/[\\/]/).filter(Boolean).pop() || String(path);
}

// The chain as numbered steps joined by hairlines: the current one filled, a
// step that has left evidence ticked, the rest numbers. `disabled` names steps
// that cannot be visited yet (a draft can only be on "open").
function Stepper({ active, done, disabled, onStep }) {
  return html`<nav class="stepper">
    ${STEPS.map(
      (s, i) => html`<div class="step-slot" key=${s.id}>
        <button class=${"step" + (s.id === active ? " on" : "") + (done.has(s.id) ? " done" : "")}
          disabled=${disabled.has(s.id)} onClick=${() => onStep(s.id)}>
          <span class="step-dot">
            ${done.has(s.id) && s.id !== active ? html`<${IconCheck} size=${12} />` : i + 1}
          </span>
          <span>${s.name}</span>
        </button>
        ${i < STEPS.length - 1 && html`<span class="step-link"></span>`}
      </div>`
    )}
  </nav>`;
}

function App() {
  const [theme, toggleTheme] = useTheme();
  const showBanner = useBanner();
  const [entries, setEntries] = useState([]);
  const [studio, setStudio] = useState(null);
  const [hasFolder, setHasFolder] = useState(null);
  const [settings, setSettings] = useState(null);
  const [showSettings, setShowSettings] = useState(false);
  const [histCollapsed, setHistCollapsed] = useState(() => {
    try {
      return localStorage.getItem("asset-workbench:activity") === "collapsed";
    } catch (error) {
      return false;
    }
  });
  const [hasDraft, setHasDraft] = useState(false);
  const [draftActive, setDraftActive] = useState(false);
  const [stageById, setStageById] = useState({});
  const [pipelineById, setPipelineById] = useState({});
  // Bumped after a save, so state (the step ticks) and the tabs re-fetch.
  const [version, setVersion] = useState(0);

  const refreshProjects = () =>
    api.projects.list().then((d) => setEntries(d.entries)).catch(() => {});
  const bump = () => setVersion((v) => v + 1);
  const toggleHist = () =>
    setHistCollapsed((collapsed) => {
      const next = !collapsed;
      try {
        localStorage.setItem("asset-workbench:activity", next ? "collapsed" : "open");
      } catch (error) {
        /* storage can be blocked; the rail still toggles for this session */
      }
      return next;
    });

  useEffect(() => { api.settings.read().then(setSettings).catch(() => {}); }, []);
  useEffect(() => { refreshProjects(); }, [version]);
  useEffect(() => {
    api.state()
      .then((data) => { setStudio(data); setHasFolder(true); })
      .catch(() => { setStudio(null); setHasFolder(false); });
  }, [version]);

  const listedActive = entries.find((e) => e.is_active)?.id ?? null;
  const activeId = listedActive ?? (hasFolder === true ? CLI_ID : null);
  const stage = stageById[activeId] ?? DEFAULT_STAGE;
  const setStage = (id, name) => setStageById((m) => ({ ...m, [id]: name }));
  // The status strip's "view" takes you back to the stage that owns the job.
  useViewer((name) => setStage(activeId, name));
  const activePipeline = activeId ? pipelineById[activeId] ?? null : null;

  // Remember each project's chosen preset for the session, keyed by its folder.
  useEffect(() => {
    if (!studio || !activeId || pipelineById[activeId] != null) return;
    try {
      const saved = sessionStorage.getItem("pipeline:" + studio.folder);
      if (saved) setPipelineById((m) => ({ ...m, [activeId]: saved }));
    } catch (error) {
      /* storage can be blocked; the choice just won't persist */
    }
  }, [studio, activeId]);

  const setPipeline = (name) => {
    setPipelineById((m) => ({ ...m, [activeId]: name }));
    try {
      if (studio) sessionStorage.setItem("pipeline:" + studio.folder, name);
    } catch (error) {
      /* storage can be blocked; the choice still applies for this session */
    }
  };

  function landOn(data, id, name) {
    setStudio(data);
    setHasFolder(true);
    setHasDraft(false);
    setDraftActive(false);
    setStage(id, name);
    refreshProjects();
  }

  function openEntry(id) {
    api.projects
      .open(id)
      .then((data) => landOn(data, id, stageById[id] ?? DEFAULT_STAGE))
      .catch((e) => showBanner(e, true));
  }

  function removeEntry(id) {
    api.projects
      .remove(id)
      .then(() => {
        if (id === activeId) { setStudio(null); setHasFolder(false); }
        refreshProjects();
      })
      .catch((e) => showBanner(e, true));
  }

  function selectTab(id) {
    if (id === DRAFT_ID) { setDraftActive(true); return; }
    setDraftActive(false);
    if (id !== activeId) openEntry(id);
  }

  function closeTab(id) {
    if (id === DRAFT_ID) { setHasDraft(false); setDraftActive(false); }
    else removeEntry(id);
  }

  function addProject() { setHasDraft(true); setDraftActive(true); }

  // A drive-root project has no folder name, so fall back to its path like the
  // CLI tab does -- the label should never render blank.
  const tabs = entries.map((e) => ({ id: e.id, label: e.label || folderName(e.path), path: e.path }));
  if (hasFolder === true && listedActive === null && studio) {
    tabs.unshift({ id: CLI_ID, label: folderName(studio.folder), path: studio.folder });
  }
  if (hasDraft) tabs.push({ id: DRAFT_ID, label: "new project", path: "" });

  const showDraft = draftActive;
  const showProject = !draftActive && hasFolder === true;
  const showEmpty = !draftActive && hasFolder === false;
  const activeTab = draftActive ? DRAFT_ID : activeId;

  const s = studio ? studio.stages : {};
  const done = new Set(
    [
      studio && "open",
      activePipeline && "pipeline",
      (s.prompts?.count || 0) > 0 && "prompts",
      (s.generate?.count || 0) > 0 && "generate",
      (s.gallery?.kept || 0) > 0 && "gallery",
    ].filter(Boolean)
  );

  // The guided chain: a step the project is not ready for is not clickable.
  // Generate needs a pipeline and saved prompts; gallery needs renders.
  const blocked = new Set();
  if (!(activePipeline && (s.prompts?.count || 0) > 0)) blocked.add("generate");
  if (!((s.generate?.count || 0) > 0)) blocked.add("gallery");

  return html`
    <div class="shell">
      <header class="title-bar">
        <span class="app-mark"></span>
        <span class="title">asset-workbench</span>
        ${showProject && studio &&
        html`<span class="subtitle" title=${studio.folder}>${folderName(studio.folder)}</span>`}
        <span class="grow"></span>
        ${showProject &&
        html`<button class=${"icon-btn" + (histCollapsed ? "" : " on")} title="recent activity"
          aria-label="toggle recent activity" onClick=${toggleHist}>
          <${IconClock} size=${16} />
        </button>`}
        <button class="icon-btn" title="settings" onClick=${() => setShowSettings(true)}>
          <${IconGear} size=${16} />
        </button>
        <${Switch} label="dark" title="switch between dark and light"
          checked=${theme === "dark"} onChange=${toggleTheme} />
      </header>

      ${showSettings &&
      html`<${Settings} settings=${settings}
        onSaved=${(saved) => { setSettings(saved); setShowSettings(false); }}
        onClose=${() => setShowSettings(false)} />`}

      <div class="tabs-bar">
        <div class="tabs">
          ${tabs.map(
            (t) => html`<span class=${"tab" + (t.id === activeTab ? " on" : "")}
              key=${t.id} title=${t.path || t.label} onClick=${() => selectTab(t.id)}>
              <span class="dot"></span>
              <span class="label">${t.label}</span>
              <button class="close" title="close"
                onClick=${(ev) => { ev.stopPropagation(); closeTab(t.id); }}>
                <${IconX} size=${13} />
              </button>
            </span>`
          )}
          <button class="tab-add" title="open a new project" onClick=${addProject}>
            <${IconPlus} size=${14} /> new
          </button>
        </div>
      </div>

      <main>
        <div class="work-main">
        ${showDraft
          ? html`<div class="project">
              <${Stepper} active="open" done=${new Set()}
                disabled=${new Set(STEP_NAMES.filter((n) => n !== "open"))} onStep=${() => {}} />
              <${OpenStage} onOpened=${(data, id) => landOn(data, id, "pipeline")} />
            </div>`
          : showProject
          ? html`<div class="project">
              <${Stepper} active=${stage} done=${done} disabled=${blocked}
                onStep=${(name) => setStage(activeId, name)} />
              ${stage === "open"
                ? html`<${SourceStage} state=${studio} onNewProject=${addProject} />`
                : stage === "pipeline"
                ? html`<${PipelineStage} selected=${activePipeline} onSelect=${setPipeline}
                    comfyHost=${settings?.comfy_host}
                    onContinue=${() => setStage(activeId, "prompts")} />`
                : stage === "prompts"
                ? html`<${PromptsStage} onChanged=${bump}
                    onContinue=${() => setStage(activeId, "generate")} />`
                : stage === "generate"
                ? html`<${GenerateStage} pipeline=${activePipeline} onChanged=${bump}
                    goGallery=${() => setStage(activeId, "gallery")} />`
                : html`<${GalleryStage} onChanged=${bump} />`}
            </div>`
          : showEmpty
          ? html`<div class="empty-state">
              <div>no project open</div>
              <button class="btn filled" onClick=${addProject}>open project</button>
            </div>`
          : html`<div class="empty">loading…</div>`}
        </div>
        ${showProject &&
        html`<${ActivityRail} version=${version} collapsed=${histCollapsed}
          onToggle=${toggleHist} onJump=${(stageName) => setStage(activeId, stageName)} />`}
      </main>
    </div>
  `;
}

// ---- settings dialog -------------------------------------------------------

// Settings grouped by what they drive: the renderer (ComfyUI), the prompt
// writer (LLM), and where kept images land (library). ComfyUI comes first so
// the two backends read as separate blocks. FIELDS is the flat list save() walks.
const COMFY_FIELDS = [
  ["comfy_host", "ComfyUI host", "text"],
  ["workflow_dir", "workflow folder", "text"],
];
const LLM_FIELDS = [
  ["llm_base_url", "LLM base URL", "text"],
  ["llm_model", "LLM model", "text"],
  ["llm_api_key", "LLM API key (write-only)", "password"],
];
// The one setting with a fixed set of values, so it is a select, not a text box.
const TARGET_FIELD = ["target_model", "target model", "select"];
const LIBRARY_FIELDS = [["library_path", "library folder", "text"]];
const FIELDS = [...COMFY_FIELDS, ...LLM_FIELDS, TARGET_FIELD, ...LIBRARY_FIELDS];

function Settings({ settings, onSaved, onClose }) {
  const showBanner = useBanner();
  const [form, setForm] = useState(() => ({ ...(settings || {}) }));
  // The connection test is its own little state machine next to the form, so a
  // result stays on screen until the user edits and re-tests.
  const [test, setTest] = useState({ status: "idle" });
  useEffect(() => { setForm({ ...(settings || {}) }); }, [settings]);

  const set = (key, value) => setForm((f) => ({ ...f, [key]: value }));

  const field = ([key, label, type]) => html`<label class="field" key=${key}>
    <span>${label}${key === "llm_api_key" && settings?.keys_set?.[provider] ? " (set)" : ""}</span>
    <input type=${type} value=${form[key] ?? ""}
      onInput=${(e) => set(key, e.target.value)} />
  </label>`;

  const provider = form.llm_provider ?? "local";
  const providers = settings?.providers ?? [];
  // Picking a known provider fills in its endpoint and a default model (both
  // still editable); "custom" leaves whatever is there for the user to set.
  const pickProvider = (id) => {
    setTest({ status: "idle" });
    setForm((f) => {
      const preset = providers.find((p) => p.id === id);
      // A typed key belongs to the provider it was typed for; carrying it over
      // would store (or test) one vendor's key against another's endpoint.
      const next = { ...f, llm_provider: id, llm_api_key: "" };
      if (preset && id !== "custom") {
        next.llm_base_url = preset.base_url;
        // Keep the user's model when the preset has no opinion of its own.
        if (preset.default_model) next.llm_model = preset.default_model;
      }
      return next;
    });
  };

  const clearKey = () =>
    api.settings
      .clearKey(provider)
      .then((saved) => { showBanner("key removed"); onSaved(saved); })
      .catch((e) => showBanner(e, true));

  const keyStored = !!settings?.keys_set?.[provider];
  const needsKey = providers.find((p) => p.id === provider)?.needs_key;

  // Test the values in the form, not just the saved ones, so a key or endpoint
  // can be checked before it's committed. A typed key goes along; a blank one
  // lets the server fall back to the keyring, same as a save.
  const runTest = () => {
    setTest({ status: "testing" });
    const body = { llm_provider: provider, llm_base_url: form.llm_base_url ?? "", llm_model: form.llm_model ?? "" };
    if (form.llm_api_key) body.llm_api_key = form.llm_api_key;
    api.settings
      .test(body)
      .then((r) => setTest(r.ok ? { status: "ok", model: r.model, ms: r.ms } : { status: "err", error: r.error, hint: r.hint }))
      .catch((e) => setTest({ status: "err", error: String(e) }));
  };

  const save = () => {
    const patch = { llm_provider: provider };
    for (const [key] of FIELDS) {
      const value = form[key] ?? "";
      // Never resend the redacted key unless the user typed a new one.
      if (key === "llm_api_key" && !value) continue;
      patch[key] = value;
    }
    api.settings
      .update(patch)
      .then((saved) => { showBanner("settings saved"); onSaved(saved); })
      .catch((e) => showBanner(e, true));
  };

  return html`<div class="dialog-scrim" onClick=${(e) => e.target === e.currentTarget && onClose()}>
    <div class="dialog">
      <div class="dialog-header">
        <span>settings</span>
        <button class="icon-btn" title="close" onClick=${onClose}><${IconX} size=${15} /></button>
      </div>
      <div class="dialog-body">
        <div class="field-group-label">ComfyUI</div>
        ${COMFY_FIELDS.map(field)}

        <div class="field-group-label">LLM</div>
        <div class="field" key="llm_provider">
          <span>LLM provider</span>
          <${SelectBox} label="LLM provider" value=${provider}
            options=${providers.map((p) => [p.id, p.label, p.needs_key ? "needs a key" : ""])}
            onChange=${(e) => pickProvider(e.currentTarget.value)} />
        </div>
        ${LLM_FIELDS.map(field)}
        <div class="field" key="target_model">
          <span>${TARGET_FIELD[1]}</span>
          <${SelectBox} label=${TARGET_FIELD[1]} value=${form.target_model ?? "qwen"} options=${TARGET_MODELS}
            onChange=${(e) => set("target_model", e.currentTarget.value)} />
        </div>
        ${keyStored && html`<div class="test-row">
          <button class="btn text small" onClick=${clearKey}>remove stored ${provider} key</button>
        </div>`}
        ${needsKey && !keyStored && !form.llm_api_key &&
        html`<p class="hint">${provider} needs an API key; enter one above.</p>`}

        <div class="test">
          <div class="test-row">
            <button class="btn tonal small" disabled=${test.status === "testing"} onClick=${runTest}>
              <${IconActivity} size=${14} /> ${test.status === "testing" ? "testing…" : "test connection"}
            </button>
            ${test.status === "idle"
              ? html`<span class="test-hint">sends one tiny completion to this endpoint</span>`
              : ""}
          </div>
          ${test.status !== "idle" &&
          html`<div class=${"test-result " + (test.status === "ok" ? "ok" : test.status === "err" ? "err" : "run")}>
            ${test.status === "testing"
              ? html`<span class="test-spinner"></span><span>testing ${form.llm_model || "the model"}…</span>`
              : test.status === "ok"
              ? html`<span class="ico"><${IconCheck} size=${15} /></span>
                  <span>connected<span class="test-meta"> · replied in ${test.ms} ms · ${test.model}</span></span>`
              : html`<span class="ico"><${IconAlert} size=${15} /></span>
                  <span class="test-err">${test.error}${test.hint && html`<span class="test-hint-line">${test.hint}</span>`}</span>`}
          </div>`}
        </div>

        <div class="field-group-label">Library</div>
        ${LIBRARY_FIELDS.map(field)}

        <p class="hint">The LLM endpoint and ComfyUI host must be reachable for the prompts and generate stages. The key is kept in your OS keyring, one per provider, and never shown back.</p>
      </div>
      <div class="dialog-footer">
        <button class="btn text" onClick=${onClose}>close</button>
        <button class="btn filled" onClick=${save}>save</button>
      </div>
    </div>
  </div>`;
}

render(
  html`<${BannerProvider}><${ProgressProvider}><${App} /><//><//>`,
  document.getElementById("app")
);
